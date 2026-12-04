"""Event-history paging, filtering, and HTTP boundary checks."""

from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
import os
import json
from threading import Thread
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from ax3l.app.reporting.Reports import Reports
from ax3l.interface.database.DbMgr import DbMgr
from ax3l.interface.database.EventLogDb import EventLogDb
from ax3l.interface.ReportHandler import ReportHandler
from ax3l.presentation.reporting.ReportRenderer import ReportRenderer


class EventHistoryHttpTests(unittest.TestCase):
    def setUp(self):
        self.reports = Mock()
        self.reports.older_events.return_value = dict(entries=[], has_more=False)

        class Handler(ReportHandler):
            reports = self.reports
            renderer = ReportRenderer()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url = f'http://127.0.0.1:{server.server_port}/events/older?'
        self.query = dict(before_time='2026-12-04T12:00:00.123456', before_id='9007199254740993')

    def test_raw_filters_and_exact_cursor_reach_the_application(self):
        query = dict(self.query, category='Conversation', event=json.dumps(['Conversation', 'prompt_sent']),
                     parameter='')
        with urlopen(self.url + urlencode(query)) as response:
            self.assertEqual(response.status, 200)
            page = response.read().decode()
        self.assertIn('data-has-more="false"', page)
        self.reports.older_events.assert_called_once_with(
            before=(datetime(2026, 12, 4, 12, 0, 0, 123456), 9007199254740993),
            category='Conversation', events=(('Conversation', 'prompt_sent'),), parameter='')

    def test_ambiguous_labels_can_request_multiple_stored_events(self):
        query = [*self.query.items(), ('event', json.dumps(['Conversation', 'conversation_started'])),
                 ('event', json.dumps(['Tool', 'tool_execution_started']))]
        with urlopen(self.url + urlencode(query)) as response:
            response.read()
        self.assertEqual(self.reports.older_events.call_args.kwargs['events'],
                         (('Conversation', 'conversation_started'), ('Tool', 'tool_execution_started')))

    def test_bad_history_requests_are_rejected_before_querying(self):
        cases = [dict(before_id='1'), dict(before_time='2026-12-04'),
                 dict(self.query, before_time='invalid'), dict(self.query, before_time='2026-12-04T00:00:00+01:00'),
                 dict(self.query, before_id='0'), dict(self.query, before_id=str(2 ** 64)),
                 dict(self.query, category='x' * 51), dict(self.query, parameter='x' * 101),
                 dict(self.query, event='bad JSON'), dict(self.query, event='null'),
                 dict(self.query, event='["Conversation"]'), dict(self.query, event='[1, "prompt_sent"]'),
                 dict(self.query, event=json.dumps(['Tool', 'x' * 101])), dict(self.query, limit='1000000'),
                 [*self.query.items(), ('before_id', '10')]]
        for query in cases:
            with self.subTest(query=query), self.assertRaises(HTTPError) as caught:
                urlopen(self.url + urlencode(query))
            self.assertEqual(caught.exception.code, 400)
        self.reports.older_events.assert_not_called()


@unittest.skipUnless(os.environ.get('AX3L_TEST_DB') == '1', 'requires disposable MariaDB test database')
class EventHistoryDbTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual(os.environ['DB_NAME'], 'ax3l_test')
        db = DbMgr(initialize_event_tables=False)
        self.addCleanup(db.close)
        db.execute('''CREATE TEMPORARY TABLE events (
            event_id BIGINT UNSIGNED PRIMARY KEY, occurred_at DATETIME(6), name VARCHAR(100),
            category VARCHAR(50), log_level VARCHAR(10), process_id CHAR(36), source_name VARCHAR(255),
            parameter VARCHAR(100), ax3l_version VARCHAR(100)
        )''')
        db.execute('CREATE TEMPORARY TABLE event_messages (event_id BIGINT UNSIGNED, content TEXT)')
        db.execute('CREATE TEMPORARY TABLE simulation_runs (run_id CHAR(36), high_score INTEGER)')
        self.enterContext(patch('ax3l.interface.database.EventLogDb.DSnakeLab.DATABASE', 'ax3l_test'))
        self.db = db
        self.log = EventLogDb(db)
        self.timestamp = datetime(2026, 12, 4, 12, 0, 0, 123456)

    def insert(self, event_id, *, name='prompt_sent', category='Conversation', parameter=None, timestamp=None):
        self.db.execute('''INSERT INTO events
            (event_id, occurred_at, name, category, parameter) VALUES (%s, %s, %s, %s, %s)''',
            (event_id, timestamp or self.timestamp, name, category, parameter))

    def test_matching_history_is_paged_before_the_limit_without_timestamp_tie_gaps(self):
        with self.db.transaction():
            for event_id in range(1, 1601):
                self.insert(event_id, name='conversation_ended' if event_id > 1100 else 'prompt_sent')
        # None of the 1,100 older prompts are in the default 500-event view.
        self.assertEqual([row['event_id'] for row in self.log.recent()], list(range(1600, 1100, -1)))
        before = (self.timestamp, 1101)
        pages = []
        while True:
            rows = self.log.recent(before=before, events=(('Conversation', 'prompt_sent'),))
            pages.append(rows)
            if not rows:
                break
            before = (rows[-1]['occurred_at'], rows[-1]['event_id'])
        self.assertEqual([len(page) for page in pages], [500, 500, 100, 0])
        self.assertEqual([row['event_id'] for page in pages for row in page], list(range(1100, 0, -1)))

    def test_filters_use_exact_stored_values_and_cursor_uses_time_before_id(self):
        with self.db.transaction():
            self.insert(20, parameter='learning_rate')
            self.insert(21, parameter='Learning_rate')
            self.insert(22, category='conversation', parameter='learning_rate')
            self.insert(23, name='Prompt_sent', parameter='learning_rate')
            self.insert(24)
            self.insert(25, parameter='')
            self.insert(26, category='Archive', name='legacy_event', parameter="a' OR 1=1 --")
            self.insert(27, name='conversation_started')
            self.insert(28, category='Tool', name='tool_execution_started')
            self.insert(99, parameter='learning_rate', timestamp=self.timestamp - timedelta(microseconds=1))
            self.insert(1, parameter='learning_rate', timestamp=self.timestamp + timedelta(microseconds=1))
        filters = dict(before=(self.timestamp, 30), category='Conversation',
                       events=(('Conversation', 'prompt_sent'),), parameter='learning_rate')
        self.assertEqual([row['event_id'] for row in self.log.recent(**filters)], [20, 99])
        self.assertEqual([row['event_id'] for row in self.log.recent(**dict(filters, parameter=''))], [25, 24])
        legacy = self.log.recent(before=(self.timestamp, 30), category='Archive',
                                 events=(('Archive', 'legacy_event'),), parameter="a' OR 1=1 --")
        self.assertEqual([row['event_id'] for row in legacy], [26])
        started = self.log.recent(before=(self.timestamp, 30),
                                  events=(('Conversation', 'conversation_started'), ('Tool', 'tool_execution_started')))
        self.assertEqual([row['event_id'] for row in started], [28, 27])

    def test_application_uses_one_extra_match_to_detect_the_last_page(self):
        with self.db.transaction():
            for event_id in range(1, 502):
                self.insert(event_id)
        reports = Reports(Mock(), Mock(), Mock())
        with patch.object(reports, '_events') as events:
            events.return_value.__enter__.return_value = self.log
            first = reports.older_events((self.timestamp, 502))
            last = reports.older_events((self.timestamp, first['entries'][-1]['event_id']))
            exact = reports.older_events((self.timestamp, 501))
        self.assertEqual(len(first['entries']), 500)
        self.assertTrue(first['has_more'])
        self.assertEqual([row['event_id'] for row in last['entries']], [1])
        self.assertFalse(last['has_more'])
        self.assertEqual(len(exact['entries']), 500)
        self.assertFalse(exact['has_more'])
