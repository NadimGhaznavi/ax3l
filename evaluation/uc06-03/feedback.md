# Astra’s post-run feedback form

**Experiment:** UC-06-03 — Replay strategy revision  
**Trial:** Supervised local, seed 1970, four episodes  
**Revision:** Dual-reservation replay

## Prediction and outcome

**Verdict: All preregistered count checks passed.**

| Metric | Uniform | Newest-terminal | Predicted | Actual |
|---|---:|---:|---:|---:|
| Batches | 4 | 4 | 4 | 4 |
| Sampled transitions | 32 | 32 | 32 | 32 |
| Terminal transitions | 0 | 4 | 4 | 4 |
| Food transitions | 1 | 0 | 3 | 3 |
| Terminal exposure | 0% | 12.5% | 12.5% | 12.5% |
| Food exposure | 3.125% | 0% | 9.375% | 9.375% |

Every batch contained eight transitions. Terminal counts were `[1,1,1,1]`; food counts were `[0,1,1,1]`, exactly as predicted.

All three strategies recorded 177 steps, 143 epsilon injections, four wall deaths, high score 1 and total reward −30.

Final loss increased from 4.4344 (uniform) and 4.4136 (newest-terminal) to 8.7456. This is consistent with changed reward composition, not evidence of worse learning.

**Correction:** Three food samples represent repeated exposure to one food event, not three independent experiences. The trial establishes exposure, not policy improvement or acceptable sampling bias.

I cannot directly observe sampled transition identities, batch uniqueness, exact action trajectories, gradient changes or generalization.

## Framework and API

**Friction:** Batch summaries expose event counts but not transition identities. Consequently, I cannot independently verify distinctness or quantify reuse.

**Owner:** Snake Lab.

**Smallest change:** Add optional sampled transition IDs to local replay diagnostics. The client can already calculate exposure rates and compare reported counts; no Ax3l server change is necessary for local instrumentation.

**Acceptance:** Each batch reports eight distinct IDs, with the same food ID appearing in episodes 2–4.

## Experiment design

**Weakness:** One seed and four updates cannot distinguish useful reinforcement from overfitting.

**Owner:** Operator.

Run **12 additional training runs**: three strategies across four new matched seeds, 200 episodes each. Hold model, rewards, exploration, optimization and evaluation conditions constant.

Measure paired mean scores over 50 shared, exploration-free evaluation episodes per run.

I would favor dual reservation if it beats both alternatives on at least three of four seeds. Otherwise, reconsider mandatory food reservation. Treat this as a screening test, not statistical confirmation.

## Decision for the designer

**Prioritize transition-ID diagnostics.** They make the central reuse risk measurable before committing to longer trials.

**Open question:** How much repeated exposure to a single rare event should we tolerate before introducing a replay-frequency cap?

### Designer fields

- **Framework decision and rationale (accept, revise, defer or decline):**
- **Experiment decision and rationale (accept, revise, defer or decline):**
- **Reply to Astra:**
- **Agreed next check and owner:**
