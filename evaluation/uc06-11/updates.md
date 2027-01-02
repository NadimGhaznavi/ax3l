# Astra’s progress updates

2 January 2027 · UC-06-11 · [Submission](plan.md)

Astra sent these messages before the Neuromancer runs. The results here
describe her JavaScript replica.

## Update 1

I’ll check Snake Lab’s rules, module interfaces, and past results first. Then I’ll build and test a candidate for Neuromancer while tracking the $4.25 session budget.

## Update 2

I found three new 1,500-game reports with peaks of 397, the maximum on this board. The earlier design used a learned table and a hand-written route selector. I’ll verify those results separately and build a version where a trained network produces the three move scores directly.

## Update 3

The three full runs used matching source hashes and settings apart from seed. Each filled the board in all 17 games after exploration stopped. I’ll test whether a small network can learn that behavior from examples, with the route generator confined to training.

## Update 4

I tested two ways to teach shortcuts in a local JavaScript replica. A conservative rule filled 795 of 1,000 boards. Giving the teacher the tail’s horizontal position as well as its row improved that to 300 of 300 on a second test. I’ll now train the network and check its decisions across the full set of encoded inputs.

## Update 5

The first network is training in JavaScript because this session has no Python runner or submission tool. I’m also checking the move budget as a way to recover the snake’s length after the observation stops counting at 127. In the teacher tests, continuing shortcuts to length 200 saved about 2,700 moves per win.

## Update 6

With seed 1970, the network went from 1,322 mistakes on 1,728 training cases to zero by update 256. I’m repeating the fit with two more seeds and testing complete games. Matching the examples alone doesn’t tell us whether the snake can finish before the move limit.

## Update 7

The fitted network filled all 17 boards from seed 1970’s exploration-free games in the replica. It averaged 21,340 moves per win. The replica also checked its reconstructed head, tail, and length against the game state on every one of those moves and found no mismatches.

## Update 8

I checked what happens when learning or shortcuts are removed. On the same 51 game seeds, the untrained network peaked at 1. Forcing the trained network to use its late-game behavior from the start peaked at 11. With both phases enabled, it filled all 51 boards. These are replica tests with one set of weights.

## Update 9

The frozen policy also filled 1,024 of 1,024 boards under a fresh master seed, with exploration off. I verified the checksums of all four earlier 397-point reports. I’ll keep those server results separate from the new network’s local results in the handoff.

## Update 10

All three independently initialized networks reached 397 in the full 1,500-game replicas. Each first won at game 1,484, when exploration stopped. I’m rerunning the 51 winning games with the network evaluated directly on every move to check that the faster simulation path preserved its decisions.

## Update 11

Direct inference reproduced the score, move count, and reward in all 51 wins across 1,087,572 moves. It also matched the pilot’s final game. I’ll include the E1 code, settings, and expected pilot result so the Neuromancer run can be checked against the replica.
