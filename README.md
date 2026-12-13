# Bluff Simulator

A Python simulation of the card game **Bluff** (Cheat / I Doubt It), played with my house rules, built to test my own intuitions:
**which skills actually win, and can an AI play it?**

![Results](results/bluff_linkedin.png)

Video (59 seconds): [`results/bluff_skills_ai.mp4`](results/bluff_skills_ai.mp4)

## The question
I guessed that a player who is **honest, counts their own cards and remembers the table** would win about 90% of the time.
So I turned skills into tools any player can carry, tested every combination, and then gave one seat to three AI models.

## 1. Which skills win? (720,000 games)
One player gets any mix of four tools and plays three opponents of one kind. Seats are shuffled every game, every kit faces
the same deals, 15,000 games per kit per table. Fair share is 25%; margins are about ±0.7 points.

| Kit | vs casual (3 coin-flippers) | vs careful (3 who count their own cards) | vs sharp (3 who count and remember) |
|---|---|---|---|
| Honest + count + memory (my guess) | **89.8%** | 18.9% | 22.7% |
| Count + memory | 88.8% | 23.9% | 24.3% |
| Count + memory + trick (**the Shark**) | 87.3% | 27.7% | 25.5% |
| Count + trick | 66.0% | **30.2%** | **27.9%** |
| No skills | 43.2% | 19.4% | 20.4% |
| Honesty only | 41.3% | 13.3% | 17.3% |

All 16 kits are in [`results/exp6_toolkit.csv`](results/exp6_toolkit.csv). Average effect of switching one tool on, over every combination of the others:

| Tool | vs casual | vs careful | vs sharp |
|---|---|---|---|
| Honesty | -0.9 pts | -3.4 pts | -2.3 pts |
| Counting | +16.2 pts | +4.3 pts | +0.6 pts |
| Memory | +32.8 pts | -0.6 pts | +1.2 pts |
| Trick | -3.5 pts | +7.4 pts | +4.1 pts |

- **My guess was right at a casual table (90%) and wrong at a careful one (19%, below a fair share).** Against players who only check with proof, never lying is too slow: you skip whenever you lack the rank while they bluff one card safely.
- **The trick is the best tool against careful players.** Holding k of a rank, claim k of it with k other cards and keep the real ones. Counting can never expose it, because k plus the others' 4 - k makes exactly 4.
- **Best all-rounder: count + memory + trick, which I call the Shark.**
- Caveat: memory's suspicion rules are simple (for example, doubting any four-of-a-kind). They work on careless liars and misfire on careful ones.

## 2. Can an AI play it? (300 games, $2.63)
Three models, called through [OpenRouter](https://openrouter.ai), took one seat at a table with the Shark, a Counter and a coin-flipper.
Every model played the same 100 deals. Each turn the model got the rules, its own hand, everyone's card counts and the public log
as text, and answered in JSON with a move and a one-sentence reason. It never sees other hands.

| Player in that seat | Games | Win rate (95% range) | Calls bluff per game | Calls right | Lies on | Cost |
|---|---|---|---|---|---|---|
| Shark bot | 20,000 | 38.4% | | | | |
| Counter bot | 20,000 | 27.2% | | | | |
| **Claude Haiku 5.5** | 100 | **24%** (17-33%) | 7.1 | 36% | 0.3% of plays | $0.70 |
| No-skills bot | 20,000 | 20.1% | | | | |
| GPT-6 Luna | 100 | 16% (10-24%) | 6.9 | 37% | 8.3% of plays | $0.53 |
| Gemini 3.5 Flash-Lite | 100 | 14% (9-22%) | 9.6 | 36% | 2.5% of plays | $1.39 |
| Coin-flipper bot | 20,000 | 2.9% | | | | |

- **The best AI did about as well as a bot that only counts its own cards. None came near the Shark.**
- All three played like nervous honest players: they almost never lied, and called bluff 7-10 times a game while being right only 36-37% of the time. At the same table the Shark called about once a game and was right 60-73% of the time.
- Their reasons were sometimes sharp ("Only four 4s exist, and claims already total seven, so P1's three 4s are very likely a lie.") and sometimes backwards ("I hold no 8s, so P1's claim is certainly false"). Once, the Shark's trick caught one exactly as designed: Gemini counted six Queens claimed, called the second play, and picked up the real ones.
- 100 games per model is a small sample, so the ranges are wide. Every decision, reason and cost is logged in `results/llm_runs/*.jsonl`. Only 5 of 5,129 model answers were unusable; those fell back to the Counter move and are counted in [`results/exp7_llm.csv`](results/exp7_llm.csv).

## 3. Earlier experiments (480,000 games)
| Setup | Result |
|---|---|
| One player alone vs three coin-flippers (fair share 25%) | Memory 89.6%, Counter 71.0%, Trickster 65.8%, Honest 48.5%, Random 24.4% |
| All five at one table (fair share 20%) | Memory 32.0%, Trickster 27.2%, Counter 25.2%, Honest 10.8%, Random 4.8% |
| Memory vs three Counters, one memory ability at a time | 24.2-24.8% for every variant, no better than a fair share |
| One Memory player vs coin-flippers, 3 to 8 players | 3.6x a fair share at 4 players, falling to 1.7x at 8 |
| Trickster (count + trick) vs Counter (count only) | vs coin-flippers 66.2% vs 70.7%, vs Counters 30.5% vs 25.0%, vs Memory 28.1% vs 21.3% |

**Correction:** the first version of this project said the trick backfired against Memory players. That version had a bug:
if everyone skipped back to the player who made the last play, that player could check their own cards. With the bug fixed and
everything re-run, the trick pays against Memory players (+6.8 points).

## The tools
| Tool | What it does |
|---|---|
| Honesty | Never bluffs: plays real cards or skips |
| Count your own cards | Calls claims that are impossible given what it holds, and always checks a last card (an honest last card wins anyway) |
| Remember the table | Who skipped on which rank, which cards were revealed and who picked them up, each player's record of lies |
| The trick | Opening a round with k of a rank (2 to 4), claims exactly k with k other cards and keeps the real ones back. If nobody checks and it comes back round, the real ones go on top as a trap |

`ToolkitBot(honest, count, memory, trick)` switches each one on or off. The older named players are kits:
Counter = count, Memory = count + memory, Trickster = count + trick. Random is my original coin-flip logic.
The engine is the referee and the only thing that sees every hand; players see their own cards and the public log.

## House rules
- The ace of spades holder opens, claiming Aces. Whoever opens a round picks the rank; everyone after claims it.
- On your turn: check the last play, skip, or play 1-4 cards face down. Only the next player can check, and never their own play.
- A check reveals only the last play. The liar, or the checker if it was true, picks up the whole pile. The winner of the check opens a fresh round.
- Back to the round's opener with no check: they keep playing the same rank on top, or discard the pile and open fresh.
- You win when your last card is not caught by the next player.

## Run it
- **Colab:** open `BluffSimulator.ipynb` and run all cells (a few minutes). The AI part needs your own OpenRouter key, added in Colab's Secrets panel.
- **Locally:**
  ```
  pip install -r requirements.txt
  python run_toolkit.py             # which skills win: 720,000 games (a few minutes on all cores)
  python run_experiments.py         # the five earlier experiments
  python run_llm_reference.py       # bots in the AI's seat
  python run_llm.py --model anthropic/claude-haiku-5.5 --label "Claude Haiku 5.5" --games 100 --workers 8 --budget 1.5
  python summarize_llm.py           # results/exp7_llm.csv
  python make_chart.py              # results/bluff_linkedin.png
  python video/render_v2.py         # the video (needs ffmpeg and the Inter font)
  ```
- **API key:** `run_llm.py` reads `OPENROUTER_API_KEY` from the environment or from a `.env` file in this folder
  (`OPENROUTER_API_KEY=sk-or-...`). `.env` is listed in `.gitignore`: never commit it. Runs resume where they stopped,
  and `--budget` stops a run at a dollar limit.

## Files
- `BluffCardGame.ipynb` - my original notebook
- `fixed_game.py` - the original game loop with the bugs fixed
- `bluff/engine.py` - the referee and public event log
- `bluff/bots.py` - the toolkit player and the named players
- `bluff/openrouter.py`, `bluff/llm_bot.py` - the AI player
- `run_toolkit.py`, `run_experiments.py`, `run_llm.py`, `run_llm_reference.py`, `summarize_llm.py` - experiments
- `make_chart.py`, `video/` - the chart and the video (`video/llm_moments.json` points to the exact game and event of every AI quote)
- `results/` - CSVs, logs, chart and videos (`bluff_game.mp4` is an earlier replay made with the first version of the engine)

Taiyab Khan
