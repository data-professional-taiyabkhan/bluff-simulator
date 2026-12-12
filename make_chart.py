"""LinkedIn visual (1080 x 1350, 4:5 portrait) built from results/*.csv."""
import csv
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.transforms
import matplotlib.patches
from matplotlib import font_manager

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, 'results')

for name in ('Inter',):
    if any(name in f.name for f in font_manager.fontManager.ttflist):
        plt.rcParams['font.family'] = name

INK, INK2, GRID = '#191919', '#666666', '#e6e6e6'
ACCENT, MUTED, SURFACE = '#257de0', '#c4c9d1', '#ffffff'


def read(name):
    with open(os.path.join(RES, name)) as f:
        return list(csv.DictReader(f))


exp1 = {r['player']: float(r['win_rate']) for r in read('exp1_one_vs_three_random.csv')}
exp2 = {r['player']: r for r in read('exp2_mixed_table.csv')}
exp3 = {r['player']: float(r['win_rate']) for r in read('exp3_memory_ablation.csv')}

LABELS = [('Random', 'Coin-flipper'), ('Honest', 'Honest player'),
          ('Counter', 'Counts own cards'), ('Memory', 'Remembers the table')]

fig = plt.figure(figsize=(5.4, 6.75), dpi=200, facecolor=SURFACE)

fig.text(0.07, 0.945, 'Does memory win at Bluff?', fontsize=19, fontweight='bold', color=INK)
fig.text(0.07, 0.912, 'I built a Bluff card-game simulator and ran 280,000 games', fontsize=8.6, color=INK2)
fig.text(0.07, 0.893, 'with four kinds of player. Seats shuffled every game.', fontsize=8.6, color=INK2)


def panel(ax, values, title, subtitle, fair, notes=None):
    names = [lab for _, lab in LABELS]
    vals = [values[k] for k, _ in LABELS]
    y = list(range(len(names)))[::-1]
    colors = [ACCENT if k == 'Memory' else MUTED for k, _ in LABELS]
    ax.barh(y, vals, height=0.62, color=colors, edgecolor=SURFACE, linewidth=1.2, zorder=3)
    for yi, v, k in zip(y, vals, [k for k, _ in LABELS]):
        ax.text(v + 0.015, yi, f'{v:.0%}', va='center', ha='left', fontsize=10,
                fontweight='bold' if k == 'Memory' else 'normal', color=INK, zorder=4,
                bbox=dict(facecolor=SURFACE, edgecolor='none', pad=0.6))
    ax.axvline(fair, color=INK2, linestyle=(0, (2, 2)), linewidth=0.9, zorder=2)
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=9, color=INK)
    ax.set_xlim(0, 1.0)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(['0%', '25%\nfair share', '50%', '75%', '100%'], fontsize=7, color=INK2)
    ax.grid(axis='x', color=GRID, linewidth=0.6, zorder=0)
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_visible(False)
    ax.spines['bottom'].set_color(GRID)
    ax.tick_params(axis='y', length=0, pad=6)
    ax.tick_params(axis='x', length=0)
    edge = matplotlib.transforms.blended_transform_factory(fig.transFigure, ax.transAxes)
    ax.text(0.07, 1.17, title, transform=edge, fontsize=10.5, fontweight='bold', color=INK, va='bottom')
    ax.text(0.07, 1.06, subtitle, transform=edge, fontsize=7.6, color=INK2, va='bottom')


ax1 = fig.add_axes([0.33, 0.585, 0.6, 0.215])
panel(ax1, exp1, 'Each type alone vs three coin-flippers',
      'Win rate of that one player at a 4-player table', 0.25)

ax2 = fig.add_axes([0.33, 0.235, 0.6, 0.215])
m_acc = float(exp2['Memory']['check_accuracy']); r_acc = float(exp2['Random']['check_accuracy'])
panel(ax2, {k: float(exp2[k]['win_rate']) for k, _ in LABELS},
      'All four at the same table',
      f'Win rate. When memory calls bluff it is right {m_acc:.0%} of the time (coin-flipper: {r_acc:.0%})', 0.25)

# the twist
mem_vs_counters = exp3['Full memory']
fig.patches.append(matplotlib.patches.FancyBboxPatch(
    (0.07, 0.07), 0.86, 0.105, boxstyle='round,pad=0.0,rounding_size=0.012',
    transform=fig.transFigure, facecolor='#eef4fc', edgecolor='none', zorder=0))
fig.text(0.095, 0.148, 'The twist', fontsize=9.5, fontweight='bold', color=ACCENT)
fig.text(0.095, 0.122, f'Against players who also count their own cards, memory wins',
         fontsize=8.2, color=INK)
fig.text(0.095, 0.101, f'only {mem_vs_counters:.0%} of games, no better than a fair share. It pays off',
         fontsize=8.2, color=INK)
fig.text(0.095, 0.080, 'against careless liars, not careful ones.', fontsize=8.2, color=INK)

fig.text(0.07, 0.032, 'Taiyab Khan  ·  Bluff Simulator (Python)  ·  ±1% at 95% confidence',
         fontsize=6.8, color=INK2)

out = os.path.join(RES, 'bluff_linkedin.png')
fig.savefig(out, dpi=200, facecolor=SURFACE)
print(out)
