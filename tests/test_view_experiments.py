"""Exercise the view cycle through real prompt rendering and local HTTP inference."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import unittest
from unittest.mock import Mock, patch

from jsonschema import ValidationError
from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader

from ax3l.activity.ViewConfiguration import apply_values, other_parameters, parameter_comparison
from ax3l.constants.DViewConversation import DViewConversation
from ax3l.entities.ExperimentView import VIEWS
from ax3l.entities.ExperimentState import ExperimentState
from ax3l.interface.LLM import LLMTimeoutError
from ax3l.interface.SimulationConfiguration import SCHEMA, SimulationConfiguration
from ax3l.interface.ViewConversation import SubmissionFailureLimitError, ViewConversation
from experiment_fixture import ExperimentFixture
from view_cycle_fixtures import FakeSnake, MemoryLog


def prompt_text(request):
    content = request['messages'][0]['content']
    return content if isinstance(content, str) else '\n'.join(
        part['text'] for part in content if part['type'] == 'text')


def blocks(request):
    content = prompt_text(request).split('## Submit your')[0]
    return [json.loads(block) for block in re.findall(r'```json\n(.*?)\n```', content, re.S)]


def tool_name(request):
    return request['tools'][0]['function']['name']


class ProposalBoundaryTests(unittest.TestCase):
    def response(self, name, arguments):
        return json.dumps(dict(choices=[dict(message=dict(role='assistant', content=None, tool_calls=[
            dict(id='submission', type='function', function=dict(name=name, arguments=json.dumps(arguments)))
        ]))])).encode()

    def test_observations_are_required_short_text_and_cannot_propose_settings(self):
        for arguments in ({'observations': ''}, {'observations': '  '}, {'observations': 7}, {},
                          {'observations': 'Done.', 'values': {'seed': 12}}):
            with self.subTest(arguments=arguments):
                llm, log = Mock(url='http://local'), MemoryLog()
                llm.complete.return_value = 200, '', self.response('submit_observations', arguments)
                with self.assertRaises(ValidationError):
                    ViewConversation(llm, log).evaluate(VIEWS['training'], [], 'experiment')
                llm.complete.assert_called_once()
                self.assertEqual(log.events[-1]['name'], 'conversation_ended')
                self.assertEqual(log.events[-1]['log_level'], 'ERROR')
                self.assertIn('tool_execution_failed', [event['name'] for event in log.events])

    def test_both_text_fields_accept_the_exact_character_limit(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        text = 'x' * DViewConversation.OBSERVATIONS_MAX_LENGTH
        llm.complete.return_value = 200, '', self.response('submit_observations', dict(observations=text))
        conversation = ViewConversation(llm, log)
        self.assertEqual(conversation.evaluate(VIEWS['training'], [], 'experiment'), text)
        hypothesis = 'x' * DViewConversation.HYPOTHESIS_MAX_LENGTH
        llm.complete.return_value = 200, '', self.response('submit_view', dict(
            hypothesis=hypothesis, values={'training.gamma': .95}))
        result = conversation.propose(VIEWS['training'], 'Tune training.', 'experiment')
        self.assertEqual(result.hypothesis, hypothesis)

    def test_overlong_text_gets_tool_feedback_until_a_valid_submission(self):
        for name, field, limit in (
            ('submit_view', 'hypothesis', DViewConversation.HYPOTHESIS_MAX_LENGTH),
            ('submit_observations', 'observations', DViewConversation.OBSERVATIONS_MAX_LENGTH),
        ):
            with self.subTest(name=name):
                arguments = {field: 'Short enough.'}
                if name == 'submit_view':
                    arguments['values'] = {'training.gamma': .95}
                llm, log = Mock(url='http://local'), MemoryLog()
                lengths = (limit + 20, limit + 1)
                llm.complete.side_effect = [
                    (200, '', self.response(name, dict(arguments, **{field: 'x' * length})))
                    for length in lengths
                ] + [(200, '', self.response(name, arguments))]
                conversation = ViewConversation(llm, log)
                if name == 'submit_view':
                    result = conversation.propose(VIEWS['training'], 'Tune.', 'experiment')
                    self.assertEqual(result.hypothesis, arguments[field])
                    self.assertEqual(result.values, arguments['values'])
                else:
                    self.assertEqual(conversation.evaluate(VIEWS['training'], [], 'experiment'), arguments[field])
                requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
                self.assertEqual([len(request['messages']) for request in requests], [1, 3, 5])
                for request, length in zip(requests[1:], lengths):
                    assistant, feedback = request['messages'][-2:]
                    self.assertEqual(assistant['role'], 'assistant')
                    self.assertEqual(feedback['role'], 'tool')
                    self.assertEqual(feedback['tool_call_id'], assistant['tool_calls'][0]['id'])
                    self.assertIn(field, feedback['content'])
                    self.assertIn(str(length), feedback['content'])
                    self.assertIn(f'the maximum is {limit}', feedback['content'])
                    self.assertIn(name, feedback['content'])
                self.assertEqual(sum(e['name'] == 'tool_execution_failed' for e in log.events), 2)
                self.assertEqual(log.events[-1]['log_level'], 'INFO')

    def test_length_feedback_does_not_hide_other_invalid_arguments(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        llm.complete.return_value = 200, '', self.response('submit_observations', {
            'observations': 'x' * (DViewConversation.OBSERVATIONS_MAX_LENGTH + 1), 'values': {'seed': 12},
        })
        with self.assertRaises(ValidationError):
            ViewConversation(llm, log).evaluate(VIEWS['training'], [], 'experiment')
        llm.complete.assert_called_once()

    def test_rejected_submissions_end_at_the_configured_failure_limit(self):
        self.assertEqual(DViewConversation.SUBMISSION_FAILURE_LIMIT, 5)
        cases = [
            ('submit_view', dict(hypothesis='x' * (DViewConversation.HYPOTHESIS_MAX_LENGTH + 1),
                                 values={'training.gamma': .95})),
            ('submit_observations', dict(observations='x' * (DViewConversation.OBSERVATIONS_MAX_LENGTH + 1))),
            ('submit_view', dict(hypothesis='Invalid gamma.', values={'training.gamma': 1})),
        ]
        for tool, arguments in cases:
            for limit in (5, 2):
                with self.subTest(tool=tool, arguments=arguments, limit=limit):
                    llm, log = Mock(url='http://local'), MemoryLog()
                    llm.complete.return_value = 200, '', self.response(tool, arguments)
                    conversation = ViewConversation(llm, log)
                    request = conversation.propose if tool == 'submit_view' else conversation.evaluate
                    with patch.object(DViewConversation, 'SUBMISSION_FAILURE_LIMIT', limit):
                        with self.assertRaisesRegex(SubmissionFailureLimitError, f'{limit} rejected submissions'):
                            request(VIEWS['training'], [], 'experiment')
                    self.assertEqual(llm.complete.call_count, limit)
                    self.assertEqual(sum(e['name'] == 'tool_execution_failed' for e in log.events), limit)
                    self.assertEqual(sum(e['name'] == 'llm_request_failed' for e in log.events), 0)
                    self.assertEqual(log.events[-1]['name'], 'conversation_ended')
                    self.assertEqual(log.events[-1]['log_level'], 'WARNING')

    def test_timer_checks_do_not_count_toward_the_submission_failure_limit(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        llm.complete.side_effect = [
            (200, '', self.response('submit_observations', dict(
                observations='x' * (DViewConversation.OBSERVATIONS_MAX_LENGTH + 1)))),
            (200, '', self.response('timer', {})),
            (200, '', self.response('timer', {})),
            (200, '', self.response('submit_observations', dict(observations='Results support the hypothesis.'))),
        ]
        with patch.object(DViewConversation, 'SUBMISSION_FAILURE_LIMIT', 2):
            self.assertEqual(ViewConversation(llm, log).evaluate(VIEWS['training'], [], 'experiment'),
                             'Results support the hypothesis.')
        self.assertEqual(llm.complete.call_count, 4)
        self.assertEqual(log.events[-1]['log_level'], 'INFO')

    def test_a_valid_fifth_submission_is_accepted_without_resetting(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        rejected = dict(observations='x' * (DViewConversation.OBSERVATIONS_MAX_LENGTH + 1))
        llm.complete.side_effect = [(200, '', self.response('submit_observations', rejected))] * 4 + [
            (200, '', self.response('submit_observations', dict(observations='Valid fifth submission.')))]
        self.assertEqual(ViewConversation(llm, log).evaluate(VIEWS['training'], [], 'experiment'),
                         'Valid fifth submission.')
        self.assertEqual(llm.complete.call_count, 5)
        self.assertEqual(log.events[-1]['log_level'], 'INFO')

    def test_valid_partial_simulation_values_are_accepted(self):
        for values in (
            {'game.rewards.closer_to_food': 5, 'game.rewards.further_from_food': -1},
            {'game.rewards.closer_to_food': 5},
            {'game.rewards.further_from_food': 0},
        ):
            with self.subTest(values=values):
                llm, log = Mock(url='http://local'), MemoryLog()
                arguments = dict(hypothesis='Test reward signals.', values=values)
                llm.complete.return_value = 200, '', self.response('submit_view', arguments)
                result = ViewConversation(llm, log).propose(VIEWS['reward-signals'], 'Tune rewards.', 'experiment')
                self.assertEqual(result.values, values)
                self.assertEqual(log.events[-1]['log_level'], 'INFO')
                llm.complete.assert_called_once()

    def test_invalid_parameter_values_receive_the_rejected_proposal_until_corrected(self):
        cases = (
            ('reward-signals', {'game.rewards.food': 21}),
            ('reward-signals', {'game.rewards.food': True}),
            ('reward-signals', {'game.rewards.wall': 1}),
            ('architecture', {'model.hidden_size': 65}),
            ('architecture', {'model.layers': 4}),
            ('architecture', {'model.dropout': .015}),
            ('training', {'training.gamma': .9999999999999999}),
            ('training', {'training.gamma': .89}),
            ('training', {'training.gamma': '0.99'}),
            ('training', {'training.learning_rate': 0}),
            ('training', {'training.batch_size': 9}),
            ('training', {'training.sequence_length': 6}),
            ('exploration', {'epsilon.initial': 1}),
            ('exploration', {'epsilon_nice.probability': 0}),
            ('exploration', {'epsilon_nice.steps': 41}),
            ('reward-signals', {'training.sequence_length': 8}),
            ('training', {'seed': 1971}),
            ('training', {}),
            ('training', None),
            ('training', []),
            ('training', '0.99'),
        )
        for name, values in cases:
            with self.subTest(view=name, values=values):
                llm, log = Mock(url='http://local'), MemoryLog()
                rejected = dict(hypothesis='Rejected hypothesis.', values=values)
                path = VIEWS[name].parameters[0]
                valid = dict(hypothesis='Corrected hypothesis.', values={path: SimulationConfiguration.value_at(
                    SimulationConfiguration.defaults(), tuple(path.split('.')))})
                llm.complete.side_effect = [
                    (200, '', self.response('submit_view', arguments))
                    for arguments in (rejected, rejected, valid)
                ]
                prompt = [dict(type='text', text='Tune parameters.'),
                          dict(type='image_url', image_url=dict(url='data:image/png;base64,image'))]
                result = ViewConversation(llm, log).propose(VIEWS[name], prompt, 'experiment')
                self.assertEqual(result.values, valid['values'])
                self.assertEqual(result.hypothesis, valid['hypothesis'])
                requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
                self.assertEqual([len(request['messages']) for request in requests], [1, 3, 5])
                notice = (Path(__file__).resolve().parents[1] /
                          'ax3l/presentation/prompts/common/invalid-configuration.md').read_text().splitlines()[0]
                expected = (notice + '\n\n## Rejected proposal\n\nRejected hypothesis.\n\n```json\n'
                            + json.dumps(values, sort_keys=True, indent=2) + '\n```')
                for request in requests[1:]:
                    self.assertEqual(request['messages'][0], dict(role='user', content=prompt))
                    self.assertEqual(request['tools'], requests[0]['tools'])
                    assistant, feedback = request['messages'][-2:]
                    self.assertEqual(feedback, dict(role='tool', tool_call_id=assistant['tool_calls'][0]['id'],
                                                    content=expected))
                self.assertEqual(sum(e['name'] == 'tool_execution_failed' for e in log.events), 2)
                self.assertEqual(sum(e['name'] == 'tool_execution_completed' for e in log.events), 1)
                self.assertEqual(log.events[-1]['log_level'], 'INFO')

    def test_invalid_parameter_feedback_keeps_the_existing_timer(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        llm.complete.side_effect = [
            (200, '', self.response('submit_view', dict(hypothesis='Test gamma.', values={'training.gamma': 1}))),
            (200, '', self.response('timer', {})),
            (200, '', self.response('submit_view', dict(hypothesis='Test gamma.', values={'training.gamma': .99}))),
        ]
        with patch('ax3l.interface.ViewConversation.monotonic', side_effect=(1000, 1301)):
            result = ViewConversation(llm, log).propose(VIEWS['training'], 'Tune training.', 'experiment')
        self.assertEqual(result.values, {'training.gamma': .99})
        requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
        self.assertEqual([len(request['messages']) for request in requests], [1, 3, 5])
        self.assertEqual(requests[2]['messages'][-1]['content'], '-00:01')

    def test_evaluation_rejects_a_configuration_submission(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        llm.complete.return_value = 200, '', self.response('submit_view', dict(
            hypothesis='A better score.', values={'training.gamma': .95}))
        with self.assertRaises(ValidationError):
            ViewConversation(llm, log).evaluate(VIEWS['training'], [], 'experiment')
        llm.complete.assert_called_once()

    def test_timer_counts_down_through_zero_and_keeps_the_submission_available(self):
        for tool in ('submit_view', 'submit_observations'):
            with self.subTest(tool=tool):
                self.assert_timer_countdown(tool)

    def assert_timer_countdown(self, tool):
        llm, log = Mock(url='http://local'), MemoryLog()
        arguments = (dict(hypothesis='Test gamma.', values={'training.gamma': .95}) if tool == 'submit_view'
                     else dict(observations='Test gamma.'))
        conversation = ViewConversation(llm, log)
        request = conversation.propose if tool == 'submit_view' else conversation.evaluate
        elapsed = iter((0, 1, 60, 299, 300, 301, 365, 3901))
        expected = ['05:00', '04:59', '04:00', '00:01', '00:00', '-00:01', '-01:05', '-60:01']
        prompt = [dict(type='text', text='Tune training.'),
                  dict(type='image_url', image_url=dict(url='data:image/png;base64,image'))]
        with patch('ax3l.interface.ViewConversation.monotonic', return_value=1000) as clock:
            def respond(payload, **kwargs):
                messages = json.loads(payload)['messages']
                if len(messages) == 1 + 2 * len(expected):
                    return 200, '', self.response(tool, arguments)
                clock.return_value = 1000 + next(elapsed)
                return 200, '', self.response('timer', {})
            llm.complete.side_effect = respond
            result = request(VIEWS['training'], prompt, 'experiment')
        self.assertEqual(result.hypothesis if tool == 'submit_view' else result, 'Test gamma.')
        requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
        self.assertEqual([definition['function']['name'] for definition in requests[0]['tools']], [tool, 'timer'])
        self.assertEqual(requests[0]['tools'][1]['function']['parameters'], {
            'type': 'object', 'additionalProperties': False, 'properties': {},
        })
        self.assertEqual([request['messages'][-1]['content'] for request in requests[1:]], expected)
        for index, request in enumerate(requests):
            self.assertEqual(len(request['messages']), 1 + index * 2)
            self.assertEqual(request['messages'][0], dict(role='user', content=prompt))
            self.assertEqual(request['tools'], requests[0]['tools'])
            self.assertEqual(request['tool_choice'], 'required')
            self.assertFalse(request['parallel_tool_calls'])
            if index:
                assistant, feedback = request['messages'][-2:]
                self.assertEqual(assistant['tool_calls'][0]['function']['name'], 'timer')
                self.assertEqual(feedback['tool_call_id'], assistant['tool_calls'][0]['id'])
        completed = [e['content'] for e in log.events if e['name'] == 'tool_execution_completed']
        self.assertEqual([json.loads(content)['page'] for content in completed[:-1]], expected)
        self.assertEqual(log.events[-1]['log_level'], 'INFO')

    def test_timer_uses_the_constant_and_includes_reasoning_and_length_corrections(self):
        for tool in ('submit_view', 'submit_observations'):
            with self.subTest(tool=tool):
                self.assert_timer_survives_correction(tool)

    def assert_timer_survives_correction(self, tool):
        llm, log = Mock(url='http://local'), MemoryLog()
        field = 'hypothesis' if tool == 'submit_view' else 'observations'
        limit = (DViewConversation.HYPOTHESIS_MAX_LENGTH if tool == 'submit_view'
                 else DViewConversation.OBSERVATIONS_MAX_LENGTH)
        arguments = {field: 'Short enough.'}
        if tool == 'submit_view':
            arguments['values'] = {'training.gamma': .95}
        conversation = ViewConversation(llm, log)
        request = conversation.propose if tool == 'submit_view' else conversation.evaluate
        with patch.object(DViewConversation, 'TIMER_SECONDS', 90), \
                patch('ax3l.interface.ViewConversation.monotonic', return_value=1000) as clock:
            def respond(payload, **kwargs):
                step = len(json.loads(payload)['messages'])
                clock.return_value = {1: 1040.9, 3: 1080, 5: 1091, 7: 1095}[step]
                if step in (1, 5):
                    return 200, '', self.response('timer', {})
                submission = dict(arguments, **{field: 'x' * (limit + 1)}) if step == 3 else arguments
                return 200, '', self.response(tool, submission)
            llm.complete.side_effect = respond
            request(VIEWS['training'], [dict(type='text', text='Review training.')], 'experiment')
        requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
        self.assertEqual(requests[1]['messages'][-1]['content'], '00:50')
        self.assertIn(f'{limit + 1} characters', requests[2]['messages'][-1]['content'])
        self.assertEqual(requests[3]['messages'][-1]['content'], '-00:01')
        self.assertEqual(sum(e['name'] == 'tool_execution_failed' for e in log.events), 1)

    def test_a_fresh_conversation_resets_the_timer_after_a_timeout(self):
        for tool in ('submit_view', 'submit_observations'):
            with self.subTest(tool=tool):
                self.assert_timer_resets_after_timeout(tool)

    def assert_timer_resets_after_timeout(self, tool):
        llm, log = Mock(url='http://local'), MemoryLog()
        conversation = ViewConversation(llm, log)
        request = conversation.propose if tool == 'submit_view' else conversation.evaluate
        arguments = (dict(hypothesis='Test gamma.', values={'training.gamma': .95}) if tool == 'submit_view'
                     else dict(observations='Test gamma.'))
        prompt = [dict(type='text', text='Review training.')]
        with patch('ax3l.interface.ViewConversation.monotonic', return_value=0) as clock:
            def respond(payload, **kwargs):
                messages = json.loads(payload)['messages']
                if len(messages) == 1:
                    clock.return_value += 301 if clock.return_value == 0 else 10
                    return 200, '', self.response('timer', {})
                if clock.return_value == 301:
                    raise LLMTimeoutError('Stalled after checking the timer.')
                return 200, '', self.response(tool, arguments)
            llm.complete.side_effect = respond
            with self.assertRaises(LLMTimeoutError):
                request(VIEWS['training'], prompt, 'experiment')
            clock.return_value = 1000
            request(VIEWS['training'], prompt, 'experiment')
        requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
        self.assertEqual([len(request['messages']) for request in requests], [1, 3, 1, 3])
        self.assertEqual(requests[1]['messages'][-1]['content'], '-00:01')
        self.assertEqual(requests[3]['messages'][-1]['content'], '04:50')

    def test_timer_rejects_arguments_in_selection_and_evaluation(self):
        for tool in ('submit_view', 'submit_observations'):
            for arguments in ({'seconds': 300}, [], None):
                with self.subTest(tool=tool, arguments=arguments):
                    llm, log = Mock(url='http://local'), MemoryLog()
                    conversation = ViewConversation(llm, log)
                    request = conversation.propose if tool == 'submit_view' else conversation.evaluate
                    llm.complete.return_value = 200, '', self.response('timer', arguments)
                    with self.assertRaises(ValidationError):
                        request(VIEWS['training'], [], 'experiment')
                    llm.complete.assert_called_once()
                    self.assertEqual(log.events[-1]['log_level'], 'ERROR')

    def test_selection_timer_resets_after_a_revision_timeout_and_for_a_new_selection(self):
        llm, log = Mock(url='http://local'), MemoryLog()
        conversation = ViewConversation(llm, log)
        arguments = dict(hypothesis='Test gamma.', values={'training.gamma': .95})
        llm.complete.return_value = 200, '', self.response('submit_view', arguments)
        with patch('ax3l.interface.ViewConversation.monotonic', return_value=1000) as clock:
            conversation.propose(VIEWS['training'], 'Tune training.', 'experiment')
            clock.return_value = 1400
            llm.complete.side_effect = [
                (200, '', self.response('timer', {})), LLMTimeoutError('Revision stalled.'),
            ]
            with self.assertRaises(LLMTimeoutError):
                conversation.propose(VIEWS['training'], 'Revise training.', 'experiment', continue_timer=True)
            clock.return_value = 2000
            llm.complete.side_effect = [
                (200, '', self.response('timer', {})),
                (200, '', self.response('submit_view', arguments)),
            ]
            conversation.propose(VIEWS['training'], 'Revise training.', 'experiment', continue_timer=True)
            clock.return_value = 3000
            llm.complete.side_effect = [
                (200, '', self.response('timer', {})),
                (200, '', self.response('submit_view', arguments)),
            ]
            conversation.propose(VIEWS['training'], 'Tune training again.', 'next-experiment')
        requests = [json.loads(call.args[0]) for call in llm.complete.call_args_list]
        self.assertEqual([requests[index]['messages'][-1]['content'] for index in (2, 4, 6)],
                         ['-01:40', '05:00', '05:00'])

    def test_invalid_tool_results_are_rejected_once_and_conversations_always_end(self):
        view = VIEWS['reward-signals']
        template = dict(hypothesis='Test rewards.',
                        values={'game.rewards.food': 12})
        cases = [
            dict(template, values={'game.rewards.food': float('nan')}),
            dict(template, hypothesis='  '),
            dict(template, evaluation='Evaluation belongs in its own conversation.'),
        ]
        for arguments in cases:
            with self.subTest(arguments=arguments):
                llm = Mock(url='http://local')
                llm.complete.return_value = (200, '', json.dumps(dict(choices=[dict(message=dict(tool_calls=[
                    dict(function=dict(name='submit_view', arguments=json.dumps(arguments)))
                ]))])).encode())
                log = MemoryLog()
                with self.assertRaises((ValueError, ValidationError)):
                    ViewConversation(llm, log).propose(view, 'Tune rewards.', 'experiment')
                llm.complete.assert_called_once()
                self.assertEqual(log.events[-1]['name'], 'conversation_ended')
                self.assertEqual(log.events[-1]['log_level'], 'ERROR')
                self.assertIn('tool_execution_failed', [event['name'] for event in log.events])

    def test_prose_and_http_errors_do_not_trigger_retries(self):
        for status, body in ((200, b'{"choices":[{"message":{"content":"Done"}}]}'),
                             (503, b'Unavailable'), (200, b'not JSON')):
            with self.subTest(status=status, body=body):
                llm, log = Mock(url='http://local'), MemoryLog()
                llm.complete.return_value = status, '', body
                with self.assertRaises((ValueError, ValidationError, RuntimeError)):
                    ViewConversation(llm, log).propose(VIEWS['training'], 'Tune training.', 'experiment')
                llm.complete.assert_called_once()
                self.assertEqual(log.events[-1]['name'], 'conversation_ended')


class ViewConfigurationTests(unittest.TestCase):
    def test_parameter_comparison_keeps_baseline_and_latest_values(self):
        baseline = SimulationConfiguration.defaults()
        original = deepcopy(baseline)
        values = {'epsilon.decay': .95, 'epsilon_nice.steps': 30}
        self.assertEqual(parameter_comparison(baseline, values), {
            'epsilon.decay': {'baseline': .97, 'latest': .95},
            'epsilon_nice.steps': {'baseline': 20, 'latest': 30},
        })
        self.assertEqual(baseline, original)
        self.assertEqual(values, {'epsilon.decay': .95, 'epsilon_nice.steps': 30})

    def test_views_cover_tunable_fields_and_share_only_sequence_length_and_gamma(self):
        def fields(schema, prefix=''):
            for key, value in schema['properties'].items():
                name = f'{prefix}.{key}' if prefix else key
                if value['type'] == 'object':
                    yield from fields(value, name)
                elif 'const' not in value:
                    yield name
        editable = [path for view in VIEWS.values() for path in view.parameters]
        self.assertEqual(set(editable), set(fields(SCHEMA)) - {'seed'})
        self.assertEqual({path for path, count in Counter(editable).items() if count > 1},
                         {'training.sequence_length', 'training.gamma'})
        config = SimulationConfiguration.defaults()
        original = deepcopy(config)
        readonly = other_parameters(VIEWS['training'], config)
        self.assertEqual(readonly['seed'], config['seed'])
        self.assertNotIn('learning_rate', readonly['training'])
        self.assertEqual(apply_values(config, {'model.layers': 2})['model']['layers'], 2)
        self.assertEqual(config, original)


class ViewCycleTests(ExperimentFixture):
    def test_each_view_submits_and_evaluates_before_the_next_view(self):
        self.loop().run(cycles=4)
        self.assertEqual([tool_name(r) for r in self.model.requests],
                         ['submit_view', 'submit_observations'] * 4)
        self.assertEqual(len(self.snake.submissions), 5)
        self.assertEqual(self.snake.submissions[0], SimulationConfiguration.defaults())
        self.shuffle.assert_called_once()
        for index, name in enumerate(reversed(VIEWS)):
            request = self.model.requests[index * 2]
            history, parameters, readonly = blocks(request)
            self.assertEqual(sum(len(runs) for runs in history.values()), index + 1)
            self.assertEqual(set(parameters), set(VIEWS[name].parameters))
            self.assertNotIn('new seed', parameters)
            self.assertIn('Baseline Results', prompt_text(request))
            self.assertNotIn('Previous hypothesis', prompt_text(request))
            self.assertNotIn('(draft)', json.dumps(readonly))
            proposal = json.loads([e['content'] for e in self.log.events
                                   if e['name'] == 'tool_execution_completed'][index * 2])
            self.assertEqual(self.snake.submissions[index + 1], apply_values(
                self.snake.submissions[0], proposal['values']))
        self.loop().run(cycles=1)
        self.assertEqual(self.shuffle.call_count, 2)
        self.assertEqual(self.store.load().view_index, 0)

    def test_promoted_evaluations_keep_the_original_parameter_baseline_for_every_view(self):
        self.snake = FakeSnake((10, 11, 12, 13, 14))
        self.loop().run(cycles=4)
        expected = {
            'exploration': {'epsilon.initial': {'baseline': .96, 'latest': .9}},
            'training': {
                'training.learning_rate': {'baseline': .001, 'latest': .002},
                'training.sequence_length': {'baseline': 4, 'latest': 8},
                'training.gamma': {'baseline': .96, 'latest': .95},
            },
            'architecture': {
                'model.hidden_size': {'baseline': 64, 'latest': 72},
                'training.sequence_length': {'baseline': 8, 'latest': 8},
            },
            'reward-signals': {
                'game.rewards.food': {'baseline': 10, 'latest': 12},
                'training.gamma': {'baseline': .95, 'latest': .95},
            },
        }
        for index, name in enumerate(reversed(VIEWS)):
            with self.subTest(view=name):
                evaluation = self.model.requests[index * 2 + 1]
                self.assertEqual(blocks(evaluation), [expected[name]])
                self.assertIn('### Parameters\n', prompt_text(evaluation))
                self.assertNotIn('### Parameter choices', prompt_text(evaluation))

    def test_only_current_golden_owner_gets_history_even_after_a_losing_attempt(self):
        self.snake = FakeSnake((10, 12, 9, 9, 9, 9, 12, 9, 9, 9))
        self.loop().run(cycles=5)
        history = self.store.load().golden_history
        self.assertEqual(history.view, 'exploration')
        owner_request = self.model.requests[8]
        self.assertIn('Previous hypothesis', prompt_text(owner_request))
        reference_score = self.snake.results[history.reference_run_id]['high_score']
        latest_score = self.snake.results[history.latest_run_id]['high_score']
        self.assertIn(f'- Golden high score: {reference_score}', prompt_text(owner_request))
        self.assertIn(f'- Latest high score: {latest_score}', prompt_text(owner_request))
        self.assertNotIn(history.reference_run_id, prompt_text(owner_request))
        self.assertNotIn(history.latest_run_id, prompt_text(owner_request))
        self.assertIn(history.observations, prompt_text(owner_request))
        self.assertIn('### Parameters\n', prompt_text(owner_request))
        self.assertEqual(blocks(owner_request)[0], {'epsilon.initial': {'baseline': .96, 'latest': .9}})
        self.assertEqual(blocks(owner_request)[0], blocks(self.model.requests[1])[0])
        for index in (2, 4, 6):
            self.assertIn('Baseline Results', prompt_text(self.model.requests[index]))
        # Training ties the golden and takes ownership; Exploration loses its history.
        self.loop().run(cycles=4)
        self.assertEqual(self.store.load().golden_history.view, 'training')
        self.assertIn('Baseline Results', prompt_text(self.model.requests[-2]))
        self.assertEqual(self.store.load().golden_history.latest_run_id, list(self.snake.results)[6])

    def test_tie_promotes_candidate_and_increments_failures(self):
        self.snake = FakeSnake((10, 9, 10))
        self.loop().run(cycles=1)
        self.assertEqual(self.store.load().failures, 1)
        self.loop().run(cycles=1)
        state = self.store.load()
        self.assertEqual(state.golden_run_id, state.run_id)
        self.assertEqual(state.failures, 2)
        self.assertEqual(self.store.comparison(state.run_id)['failures'], 2)
        self.assertEqual(state.golden_history.view, 'training')
        self.assertEqual(self.event_count('golden_config_created'), 2)

    def test_new_view_uses_latest_golden_and_can_retune_shared_parameters(self):
        self.snake = FakeSnake((10, 11, 12, 13, 14))
        self.loop().run(cycles=4)
        for index in range(1, 4):
            prior = self.snake.submissions[index]
            current = self.snake.submissions[index + 1]
            request = self.model.requests[2 * index]
            reference_score = list(self.snake.results.values())[index]['high_score']
            self.assertIn(f'- Baseline high score: {reference_score}', prompt_text(request))
            if index == 2:  # Architecture follows Training and can tune sequence_length again.
                self.assertEqual(blocks(request)[1]['training.sequence_length']['value'],
                                 prior['training']['sequence_length'])
                self.assertIn('training.sequence_length', request['tools'][0]['function'][
                    'parameters']['properties']['values']['properties'])
            self.assertEqual(current['seed'], prior['seed'])

    def test_existing_golden_is_reused_without_fake_hypotheses_or_evaluations(self):
        run_id = self.snake.submit_simulation(SimulationConfiguration.defaults())
        self.log.log('golden_config_created', 'Configuration', 'INFO', 'Existing.', process_id=run_id)
        self.loop().run(cycles=1)
        self.assertEqual(len(self.snake.submissions), 2)
        self.assertIn('- Baseline high score: 10', prompt_text(self.model.requests[0]))
        self.assertNotIn(run_id, prompt_text(self.model.requests[0]))
        self.assertEqual(tool_name(self.model.requests[0]), 'submit_view')

    def test_old_snakelab_history_does_not_replace_the_default_baseline(self):
        old = self.snake.submit_simulation(apply_values(SimulationConfiguration.defaults(), {'model.layers': 3}))
        self.snake.results[old]['high_score'] = 999
        self.loop().run(cycles=1)
        self.assertEqual(self.snake.submissions[1], SimulationConfiguration.defaults())
        baseline_score = list(self.snake.results.values())[1]['high_score']
        self.assertIn(f'- Baseline high score: {baseline_score}', prompt_text(self.model.requests[0]))

    def test_restarts_keep_order_and_do_not_repeat_accepted_selection_or_evaluation(self):
        save = self.store.save
        def stop(state):
            save(state)
            if state.phase == 'ready' and state.proposals:
                raise KeyboardInterrupt()
        with patch.object(self.store, 'save', side_effect=stop):
            with self.assertRaises(KeyboardInterrupt):
                self.loop().run(cycles=1)
        self.assertEqual(len(self.model.requests), 1)
        order = self.store.load().order
        self.loop().run(cycles=1)
        self.assertEqual(len(self.model.requests), 2)
        self.assertEqual(len(self.snake.submissions), 2)
        self.loop().run(cycles=1)
        self.assertEqual(self.store.load().order, order)
        self.assertEqual(self.store.load().view_index, 1)
        self.shuffle.assert_called_once()

    def assert_fresh_conversation_after_restart(self, tool):
        self.shuffle.side_effect = lambda names: None
        respond = self.model.respond
        def interrupt_correction(request):
            response = respond(request)
            if tool_name(request) == tool:
                if len(request['messages']) > 1:
                    raise KeyboardInterrupt()
                function = response['choices'][0]['message']['tool_calls'][0]['function']
                arguments = json.loads(function['arguments'])
                field = 'hypothesis' if tool == 'submit_view' else 'observations'
                limit = (DViewConversation.HYPOTHESIS_MAX_LENGTH if tool == 'submit_view'
                         else DViewConversation.OBSERVATIONS_MAX_LENGTH)
                arguments[field] = 'x' * (limit + 1)
                function['arguments'] = json.dumps(arguments)
            return response
        self.model.respond = interrupt_correction
        with self.assertRaises(KeyboardInterrupt):
            self.loop().run(cycles=1)
        before = self.store.load()
        self.assertEqual(before.view_name, 'reward-signals')
        self.assertEqual(before.phase, 'choosing' if tool == 'submit_view' else 'evaluating')
        original = self.model.requests[-1]
        self.assertEqual(len(original['messages']), 3)
        submissions = len(self.snake.submissions)
        comparisons = self.event_count('configuration_compared')
        template_dir = Path(__file__).resolve().parents[1] / 'ax3l/presentation/prompts'
        folder = 'selections-no-history' if tool == 'submit_view' else 'evaluations'
        template_name = f'{folder}/reward-signals.md'
        template = (template_dir / template_name).read_text() + '\nFreshly deployed prompt.\n'
        loader = ChoiceLoader([DictLoader({template_name: template}), FileSystemLoader(template_dir)])
        updated_episodes = self.snake.get_reward_episodes(before.golden_run_id)
        for row in updated_episodes:
            row['outcome'] = 'wall'
        self.model.respond = Mock(side_effect=KeyboardInterrupt())
        with patch('ax3l.presentation.ViewPrompts.FileSystemLoader', return_value=loader), \
                patch.object(self.snake, 'get_reward_episodes', return_value=updated_episodes) as read:
            with self.assertRaises(KeyboardInterrupt):
                self.loop().run(cycles=1)
        restarted = self.model.requests[-1]
        self.assertEqual(tool_name(restarted), tool)
        self.assertEqual(len(restarted['messages']), 1)
        self.assertIn('Freshly deployed prompt.', prompt_text(restarted))
        self.assertNotIn('Freshly deployed prompt.', prompt_text(original))
        old_image = original['messages'][0]['content'][1]['image_url']['url']
        new_image = restarted['messages'][0]['content'][1]['image_url']['url']
        self.assertTrue(new_image.startswith('data:image/png;base64,'))
        self.assertNotEqual(new_image, old_image)
        self.assertEqual([call.args[0] for call in read.call_args_list],
                         [before.golden_run_id] if tool == 'submit_view' else
                         [before.reference_run_id, before.latest_run_id])
        self.assertEqual(self.store.load(), before)
        self.assertEqual(len(self.snake.submissions), submissions)
        self.assertEqual(self.event_count('configuration_compared'), comparisons)

    def test_selection_restart_rebuilds_prompt_and_image_without_old_corrections(self):
        self.assert_fresh_conversation_after_restart('submit_view')

    def test_evaluation_restart_rebuilds_prompt_and_image_without_repeating_simulations(self):
        self.assert_fresh_conversation_after_restart('submit_observations')

    def assert_failure_limit_rebuilds_saved_stage(self, tool):
        self.shuffle.side_effect = lambda names: None
        respond = self.model.respond
        template_dir = Path(__file__).resolve().parents[1] / 'ax3l/presentation/prompts'
        folder = 'selections-no-history' if tool == 'submit_view' else 'evaluations'
        template_name = f'{folder}/reward-signals.md'
        updated_templates = {}
        loader = ChoiceLoader([DictLoader(updated_templates), FileSystemLoader(template_dir)])
        read_episodes = self.snake.get_reward_episodes
        changed_episodes = read_episodes('reference')
        for row in changed_episodes:
            row['outcome'] = 'wall'
        before = []
        attempts = 0
        limit = DViewConversation.SUBMISSION_FAILURE_LIMIT

        def reject_then_check_timer(request):
            nonlocal attempts
            response = respond(request)
            if tool_name(request) != tool:
                return response
            attempts += 1
            if attempts == limit + 1:
                return dict(choices=[dict(message=dict(role='assistant', tool_calls=[dict(
                    id='timer', type='function', function=dict(name='timer', arguments='{}'))]))])
            if attempts > limit + 1:
                raise KeyboardInterrupt()
            clock.return_value += 80
            function = response['choices'][0]['message']['tool_calls'][0]['function']
            arguments = json.loads(function['arguments'])
            field = 'hypothesis' if tool == 'submit_view' else 'observations'
            length = (DViewConversation.HYPOTHESIS_MAX_LENGTH if tool == 'submit_view'
                      else DViewConversation.OBSERVATIONS_MAX_LENGTH)
            arguments[field] = 'x' * (length + 1)
            function['arguments'] = json.dumps(arguments)
            if attempts == limit:
                before.append((self.store.load(), len(self.snake.submissions),
                               self.event_count('configuration_compared')))
                updated_templates[template_name] = ((template_dir / template_name).read_text() +
                                                     '\nFresh prompt after automatic reset.\n')
            return response

        self.model.respond = reject_then_check_timer
        with patch('ax3l.presentation.ViewPrompts.FileSystemLoader', return_value=loader), \
                patch.object(self.snake, 'get_reward_episodes', side_effect=lambda run:
                             changed_episodes if before else read_episodes(run)), \
                patch('ax3l.interface.ViewConversation.monotonic', return_value=0) as clock, \
                self.assertLogs(level='WARNING'):
            with self.assertRaises(KeyboardInterrupt):
                self.loop().run(cycles=1)
        requests = [request for request in self.model.requests if tool_name(request) == tool]
        self.assertEqual([len(request['messages']) for request in requests],
                         list(range(1, 2 * limit, 2)) + [1, 3])
        original, restarted = requests[0], requests[-2]
        self.assertNotIn('Fresh prompt after automatic reset.', prompt_text(original))
        self.assertIn('Fresh prompt after automatic reset.', prompt_text(restarted))
        self.assertNotEqual(original['messages'][0]['content'][1]['image_url']['url'],
                            restarted['messages'][0]['content'][1]['image_url']['url'])
        self.assertEqual(requests[-1]['messages'][-1]['content'], '05:00')
        state, submissions, comparisons = before[0]
        self.assertEqual(self.store.load(), state)
        self.assertEqual(len(self.snake.submissions), submissions)
        self.assertEqual(self.event_count('configuration_compared'), comparisons)
        self.assertEqual(self.event_count('tool_execution_failed'), limit)

    def test_selection_failure_limit_rebuilds_saved_prompt_image_and_timer(self):
        self.assert_failure_limit_rebuilds_saved_stage('submit_view')

    def test_evaluation_failure_limit_rebuilds_saved_prompt_image_and_timer(self):
        self.assert_failure_limit_rebuilds_saved_stage('submit_observations')

    def test_comparison_replay_does_not_count_failure_or_promote_twice(self):
        for score in (9, 10, 11):
            with self.subTest(score=score):
                self.log.events.clear()
                self.store.state = None
                self.model.requests.clear()
                self.snake = FakeSnake((10, score))
                save = self.store.save
                def stop(state):
                    if state.phase == 'evaluating':
                        raise KeyboardInterrupt()
                    save(state)
                with patch.object(self.store, 'save', side_effect=stop):
                    with self.assertRaises(KeyboardInterrupt):
                        self.loop().run(cycles=1)
                self.assertEqual(self.store.load().phase, 'comparing')
                self.loop().run(cycles=1)
                self.assertEqual(self.event_count('configuration_compared'), 1)
                self.assertEqual(self.event_count('golden_config_created'), 1 + (score >= 10))
                self.assertEqual(self.store.load().failures, int(score <= 10))
                self.assertEqual(len(self.snake.submissions), 2)

    def test_lost_submission_reply_is_reconciled_without_resubmitting(self):
        submit = self.snake.submit_simulation
        for boundary in (1, 2):
            with self.subTest(boundary=boundary):
                self.log.events.clear()
                self.store.state = None
                self.snake = FakeSnake((10, 9))
                submit = self.snake.submit_simulation
                def lost(config):
                    run_id = submit(config)
                    if len(self.snake.submissions) == boundary:
                        raise TimeoutError('Lost reply')
                    return run_id
                with patch.object(self.snake, 'submit_simulation', side_effect=lost):
                    with self.assertRaises(TimeoutError):
                        self.loop().run(cycles=1)
                self.assertEqual(self.store.load().phase, 'submitting')
                self.loop().run(cycles=1)
                self.assertEqual(len(self.snake.submissions), 2)

    def test_unresolved_or_old_matching_submission_is_never_retried(self):
        config = SimulationConfiguration.defaults()
        old = self.snake.submit_simulation(config)
        self.store.save(ExperimentState('baseline-attempt', 'ready', config, baseline=True))
        with patch.object(self.snake, 'submit_simulation', side_effect=TimeoutError('No reply')) as submit:
            with self.assertRaises(TimeoutError):
                self.loop().run(cycles=1)
            self.assertEqual(self.store.load().preceding_match, old)
            with self.assertRaisesRegex(RuntimeError, 'will not be retried'):
                self.loop().run(cycles=1)
            submit.assert_called_once()

    def test_failed_run_blocks_progress_and_resumes_without_resubmission(self):
        submit = self.snake.submit_simulation
        def fail(config):
            run_id = submit(config)
            if len(self.snake.submissions) == 2:
                self.snake.results[run_id]['status'] = 'failed'
            return run_id
        with patch.object(self.snake, 'submit_simulation', side_effect=fail):
            with self.assertRaisesRegex(RuntimeError, 'failed'):
                self.loop().run(cycles=1)
        self.assertEqual(len(self.model.requests), 1)
        self.assertEqual(self.store.load().failures, 0)
        self.snake.results[self.store.load().run_id]['status'] = 'completed'
        self.loop().run(cycles=1)
        self.assertEqual(len(self.snake.submissions), 2)
        self.assertEqual(len(self.model.requests), 2)

    def test_cancelled_candidate_retries_saved_selection_and_ignores_partial_score(self):
        submit = self.snake.submit_simulation
        cancelled = []
        def cancel(config):
            run_id = submit(config)
            if len(self.snake.submissions) == 2:
                self.snake.results[run_id].update(status='cancelled', high_score=99)
                cancelled.append(run_id)
            return run_id
        with patch.object(self.snake, 'submit_simulation', side_effect=cancel):
            self.loop().run(cycles=1)
        state = self.store.load()
        self.assertEqual(len(self.snake.submissions), 3)
        self.assertEqual(self.snake.submissions[1], self.snake.submissions[2])
        self.assertEqual([tool_name(request) for request in self.model.requests],
                         ['submit_view', 'submit_observations'])
        self.assertEqual(state.view_index, 0)
        self.shuffle.assert_called_once()
        self.assertEqual(state.failures, 1)
        self.assertEqual(state.golden_run_id, next(iter(self.snake.results)))
        self.assertEqual(self.event_count('simulation_cancelled'), 1)
        self.assertEqual(self.event_count('configuration_compared'), 1)
        self.assertIsNone(self.store.comparison(cancelled[0]))

    def test_cancelled_default_baseline_retries_before_requesting_selection(self):
        submit = self.snake.submit_simulation
        def cancel(config):
            run_id = submit(config)
            if len(self.snake.submissions) == 1:
                self.snake.results[run_id].update(status='cancelled', high_score=99)
            return run_id
        with patch.object(self.snake, 'submit_simulation', side_effect=cancel):
            self.loop().run(cycles=1)
        self.assertEqual(len(self.snake.submissions), 3)
        self.assertEqual(self.snake.submissions[:2], [SimulationConfiguration.defaults()] * 2)
        self.assertEqual(len(self.model.requests), 2)
        self.assertEqual(self.event_count('simulation_cancelled'), 1)
        self.assertEqual(self.event_count('simulation_completed'), 2)
        self.assertFalse(any(event['name'] == 'golden_config_created'
                             and event['process_id'] == next(iter(self.snake.results))
                             for event in self.log.events))

    def test_cancelled_run_replacement_with_lost_reply_is_reconciled_once(self):
        submit = self.snake.submit_simulation
        def cancel_then_lose_reply(config):
            run_id = submit(config)
            if len(self.snake.submissions) == 2:
                self.snake.results[run_id]['status'] = 'cancelled'
            elif len(self.snake.submissions) == 3:
                raise TimeoutError('Lost replacement reply')
            return run_id
        with patch.object(self.snake, 'submit_simulation', side_effect=cancel_then_lose_reply):
            with self.assertRaisesRegex(TimeoutError, 'Lost replacement reply'):
                self.loop().run(cycles=1)
        state = self.store.load()
        cancelled = list(self.snake.results)[1]
        self.assertEqual(state.phase, 'submitting')
        self.assertEqual(state.preceding_match, cancelled)
        self.assertEqual(state.failures, 0)
        self.loop().run(cycles=1)
        resumed = self.store.load()
        self.assertEqual(resumed.phase, 'completed')
        self.assertEqual(resumed.run_id, list(self.snake.results)[2])
        self.assertEqual(resumed.proposals, state.proposals)
        self.assertEqual(resumed.order, state.order)
        self.assertEqual(len(self.snake.submissions), 3)
        self.assertEqual(len(self.model.requests), 2)
        self.assertEqual(self.event_count('simulation_cancelled'), 1)

    def test_unacknowledged_cancelled_run_replacement_is_never_retried(self):
        submit = self.snake.submit_simulation
        def cancel_then_no_reply(config):
            if len(self.snake.submissions) == 2:
                raise TimeoutError('No replacement reply')
            run_id = submit(config)
            if len(self.snake.submissions) == 2:
                self.snake.results[run_id]['status'] = 'cancelled'
            return run_id
        with patch.object(self.snake, 'submit_simulation', side_effect=cancel_then_no_reply) as attempt:
            with self.assertRaisesRegex(TimeoutError, 'No replacement reply'):
                self.loop().run(cycles=1)
            self.assertEqual(self.store.load().phase, 'submitting')
            with self.assertRaisesRegex(RuntimeError, 'will not be retried'):
                self.loop().run(cycles=1)
            self.assertEqual(attempt.call_count, 3)
        self.assertEqual(len(self.snake.submissions), 2)
        self.assertEqual(len(self.model.requests), 1)

    def test_invalid_observations_retry_only_the_unaccepted_evaluation(self):
        respond = self.model.respond
        def invalid(request):
            response = respond(request)
            if tool_name(request) == 'submit_observations':
                response['choices'][0]['message']['tool_calls'][0]['function']['arguments'] = '{}'
            return response
        self.model.respond = invalid
        with self.assertRaises(ValidationError):
            self.loop().run(cycles=1)
        self.assertEqual(self.store.load().phase, 'evaluating')
        self.model.respond = respond
        self.loop().run(cycles=1)
        self.assertEqual(len(self.snake.submissions), 2)
        self.assertEqual(len(self.model.requests), 3)
