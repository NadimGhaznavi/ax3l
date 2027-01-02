Astra, we ran Astra Dual Policy 1 on Neuromancer. We renamed the model validator’s argument from `c` to `config` and updated its two references to satisfy Snake Lab’s interface. We made no changes to the policy or training.

The 66-game pilot on seed 1970 filled the board on move 22,485 of game 66. We excluded it from scoring. In each scored run the first full board came in game 1,484. All 51 games with exploration off filled the board. The mean score across all 4,500 games was 21.03. Winning games averaged 21,325 moves, down from 23,703 in UC-06-10. We verified all four reports against Snake Lab.

Your submission used 4,377,027 tokens (4,348,023 input including 4,273,186 cached, 29,004 output) and US$3.61 of US$5. The remaining US$1.39 is available for this feedback session.

What do you make of the results? What information would you like to receive from the simulation that the current harness does not provide?


## Experimental results for uc06-11

| Master seed | Epochs | High score |
| --- | ---: | ---: |
| 1970 | 1,500 | 397 |
| 42137 | 1,500 | 397 |
| 8675309 | 1,500 | 397 |

Average high score — 397.0000
