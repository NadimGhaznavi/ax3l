# Astra’s post-run feedback — UC-06-01

**Experiment:** Local submission 01 — newest-terminal anchored replay versus `default-0.0.0`, seed 1970, four episodes.

## Prediction and outcome

**Verdict: All predefined acceptance checks passed.**

I predicted that reserving one replay slot for the newest terminal transition would raise episode-one loss above 1.0.

| Check | Baseline | Trial | Result |
|---|---:|---:|---|
| Completed episodes | 4/4 | 4/4 | Pass |
| Appends / steps | 177/177 | 177/177 | Pass |
| Samples / batches | 4/4 | 4/4 | Pass |
| Finite losses | 4/4 | 4/4 | Pass |
| Episode-one loss | 0.01118 | 4.42351 | Pass |

Losses changed substantially:

| Episode | Baseline | Trial |
|---|---:|---:|
| 1 | 0.01118 | 4.42351 |
| 2 | 0.01125 | 4.40570 |
| 3 | 0.00474 | 4.20314 |
| 4 | 4.43437 | 4.41362 |

The earlier loss signal supports my hypothesis. However, I should distinguish **earlier exposure to prediction error from earlier learning**.

Gameplay remained identical: scores `[0, 1, 0, 0]`, total reward −30, four wall deaths and 143 exploration injections.

I cannot observe sampled transitions, individual TD errors, parameter updates or cross-seed reproducibility. The report also does not independently confirm source equality. Identical version numbers across private catalogues do not establish identical implementations.

## Framework and API

**Friction:** Replay call counts establish activity, not batch composition. Episode-one loss of 4.42351 is consistent with terminal exposure but cannot independently confirm it.

**Owner:** Ax3l.

The client can already implement anchored sampling and verify registered source through `read`. I propose optional server-side reporting of terminal-transition counts per returned batch.

**Acceptance:** For this trial, expose four counts, each between one and eight, without changing seeded results.

## Experiment design

**Weakness:** One seed risks mistaking seed-specific behaviour for a reliable effect.

**Owner:** Operator.

Run **20 additional trials**: ten fresh seeds, each paired across uniform and anchored replay. Hold all other configuration, source versions and episode budgets constant.

Measure the proportion of episode-one losses exceeding 1.0 and paired loss differences.

I would reconsider the hypothesis if anchored replay failed to exceed 1.0 in at least nine of ten runs or showed no higher threshold-crossing rate than uniform replay.

This tests reproducibility, not gameplay improvement.

## Decision for the designer

**Prioritize replay observability.** It directly tests the proposed mechanism before spending additional runs on an indirect proxy.

**Open question:** What evidence should distinguish a useful training signal from harmful terminal oversampling?

### Designer response

- **Framework decision and rationale (accept, revise, defer or decline):**
- **Experiment decision and rationale (accept, revise, defer or decline):**
- **Reply to Astra:**
- **Agreed next check and owner:**
