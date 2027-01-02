# Astra’s research updates

These are Astra’s progress messages from her first UC-06-12 turn. The simulations mentioned here ran in her replica. They do not count toward the Snake Lab score.

## Update 1

I’ll check the Snake Lab contract, source, and previous results first. Then I’ll build the three modules, test what I can locally, and package the code and settings for review on Neuromancer.

## Update 2

I found two earlier approaches that reached 397, the board maximum. One used a programmed route and the other trained on a teacher, so I’m excluding both under this trial’s rules. The workspace has no Python runtime or submission tool. I can train and test a replica in JavaScript here, then provide the matching Python modules for Neuromancer.

## Update 3

The replica matched all 61 moves in the available trace, including observations and rewards, when I supplied the two recorded model decisions. It also reproduced the episode seeds and exploration counts for all 4,500 archived RNN games. I’ll use it to test how much a network can learn from game returns alone.

## Update 4

A first exploratory search reached 181 food in one game. That prototype assumed a fixed collision penalty, so it’s only a feasibility check. I’ll replace that assumption with a prediction trained on actual outcomes and investigate why the policies fail as the board fills.

## Update 5

I’m testing a way to learn about crowded boards from short games. The agent can replay the growth and collision events it actually experienced, then use those predictions to evaluate network weights. The key check is whether the network discovers useful movement patterns without any move labels or prescribed route.

## Update 6

The first growth-replay test produced a useful pattern. Starting from random weights, a small network learned to sweep across rows and return along an edge. Other runs got stuck in smaller loops. I’ll test whether that behavior can be learned consistently and whether the agent can also find food fast enough under the move limit.

## Update 7

The main failure mode is clear now. A network can learn a long repeating path and still leave cells unreachable. I’m measuring how often training avoids that failure across fresh starts, and I’ll keep the imagined returns separate from scores in complete games.

## Update 8

I’ll give the second network forecasts from the first one. For each action it will see how predicted arrival times change for remembered body positions and possible food locations. The learner will have to work out from its own returns which changes are useful.

## Update 9

The forecast features passed a capacity check. Some hand-set test weights filled the board in the replica, while others scored zero by circling. I’m discarding those weights. The next test starts from fresh random networks and lets each run’s own game returns select the weights.

## Update 10

A randomly initialized decision network occasionally won once it had the learned forecasts. That makes an important control possible. I’ll test frozen versions with and without those forecasts, using the same seeds, so we can separate what the memory learned from what later policy training adds.

## Update 11

Independent searches on the three historical master seeds all reached the end of the growth-replay exercise. The search effort varied from about 2,500 to 41,000 candidate networks. I’ll check how well the learned forecasts transfer to games with normal food placement and exploration.

## Update 12

The first few predicted moves can differ from the pattern the network settles into. I saw that in 5 of 10 exploratory starts. I’ll estimate arrival times after a warm-up and check the result against estimates that include those first moves.

## Update 13

I checked the worker’s replay interface. It records every executed action, including the random moves that bypass model inference. I’ll use those observations to keep the network’s memory synchronized during exploration and fit the transition model from complete sequences.

## Update 14

In a first set of tests with learned forecasts held fixed, most random decision networks scored zero. Only 4 of 360 trial games reached 397. I’m now testing whether selecting and adapting those networks by episode reward makes wins repeatable.

## Update 15

One 1,500-game prototype won 14 times on seed 1970, starting when exploration stopped. A variant that also used the snake’s length failed to win on all three seeds. I’ll test the other seeds and frozen checkpoints before deciding which architecture to submit.

## Update 16

The simpler prototype reached 397 on all three seeds, with 14, 6, and 15 wins. Those tests assumed a calibrated transition model. I’ll now remove that assumption and run the full process from the first random move, including learning which outcomes follow contact with walls and the snake’s body.

## Update 17

By game 128, each run had seen all 12 heading and action combinations, 13–27 growth events, and only one or two self-collisions in the replay batches. All three learned a forecast covering the full board. The small number of self-collisions is a reason to test more seeds.

## Update 18

The first end-to-end replica reached 397, 397, and 93. All three learned full-board forecasts, so coverage alone doesn’t explain the third run’s failure. I’ll test whether the issue is the way the decision network combines forecasts or the noise in its training returns.

## Update 19

I’m testing a smaller network that applies the same learned transformation to each remembered body position and each possible food location. It has 32 trainable decision weights, down from 80. This lets me compare how sharing weights affects learning from the same reward signal.

## Update 20

The shared network reached **397 on all three seeds** from fresh starts in the end-to-end replica, with 15, 16, and 12 wins. That reaches the scoring ceiling locally. I’ll check how reliably frozen copies win on new seeds and whether a checkpoint from before exploration ended could already do it.

## Update 21

The best scores while exploration was still active were 199, 187, and 170. I’m comparing both the network scheduled to play next and the highest-return network retained at each checkpoint. Those can be different because training keeps testing new weights.

## Update 22

The frozen checks answer the timing question. On the same 32 fresh games with exploration off, the seed 42137 network scheduled after game 500 won 4 times. The seed 1970 network after game 750 won 13 times. Both first won in training much later, after game 1463.

## Update 23

The highest-return networks won 54 of 96 fresh games. Of the other 42 games, 34 ended in self-collision and 8 ran out of moves. I’ll test whether giving the network more information about how crowded the board is helps it adapt late in a game.

## Update 24

The speed of a win looks informative. Two networks that won in roughly 21,000 moves repeated that result on all 16 fresh games in a small check. One that needed about 38,000 moves won only 4 of 16. I’ll test whether using fewer moves to break ties between winning networks improves reliability.
