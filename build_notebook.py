"""Builds BluffSimulator.ipynb from the source files so the notebook and the package never drift."""
import json
import os

import nbformat as nbf

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.path.dirname(HERE)


def src(path):
    return open(os.path.join(HERE, path), encoding='utf-8').read()


def strip_imports(code, prefixes=('from .', 'from bluff')):
    return '\n'.join(l for l in code.splitlines() if not l.startswith(prefixes))


def must_replace(code, old, new):
    assert old in code, f'not found: {old[:60]}'
    return code.replace(old, new)


FIXED = os.path.join(HERE, 'fixed_game.py')
fixed = open(FIXED if os.path.exists(FIXED) else os.path.join(SCRATCH, 'fixed_loop.py'), encoding='utf-8').read()
fixed_body = fixed.split("if __name__ == '__main__':")[0].rstrip()
helpers, run_game = fixed_body.split('def run_game(', 1)
run_game = 'def run_game(' + run_game

toolkit = strip_imports(src('run_toolkit.py'))
toolkit = must_replace(toolkit, "OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')", "OUT = 'results'")
toolkit = must_replace(toolkit, "N = int(os.environ.get('GAMES', 15000))",
                       "N = 3000   # games per kit per table. The published results used 15,000 (720,000 games in all).")
toolkit = must_replace(toolkit, 'from multiprocessing import Pool', 'from multiprocessing import get_context')
toolkit = must_replace(toolkit, 'with Pool() as pool:', "with get_context('fork').Pool() as pool:")

exp_script = strip_imports(src('run_experiments.py'))
exp_script = must_replace(exp_script, "OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')", "OUT = 'results'")
exp_script = must_replace(exp_script, "N = int(os.environ.get('GAMES', 20000))",
                          "N = 3000   # games per setup. The published results used 20,000.")

reference = strip_imports(src('run_llm_reference.py'))
reference = must_replace(reference, "ROOT = os.path.dirname(os.path.abspath(__file__))", "ROOT = '.'")
reference = must_replace(reference, "N = int(os.environ.get('GAMES', 20000))",
                         "N = 4000   # games per seat. The published results used 20,000.")

openrouter = must_replace(src('bluff/openrouter.py'), "ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))",
                          "ROOT = '.'")

chart = must_replace(src('make_chart.py'), "HERE = os.path.dirname(os.path.abspath(__file__))\nRES = os.path.join(HERE, 'results')",
                     "RES = 'results'")
chart = must_replace(chart, "matplotlib.use('Agg')\n", '')
chart += "\nplt.close(fig)\nfrom IPython.display import Image, display\ndisplay(Image(out, width=540))\n"

# the LLM results from my own run, embedded so the chart works without an API key
llm_csv = open(os.path.join(HERE, 'results', 'exp7_llm.csv'), encoding='utf-8').read().strip()
moments = json.load(open(os.path.join(HERE, 'video', 'llm_moments.json'), encoding='utf-8'))
quotes = '\n'.join(f"- **{m['model_label']}**, after \"{m['claim']}\": *\"{m['why']}\"* {m['outcome']}"
                   for m in moments['moments'])
F = json.load(open(os.path.join(HERE, 'results', 'findings.json'), encoding='utf-8'))

md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
cells = [
    md("""# Bluff Simulator
**Taiyab Khan** · [GitHub](https://github.com/data-professional-taiyabkhan/bluff-simulator)

A simulation of the card game *Bluff* (also called Cheat or I Doubt It), played with my house rules, built to test my intuitions:
**which skills actually win, and can an AI play it?**

**House rules**
- The player with the ace of spades opens, claiming Aces. Whoever opens a round picks the rank; everyone after claims that rank.
- On your turn you can **check** the last play, **skip**, or **play** 1-4 cards face down. Only the next player can check, and you can never check yourself.
- A check reveals only the last play. The liar, or the checker if it was true, picks up the **whole pile**. The winner of the check opens a fresh round.
- If the turn comes all the way back to the round's opener with no check, they choose: **keep playing** the same rank on top, or **discard** the pile and open a fresh round.
- You win when your last card is not caught by the next player.

Part 1 is my original game loop with its bugs fixed. Part 2 is the research engine. Part 3 tests every combination of skills. Part 4 sits real AI models at the table."""),
    md("""## Part 1 - The original game, fixed

What was wrong and what changed:
1. **Skips moved the blame.** After a skip, `curr_player` pointed at whoever skipped, so a later check punished the skipper instead of the liar. Now `last_player` remembers who actually played, and skips never change it.
2. **Only the last play was picked up.** Earlier plays stayed in the middle forever (about 32 of 52 cards in a 4-player game). Now the loser takes the **whole pile**.
3. **Full circle rule added.** Back to the round's opener with no check: they keep playing the same card on top, or discard the pile and open fresh.
4. **You could check yourself.** If everyone skipped back to the player who made the last play, that player could check their own cards. Now `last_player != turn` is required to check.
5. **Winning.** You only win if your last play survives the next player's chance to check.
6. **`n` was overwritten.** `n` meant number of players, then got reused for number of cards. Renamed to `num_cards`."""),
    code(helpers.strip()),
    code(run_game.strip()),
    code("n = 5   # number of players. Or: n = int(input('Number of Players playing: '))\n"
         "winner, steps, total_cards = run_game(n)\n"
         "print('cards accounted for:', total_cards, '/ 52')"),
    md("**Stress test.** Play 24,000 games with 3 to 10 players and check that all 52 cards are always somewhere: in a hand, in the middle or discarded."),
    code("errors = 0\n"
         "for players_n in range(3, 11):\n"
         "    for s in range(3000):\n"
         "        w, steps, total = run_game(players_n, seed=s, verbose=False)\n"
         "        errors += total != 52\n"
         "print('games: 24000   card-count errors:', errors)"),
    md("""## Part 2 - The engine and the skills

The engine is the **referee**: it is the only thing that sees every hand. Each player sees only its own cards plus the **public log** (who claimed what, who skipped, what a check revealed, who picked up). That is the same information a person at the table has.

Skills are **tools any player can carry**, not separate players. `ToolkitBot(honest, count, memory, trick)` switches each one on or off:

| Tool | What it does |
|---|---|
| **Honesty** | Never bluffs: plays real cards or skips |
| **Count your own cards** | "You claim three 7s but I hold two 7s, so you're lying." Also always checks a last card, since an honest last card wins anyway |
| **Remember the table** | Who skipped on which rank ("skipped on 7s, now claims 7s"), which cards were revealed and who picked them up, each player's record of lies |
| **The trick** | Holding k of a rank (2, 3 or 4), open by claiming exactly k of it with k *other* cards and keep the real ones back. Counting can never prove it, because k plus the others' 4 - k makes exactly 4. If nobody checks and it comes back round, the real ones go on top as a trap |

With no tools a player still plays real cards when it has them, bluffs one card while the pile is small, and checks on a 10% hunch. The older named players are just kits: **Counter** = count, **Memory** = count + memory, **Trickster** = count + trick. **Random** is my original coin-flip logic."""),
    code(strip_imports(src('bluff/engine.py'))),
    code(strip_imports(src('bluff/bots.py'))),
    code(strip_imports(src('bluff/experiments.py'))),
    md("**Watch one game** between the Shark (count + memory + trick), a coin-flipper, a Memory player and a Counter. `real` shows the cards actually played, which the other players never see."),
    code("""bots = [ToolkitBot(count=True, memory=True, trick=True, name='Shark'), RandomBot(), MemoryBot(), CounterBot()]
g = Game(bots, seed=11, record=True)
r = g.play()
name = lambda p: f"P{p}({bots[p].name})"
for e in g.events:
    if e[0] == 'open':    print(f"-- {name(e[1])} opens a round: {e[2]}s")
    if e[0] == 'play':    print(f"   {name(e[1])} claims {e[3]} x {e[2]}   real: {[c[1] for c in e[4]]}")
    if e[0] == 'skip':    print(f"   {name(e[1])} skips")
    if e[0] == 'check':   print(f"   >> {name(e[1])} CHECKS {name(e[2])}: {list(e[5])} -> {'TRUE' if e[4] else 'LIE'}; {name(e[6])} picks up {e[7]}")
    if e[0] == 'discard': print(f"   (back to {name(e[1])}, {e[2]} cards discarded)")
    if e[0] == 'continue': print(f"   (back to {name(e[1])}, nobody checked: keeps going)")
print('WINNER', name(r['winner']))"""),
    md(f"""## Part 3 - Which skills win?

My guess: a player who is **honest, counts their own cards and remembers the table** wins about 90% of the time.

To test it, one player gets every possible mix of the four tools (16 kits) and plays against three opponents of one kind:
- **casual**: three coin-flippers (my original logic)
- **careful**: three players who count their own cards
- **sharp**: three players who count and remember

Fair share at a 4-player table is 25%. Seats are shuffled every game, and every kit faces the same deals. The published run used 15,000 games per kit per table ({F['toolkit_games']:,} games); this cell runs 3,000 so it finishes in about a minute."""),
    code(toolkit.strip()),
    md("""### The five earlier experiments
1. Each named player alone against three coin-flippers.
2. All five at one table (fair share 20%).
3. What is each kind of memory worth? Memory with one ability at a time, against three Counters.
4. Table size: one Memory player against 2 to 7 coin-flippers.
5. Does the trick pay? Trickster (count + trick) against Counter (count only), each against three of the same opponent."""),
    code(exp_script.strip()),
    md(f"""## Part 4 - AI players

`LLMBot` gets exactly what a person at the table knows, written out as text: its own hand, everyone's card counts, the current claim and the last 70 lines of the public log. It never sees other hands. Each turn it answers in JSON with a move and a reason, through [OpenRouter](https://openrouter.ai), so any model can take the seat. If an answer can't be used it makes the Counter move instead and counts it as a fallback, so the results stay honest.

**The table:** the AI, the Shark (count + memory + trick), a Counter and a coin-flipper. Seats shuffled, and every model played the same 100 deals.

To run it yourself: add your key in Colab's **Secrets** panel as `OPENROUTER_API_KEY` (never paste a key into a cell), then uncomment the last cell."""),
    code(openrouter.strip()),
    code(strip_imports(src('bluff/llm_bot.py'))),
    md("**Reference:** the same table with a bot in the AI's seat."),
    code(reference.strip()),
    md(f"""**What happened in my run** ({F['llm_games_total']} games, {F['llm_cost_text']} in API costs). The numbers below are loaded from `results/exp7_llm.csv`, or from the copy embedded in this cell.

Some real reasons the models gave:
{quotes}"""),
    code(f"""import csv, io, os
os.makedirs('results', exist_ok=True)
if not os.path.exists('results/exp7_llm.csv'):
    open('results/exp7_llm.csv', 'w').write('''{llm_csv}
''')
for r in csv.DictReader(open('results/exp7_llm.csv')):
    print(f"{{r['player']:22s}} won {{r['wins']:>3}}/{{r['games']}} = {{float(r['win_rate']):.0%}} "
          f"(95% range {{float(r['ci_low']):.0%}}-{{float(r['ci_high']):.0%}}) | checks per game {{r['checks_per_game']}}, "
          f"right {{float(r['check_accuracy']):.0%}} | bluffed on {{float(r['bluff_rate']):.1%}} of plays | ${{r['cost_usd']}}")"""),
    code("""# Uncomment to play 5 games with any OpenRouter model (about $0.01-0.05 a game)
# from google.colab import userdata
# os.environ['OPENROUTER_API_KEY'] = userdata.get('OPENROUTER_API_KEY')
# client = OpenRouter('google/gemini-3.5-flash-lite')
# wins = {}
# for s in range(5):
#     llm = LLMBot(client, name='AI')
#     bots = [llm, ToolkitBot(count=True, memory=True, trick=True, name='Shark'), CounterBot(), RandomBot()]
#     random.Random(s).shuffle(bots)
#     g = Game(bots, seed=s, record=True); llm.game = g
#     w = bots[g.play()['winner']].name
#     wins[w] = wins.get(w, 0) + 1
#     print('game', s, 'winner', w, '| last reason:', llm.decisions[-1]['answer'].get('why') if llm.decisions else '-')
# print(wins, f'cost ${client.cost:.3f}')"""),
    md("## Part 5 - The chart"),
    code(chart.strip()),
    md(F['findings_md']),
    md("""## Next experiments
- **Remember players across games** (the same friends every week): learn *how* each person lies.
- **Evolve the thresholds** (when to bluff, when to check, when to try the trick) and see what wins.
- **Give the AI a scratchpad**: let it keep its own notes between turns and see if it stops checking honest players."""),
]

nb = nbf.v4.new_notebook()
nb['cells'] = cells
nb['metadata'] = {'kernelspec': {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'},
                  'language_info': {'name': 'python'}, 'colab': {'provenance': []}}
out = os.path.join(HERE, 'BluffSimulator.ipynb')
nbf.write(nb, out)
print(out)
