"""LinkedIn visual (1080 x 1350, 4:5): every skill kit on two tables, plus how the LLMs did.
Reads results/exp6_toolkit.csv, results/exp7_llm.csv and results/llm_reference.csv."""
import csv
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'results')
if any('Inter' in f.name for f in font_manager.fontManager.ttflist):
    plt.rcParams['font.family'] = 'Inter'

INK, INK2, GRID, SURFACE, MUTED = '#191919', '#666666', '#e6e6e6', '#ffffff', '#c4c9d1'
BLUE, ORANGE, AQUA, YELLOW, VIOLET = '#257de0', '#f47230', '#11a384', '#d39306', '#7b5ce0'


def read(name):
    p = os.path.join(RES, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


kits = {}
for r in read('exp6_toolkit.csv'):
    kits.setdefault(r['player'], {})[r['field']] = float(r['win_rate'])
llm = read('exp7_llm.csv')
ref = {r['seat']: float(r['win_rate']) for r in read('llm_reference.csv')}
games_total = sum(int(r['games']) for r in read('exp6_toolkit.csv'))

fig = plt.figure(figsize=(5.4, 6.75), dpi=200, facecolor=SURFACE)
fig.text(0.07, 0.950, 'The perfect Bluff player depends on the table', fontsize=15.5, fontweight='bold', color=INK)
fig.text(0.07, 0.921, f'One player with any mix of four skills against three opponents. {games_total:,} simulated',
         fontsize=7.8, color=INK2)
fig.text(0.07, 0.905, 'games, seats shuffled. Fair share is 25%.', fontsize=7.8, color=INK2)

# ---------------------------------------------------------------- panel 1: every kit on two tables
ax = fig.add_axes([0.13, 0.43, 0.80, 0.415])
# name: (label, colour, text position in data units or None for an offset, offset in points, alignment)
HIGHLIGHT = {
    'Honest + Count + Memory': ('Honest + count + memory', BLUE, None, (-10, 11), 'right'),
    'Count + Memory + Trick': ('Count + memory + trick (Shark)', AQUA, (32.7, 80.5), None, 'right'),
    'Count + Trick': ('Count + trick', ORANGE, None, (-9, 15), 'right'),
    'No tools': ('No skills', INK2, None, (9, 9), 'left'),
    'Honest': ('Honesty only', INK2, None, (9, -12), 'left'),
}
for name, v in kits.items():
    if name not in HIGHLIGHT:
        ax.scatter(v['typical'] * 100, v['casual'] * 100, s=22, color=MUTED, zorder=2, edgecolor=SURFACE, linewidth=0.8)
back = dict(facecolor=SURFACE, edgecolor='none', pad=0.25, alpha=0.9)
for name, (label, col, pos, off, ha) in HIGHLIGHT.items():
    v = kits[name]
    x, y = v['typical'] * 100, v['casual'] * 100
    ax.scatter(x, y, s=60, color=col, zorder=4, edgecolor=SURFACE, linewidth=1.2)
    stats = f'{y:.0f}% casual · {x:.0f}% careful'
    if pos:
        ax.annotate(label, (x, y), xytext=pos, textcoords='data', fontsize=7.3, fontweight='bold', color=INK,
                    ha=ha, va='center', zorder=5, bbox=back,
                    arrowprops=dict(arrowstyle='-', color=INK2, lw=0.6, shrinkA=2, shrinkB=4))
        ax.annotate(stats, (pos[0], pos[1]), xytext=(0, -9.5), textcoords='offset points', fontsize=6.6, color=INK2,
                    ha=ha, va='center', zorder=5, bbox=back)
    else:
        ax.annotate(label, (x, y), xytext=off, textcoords='offset points', fontsize=7.3, fontweight='bold',
                    color=INK, ha=ha, va='center', zorder=5, bbox=back)
        ax.annotate(stats, (x, y), xytext=(off[0], off[1] - 9.5), textcoords='offset points', fontsize=6.6,
                    color=INK2, ha=ha, va='center', zorder=5, bbox=back)
ax.axvline(25, color=INK2, linestyle=(0, (2, 2)), linewidth=0.8, zorder=1)
ax.text(25.25, 29.3, 'fair share vs careful players', fontsize=6.3, color=INK2, va='bottom')
ax.set_xlim(11, 33)
ax.set_ylim(28, 96)
ax.set_xticks([15, 20, 25, 30])
ax.set_xticklabels(['15%', '20%', '25%', '30%'], fontsize=6.8, color=INK2)
ax.set_yticks([40, 60, 80])
ax.set_yticklabels(['40%', '60%', '80%'], fontsize=6.8, color=INK2)
ax.set_xlabel('Win rate against careful players (they count their own cards)  →', fontsize=7.2, color=INK, labelpad=5)
ax.set_ylabel('Win rate against casual players  →', fontsize=7.2, color=INK, labelpad=4)
ax.grid(color=GRID, linewidth=0.6, zorder=0)
for s in ('top', 'right'):
    ax.spines[s].set_visible(False)
for s in ('left', 'bottom'):
    ax.spines[s].set_color(GRID)
ax.tick_params(length=0)
fig.text(0.07, 0.868, 'Each dot is one mix of skills: honesty, counting your own cards, remembering', fontsize=7.6, color=INK)
fig.text(0.07, 0.852, 'the table, and a trick (fake a set you really hold, then play the real one).', fontsize=7.6, color=INK)

# ---------------------------------------------------------------- panel 2: the LLMs at the table
ax2 = fig.add_axes([0.36, 0.085, 0.57, 0.215])
rows = []
if 'coin-flipper' in ref:
    rows.append(('Coin-flipper bot', ref['coin-flipper'], None, MUTED))
if 'Counter' in ref:
    rows.append(('Counter bot', ref['Counter'], None, MUTED))
for r in sorted(llm, key=lambda r: float(r['win_rate'])):
    rows.append((f"{r['player']}", float(r['win_rate']), (float(r['ci_low']), float(r['ci_high'])), VIOLET))
if 'Shark' in ref:
    rows.append(('Shark bot', ref['Shark'], None, AQUA))
rows.sort(key=lambda r: r[1])
y = list(range(len(rows)))
for yi, (lab, v, ci, col) in zip(y, rows):
    ax2.barh(yi, v * 100, height=0.62, color=col, edgecolor=SURFACE, linewidth=1, zorder=3)
    if ci:
        ax2.plot([ci[0] * 100, ci[1] * 100], [yi, yi], color=INK, linewidth=1.0, zorder=4)
    ax2.text((ci[1] if ci else v) * 100 + 1.0, yi, f'{v:.0%}', va='center', fontsize=8,
             fontweight='bold' if col == VIOLET else 'normal', color=INK, zorder=5,
             bbox=dict(facecolor=SURFACE, edgecolor='none', pad=0.6))
ax2.set_yticks(y)
ax2.set_yticklabels([r[0] for r in rows], fontsize=7.8, color=INK)
ax2.set_xlim(0, 60)
ax2.set_xticks([0, 25, 50])
ax2.set_xticklabels(['0%', '25%', '50%'], fontsize=6.8, color=INK2)
ax2.axvline(25, color=INK2, linestyle=(0, (2, 2)), linewidth=0.8, zorder=2)
ax2.grid(axis='x', color=GRID, linewidth=0.6, zorder=0)
for s in ('top', 'right', 'left'):
    ax2.spines[s].set_visible(False)
ax2.spines['bottom'].set_color(GRID)
ax2.tick_params(length=0)
n_llm = min((int(r['games']) for r in llm), default=0)
fig.text(0.07, 0.345, 'Then I gave the empty seat to an AI', fontsize=10.5, fontweight='bold', color=INK)
fig.text(0.07, 0.326, f'Same table: a coin-flipper, a counter and the Shark (count + memory + trick). '
         f'Win rate in that seat;', fontsize=7.2, color=INK2)
fig.text(0.07, 0.311, f'bots over 20,000 games, each AI over {n_llm} games via OpenRouter, lines show 95% ranges.',
         fontsize=7.2, color=INK2)
fig.text(0.07, 0.018, 'Taiyab Khan  ·  Bluff Simulator, built in Python  ·  github.com/data-professional-taiyabkhan/bluff-simulator',
         fontsize=6.0, color=INK2)

out = os.path.join(RES, 'bluff_linkedin.png')
fig.savefig(out, dpi=200, facecolor=SURFACE)
print(out)
