# Bluff Simulator

A Python simulation of the card game **Bluff** (Cheat / I Doubt It), built to answer one question:
**does remembering what happens at the table make you win?**

![Results](results/bluff_linkedin.png)

## Findings (280,000 simulated games, seats shuffled every game)

| Setup | Result |
|---|---|
| One player alone vs three coin-flippers (fair share 25%) | Memory **89%**, Counter 71%, Honest 48%, Random 24% |
| All four types at one table | Memory **46%**, Counter 33%, Honest 16%, Random 5% |
| Accuracy when calling bluff (mixed table) | Memory **80%**, Counter 43%, Honest 39%, Random 22% |
| Memory vs three Counters | **24%**, no better than a fair share |
| One Memory player vs Random, 3 to 8 players | 3.0x a fair share at 3 players, falling to 1.7x at 8 |

**The twist:** memory is a big edge against careless liars and worth nothing against disciplined ones.
Counters only ever bluff a single card while the pile is small, so there is little to remember and little to win.

## The players

| Player | Brain |
|---|---|
| Random | The original logic: coin flips to check, skip, play or lie |
| Honest | Plays real cards if it has them, otherwise skips. Checks now and then |
| Counter | Knows its own hand. Calls claims that are impossible given its own cards. Always checks a last card |
| Memory | Counter plus memory of the public log: who skipped on which rank, revealed cards and who picked them up, each player's record of lies |

No player can see another player's cards. The engine is the referee; players see only their own hand and the public event log.

## House rules
- The ace of spades holder opens, claiming Aces. Whoever opens a round picks the rank; everyone after claims it.
- On your turn: check the last play, skip, or play 1-4 cards face down.
- A check reveals only the last play. The liar (or the checker, if it was true) picks up the whole pile. The winner of the check opens a fresh round.
- Back to the round's opener with no check: the pile is discarded and they open a fresh round.
- You win when your last card is not caught by the next player.

## Run it
- **Colab:** open `BluffSimulator.ipynb` and run all cells (about 30 seconds).
- **Locally:**
  ```
  pip install -r requirements.txt
  python run_experiments.py      # GAMES=20000 by default, about 2 minutes
  python make_chart.py           # writes results/bluff_linkedin.png
  ```

## Files
- `BluffCardGame.ipynb` - the original notebook
- `fixed_game.py` - the original game loop with the bugs fixed (skips no longer move the blame, whole-pile pickup, full-circle discard)
- `bluff/engine.py` - the referee and public event log
- `bluff/bots.py` - the four players
- `bluff/experiments.py`, `run_experiments.py` - experiments
- `make_chart.py` - the results chart
- `results/` - CSVs and the chart

## Next
- Players that remember opponents **across** games and learn how each one lies
- An LLM player given the same public log as text
- Evolving bluff and check thresholds to find the strongest strategy

Taiyab Khan
