"""Video 2: which skills win at Bluff, and how three AIs did (1080x1350, 30 fps, about 55 s).

Inputs: results/exp6_toolkit.csv, results/exp7_llm.csv, results/llm_reference.csv, video/llm_moments.json
Usage:  python video/render_v2.py            full render to video/build/bluff_skills_ai.mp4
        python video/render_v2.py stills     test frames only
"""
import csv
import json
import math
import os
import sys

from draw import (W, H, FPS, BG, FELT, FELT_RIM, INK, INK2, PANEL, GRIDC, RED, GREEN, BLUE, AQUA, ORANGE, VIOLET,
                  YELLOW, GREY, frame, done, rrect, text, text_w, wrap, line, dot, ease, mix, card_back, card_face,
                  encode, concat)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, 'results')
OUT = os.path.join(HERE, 'build')
os.makedirs(OUT, exist_ok=True)


def read(name):
    p = os.path.join(RES, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


KITS = {}
for r in read('exp6_toolkit.csv'):
    KITS.setdefault(r['player'], {})[r['field']] = float(r['win_rate'])
GAMES_BOTS = sum(int(r['games']) for r in read('exp6_toolkit.csv'))
LLM = sorted(read('exp7_llm.csv'), key=lambda r: -float(r['win_rate']))
REF = {r['seat']: float(r['win_rate']) for r in read('llm_reference.csv')}
GAMES_AI = sum(int(r['games']) for r in LLM)


def header(d, title, sub, t=1.0):
    text(d, (60, 70), title, 40, 'ExtraBold', fill=mix(BG, INK, ease(t / 0.4)))
    if sub:
        text(d, (60, 128), sub, 20, fill=mix(BG, INK2, ease((t - 0.2) / 0.4)))


def caption(d, l1, l2='', col2=INK2, t=1.0, y=1110):
    a = ease(t / 0.35)
    if a <= 0:
        return
    top = wrap(l1, 28, 'Bold', W - 150)[:2]
    bottom = wrap(l2, 21, 'Regular', W - 150)[:2] if l2 else []
    height = max(176, 30 + 40 * len(top) + (6 + 30 * len(bottom) if bottom else 0) + 28)
    rrect(d, (40, y, W - 40, y + height), 18, fill=mix(BG, PANEL, a))
    yy = y + 30
    for ln in top:
        text(d, (72, yy), ln, 28, 'Bold', fill=mix(PANEL, INK, a))
        yy += 40
    for ln in bottom:
        text(d, (72, yy + 6), ln, 21, fill=mix(PANEL, col2, a))
        yy += 30


# ------------------------------------------------------------------ 1. hook
def s_hook(t):
    img, d = frame()
    # the first line is on screen from frame 0, so the video never opens on an empty frame
    text(d, (60, 380), 'I built a Bluff simulator.', 58, 'ExtraBold', fill=INK)
    text(d, (60, 470), 'Then I let three AIs', 58, 'ExtraBold', fill=mix(BG, INK, ease((t - 0.7) / 0.5)))
    text(d, (60, 545), 'sit at the table.', 58, 'ExtraBold', fill=mix(BG, INK, ease((t - 0.9) / 0.5)))
    a = ease((t - 2.2) / 0.5)
    text(d, (60, 660), f'{GAMES_BOTS:,} bot games  ·  {GAMES_AI} games played by AI  ·  seats shuffled',
         22, fill=mix(BG, INK2, a))
    # a fan of cards drifting in
    for k in range(5):
        f = ease((t - 0.3 - k * 0.12) / 0.6)
        x = 640 + k * 70 + (1 - f) * 120
        card_back(d, x, 900 - abs(k - 2) * 14, w=110, h=154, alpha=f)
    return done(img)


# ------------------------------------------------------------------ 2. the four skills
SKILLS = [('Honesty', 'Never lies. Plays real cards or skips.', BLUE, 'H'),
          ('Counting', 'Calls claims its own cards prove impossible.', YELLOW, 'C'),
          ('Memory', 'Remembers who skipped, what was revealed, who lies.', VIOLET, 'M'),
          ('The trick', 'Holds three 7s, claims three 7s with other cards, plays the real ones later.', ORANGE, 'T')]


def s_skills(t):
    img, d = frame()
    header(d, 'Four skills a player can have', 'Give one player any mix of them and see who wins', t)
    for k, (name, desc, col, letter) in enumerate(SKILLS):
        f = ease((t - 0.5 - k * 0.35) / 0.45)
        y = 240 + k * 190
        x = 60 + (1 - f) * 50
        rrect(d, (x, y, x + 960, y + 160), 20, fill=mix(BG, PANEL, f))
        dot(d, x + 80, y + 80, 44, mix(BG, col, f))
        text(d, (x + 80, y + 82), letter, 40, 'ExtraBold', fill=mix(BG, (255, 255, 255), f), anchor='mm')
        text(d, (x + 160, y + 38), name, 32, 'Bold', fill=mix(BG, INK, f))
        for j, ln in enumerate(wrap(desc, 22, 'Regular', 760)[:2]):
            text(d, (x + 160, y + 88 + j * 30), ln, 22, fill=mix(BG, INK2, f))
    a = ease((t - 2.4) / 0.5)
    text(d, (60, 1080), '16 possible mixes. 3 kinds of table.', 34, 'Bold', fill=mix(BG, INK, a))
    text(d, (60, 1130), 'Casual players  ·  careful players who count  ·  players who count and remember',
         21, fill=mix(BG, INK2, a))
    return done(img)


# ------------------------------------------------------------------ 3. every mix on two tables
PX0, PX1, PY0, PY1 = 150, 1010, 250, 900
XR, YR = (11, 33), (28, 96)


def px(x):
    return PX0 + (x - XR[0]) / (XR[1] - XR[0]) * (PX1 - PX0)


def py(y):
    return PY1 - (y - YR[0]) / (YR[1] - YR[0]) * (PY1 - PY0)


LABEL_SPOT = {'Honest + Count + Memory': 'above', 'Count + Memory + Trick': 'below', 'Count + Trick': 'left'}

FOCUS = [  # (kit, colour, start, caption 1, caption 2)
    ('Honest + Count + Memory', BLUE, 2.4, 'Honest + count + memory: {c:.0f}% against casual players.',
     'My guess for the perfect player. Near unbeatable at a casual table.'),
    ('Honest + Count + Memory', BLUE, 4.9, 'Against careful players? {k:.0f}%.',
     'Below the 25% fair share. Never lying is too slow when people rarely check.'),
    ('Count + Trick', ORANGE, 7.2, 'Count + trick wins {k:.0f}% against careful players.',
     'The best mix there. Counting can never prove the trick is a lie.'),
    ('Count + Memory + Trick', AQUA, 9.4, 'Count + memory + trick: strong at every table.',
     '{c:.0f}% vs casual, {k:.0f}% vs careful. I call this bot the Shark.'),
]


def s_scatter(t):
    img, d = frame()
    header(d, 'Which mix of skills wins?', f'One player vs three opponents  ·  {GAMES_BOTS:,} simulated games', t)
    a = ease((t - 0.2) / 0.6)
    for gx in (15, 20, 25, 30):
        line(d, (px(gx), PY0), (px(gx), PY1), mix(BG, GRIDC, a), 1)
        text(d, (px(gx), PY1 + 26), f'{gx}%', 18, fill=mix(BG, INK2, a), anchor='mm')
    for gy in (40, 60, 80):
        line(d, (PX0, py(gy)), (PX1, py(gy)), mix(BG, GRIDC, a), 1)
        text(d, (PX0 - 14, py(gy)), f'{gy}%', 18, fill=mix(BG, INK2, a), anchor='rm')
    for yy in range(int(PY0), int(PY1), 18):
        line(d, (px(25), yy), (px(25), yy + 9), mix(BG, INK2, a * 0.8), 1.5)
    text(d, (px(25) + 10, PY1 - 14), 'fair share', 16, fill=mix(BG, INK2, a), anchor='ls')
    text(d, (PX0, PY0 - 58), 'Win rate against casual players', 18, 'SemiBold', fill=mix(BG, INK2, a))
    text(d, (PX1, PY1 + 62), 'Win rate against careful players (they count their own cards)', 18, 'SemiBold',
         fill=mix(BG, INK2, a), anchor='ra')
    active = [f for f in FOCUS if t >= f[2]]
    cur = active[-1] if active else None
    highlighted = {f[0]: f[1] for f in FOCUS if t >= f[2]}
    for i, (name, v) in enumerate(sorted(KITS.items())):
        f = ease((t - 0.9 - i * 0.07) / 0.35)
        if f <= 0:
            continue
        x, y = px(v['typical'] * 100), py(v['casual'] * 100)
        if name in highlighted:
            col = highlighted[name]
            dot(d, x, y, 13 * f, col, ring=BG)
        else:
            dot(d, x, y, 8 * f, mix(BG, (110, 126, 120), f if not cur else 0.7))
    # label the highlighted kits: fixed spots so labels never collide, on a dark backing
    for name, col in highlighted.items():
        v = KITS[name]
        x, y = px(v['typical'] * 100), py(v['casual'] * 100)
        lab = name.replace('Count', 'count').replace('Memory', 'memory').replace('Trick', 'trick')
        lab = lab[0].upper() + lab[1:]
        sub = f"{v['casual'] * 100:.0f}% casual · {v['typical'] * 100:.0f}% careful"
        where = LABEL_SPOT.get(name, 'left')
        w = max(text_w(lab, 21, 'Bold'), text_w(sub, 17)) + 20
        if where == 'above':
            bx, by, anchor = x - w / 2, y - 76, 'center'
        elif where == 'below':
            bx, by, anchor = x - w / 2, y + 22, 'center'
        else:
            bx, by, anchor = x - 22 - w, y - 27, 'left'
        rrect(d, (bx, by, bx + w, by + 56), 8, fill=BG)
        text(d, (bx + 10, by + 22), lab, 21, 'Bold', fill=INK, anchor='ls')
        text(d, (bx + 10, by + 46), sub, 17, fill=INK2, anchor='ls')
    if cur:
        v = KITS[cur[0]]
        if cur[3].startswith('Against careful'):
            k = ease((t - cur[2]) / 0.6)
            x, y = px(v['typical'] * 100), py(v['casual'] * 100)
            line(d, (x, y + 16), (x, y + 16 + (PY1 - y - 16) * k), cur[1], 3)
        c1 = cur[3].format(c=v['casual'] * 100, k=v['typical'] * 100)
        c2 = cur[4].format(c=v['casual'] * 100, k=v['typical'] * 100)
        caption(d, c1, c2, INK2, t - cur[2], y=1040)
    return done(img)


# ------------------------------------------------------------------ 4. a real AI game (moments)
MOMENTS = json.load(open(os.path.join(HERE, 'llm_moments.json'))) if os.path.exists(os.path.join(HERE, 'llm_moments.json')) else None
CX, CY, RX, RY = 540, 600, 360, 270
SEAT_COL = {'Shark': AQUA, 'Counter': YELLOW, 'Coin-flipper': GREY}


def seat_xy(i, n=4):
    a = math.radians(-90 + i * 360 / n)
    return CX + RX * math.cos(a), CY + RY * math.sin(a)


def draw_table(d, m, highlight=None, counts=None):
    d.ellipse([(CX - RX - 26) * 2, (CY - RY - 26) * 2, (CX + RX + 26) * 2, (CY + RY + 26) * 2], fill=FELT_RIM)
    d.ellipse([(CX - RX + 4) * 2, (CY - RY + 4) * 2, (CX + RX - 4) * 2, (CY + RY - 4) * 2], fill=FELT)
    for i, name in enumerate(m['seats']):
        x, y = seat_xy(i)
        col = SEAT_COL.get(name, VIOLET)
        w, h = 250, 98
        box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        if highlight == i:
            rrect(d, (box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6), 18, outline=col, width=4)
        rrect(d, box, 14, fill=PANEL)
        rrect(d, (box[0], box[1], box[0] + 8, box[3]), 4, fill=col)
        size = 21
        while size > 14 and text_w(name, size, 'Bold') > w - 92:
            size -= 1
        text(d, (box[0] + 22, box[1] + 18 + (21 - size) * 0.6), name, size, 'Bold')
        n = (counts or m['counts'])[i]
        text(d, (box[2] - 18, box[1] + 14), str(n), 30, 'ExtraBold', anchor='ra')
        text(d, (box[0] + 22, box[1] + 62), f"P{i}  ·  {'cards in hand' if n != 1 else 'card in hand'}", 14, fill=INK2)


def s_moment(t, m, k):
    img, d = frame()
    header(d, m.get('title', f"{m['model_label']} plays"),
           'A real game from the AI run. Quotes are the model\'s own reasons.', t if k == 0 else 1.0)
    # optional story lines above the table (what happened earlier in the round)
    for j, (ln, at) in enumerate(m.get('story', [])):
        f = ease((t - at) / 0.4)
        if f > 0:
            text(d, (60, 196 + j * 36), ln, 22, 'SemiBold', fill=mix(BG, INK, f))
    draw_table(d, m, highlight=m['actor'])
    if m['pile']:
        for j in range(min(m['pile'], 10)):
            card_back(d, CX - 18 + (j % 4) * 6, CY + 10 - j * 1.6, bg=FELT)
        text(d, (CX, CY - 86), f"pile: {m['pile']} cards", 16, 'SemiBold', fill=INK2, anchor='mm')
    if m.get('claim'):
        text(d, (CX, CY - 118), m['claim'], 22, 'Bold', anchor='mm')
    r0 = m.get('reveal_at', 1.4)
    # the revealed cards for a check
    if m.get('revealed') and t > r0:
        f = ease((t - r0) / 0.4)
        n = len(m['revealed'])
        x0 = CX - 100 * (n - 1) / 2
        for j, r in enumerate(m['revealed']):
            card_face(d, x0 + j * 100, CY - 4 + (1 - f) * 30, r, highlight=None if r == m['rank'] else RED)
        if t > r0 + 0.5:
            word = 'TRUE' if m['truthful'] else 'LIE'
            col = GREEN if m['truthful'] else RED
            tw = text_w(word, 28, 'ExtraBold')
            rrect(d, (CX - tw / 2 - 24, CY + 76, CX + tw / 2 + 24, CY + 128), 26, fill=col)
            text(d, (CX, CY + 102), word, 28, 'ExtraBold', fill=(255, 255, 255), anchor='mm')
    # the model's own words
    q = ease((t - m.get('quote_at', 0.25)) / 0.4)
    if q > 0:
        rrect(d, (40, 1000, W - 40, 1300), 18, fill=mix(BG, PANEL, q))
        text(d, (72, 1036), m['headline'], 27, 'Bold', fill=mix(PANEL, INK, q))
        yy = 1086
        for ln in wrap('"' + m['why'] + '"', 23, 'Regular', W - 150)[:3]:
            text(d, (72, yy), ln, 23, fill=mix(PANEL, VIOLET, q))
            yy += 33
        if m.get('outcome') and t > r0 + 0.5:
            for ln in wrap(m['outcome'], 21, 'SemiBold', W - 150)[:2]:
                text(d, (72, yy + 10), ln, 21, 'SemiBold', fill=GREEN if m.get('good') else RED)
                yy += 30
    return done(img)


# ------------------------------------------------------------------ 5. the AI ladder
def s_ladder(t):
    img, d = frame()
    header(d, 'How did the AIs do?', 'Same seat at the same table: the Shark, a Counter and a coin-flipper', t)
    rows = [('Coin-flipper bot', REF.get('coin-flipper', 0), None, GREY),
            ('Counter bot', REF.get('Counter', 0), None, YELLOW),
            ('Shark bot', REF.get('Shark', 0), None, AQUA)]
    rows += [(r['player'], float(r['win_rate']), (float(r['ci_low']), float(r['ci_high'])), VIOLET) for r in LLM]
    rows.sort(key=lambda r: -r[1])
    x0, x1 = 360, 980
    scale = (x1 - x0) / 0.6
    for gx in (0.0, 0.25, 0.5):
        line(d, (x0 + gx * scale, 230), (x0 + gx * scale, 230 + len(rows) * 110), GRIDC, 1)
        text(d, (x0 + gx * scale, 245 + len(rows) * 110), f'{gx:.0%}', 18, fill=INK2, anchor='mm')
    fx = x0 + 0.25 * scale
    for yy in range(230, 230 + len(rows) * 110, 18):
        line(d, (fx, yy), (fx, yy + 9), INK2, 1.5)
    text(d, (fx + 8, 222), 'fair share', 16, fill=INK2, anchor='ls')
    for k, (lab, v, ci, col) in enumerate(rows):
        y = 250 + k * 110
        g = ease((t - 0.4 - k * 0.15) / 0.7)
        text(d, (x0 - 20, y + 30), lab, 24 if len(lab) < 18 else 21, 'Bold', anchor='rm')
        rrect(d, (x0, y + 6, x0 + max(8, v * scale * g), y + 54), 6, fill=col)
        if ci and g >= 1:
            line(d, (x0 + ci[0] * scale, y + 30), (x0 + ci[1] * scale, y + 30), INK, 2)
        if g > 0.1:
            vx = x0 + (max(v, ci[1]) if ci and g >= 1 else v) * scale * (1 if g >= 1 else g) + 14
            text(d, (vx, y + 30), f'{v * g:.0%}', 26, 'ExtraBold', anchor='lm')
    note = 'Bots: 20,000 games each. AIs: {} games each, lines show the 95% range.'.format(
        min((int(r['games']) for r in LLM), default=0))
    text(d, (60, 250 + len(rows) * 110 + 40), note, 18, fill=INK2)
    if LLM and t > 2.4:
        best = LLM[0]
        caption(d, AI_CAPTION[0], AI_CAPTION[1], INK2, t - 2.4, y=1080)
    return done(img)


AI_CAPTION = ('', '')

# ------------------------------------------------------------------ 6. close
TAKEAWAYS = ['Honest + count + memory: {c:.0f}% at a casual table.',
             '{k:.0f}% at a careful one. Below a fair share.',
             'The best player counts, remembers, and lies at the right moment.']


def s_close(t):
    img, d = frame()
    v = KITS.get('Honest + Count + Memory', {'casual': 0, 'typical': 0})
    yy = 300
    for k, ln in enumerate(TAKEAWAYS):
        f = ease((t - 0.2 - k * 0.6) / 0.5)
        for part in wrap(ln.format(c=v['casual'] * 100, k=v['typical'] * 100), 46, 'ExtraBold', 960):
            text(d, (60, yy), part, 46, 'ExtraBold', fill=mix(BG, AQUA if k == 2 else INK, f))
            yy += 58
        yy += 40
    f = ease((t - 2.4) / 0.6)
    for j, part in enumerate(wrap(AI_LINE, 32, 'Bold', 960)):
        text(d, (60, yy + 30 + j * 44), part, 32, 'Bold', fill=mix(BG, VIOLET, f))
    f = ease((t - 3.4) / 0.6)
    text(d, (60, 1150), 'Taiyab Khan  ·  Bluff Simulator, built in Python', 24, fill=mix(BG, INK2, f))
    text(d, (60, 1190), 'github.com/data-professional-taiyabkhan/bluff-simulator', 21, fill=mix(BG, INK2, f))
    return done(img)


AI_LINE = ''


# ------------------------------------------------------------------ assemble
def scene(fn, seconds, *args):
    for i in range(int(seconds * FPS)):
        yield fn(i / FPS, *args)


def moments_frames():
    for k, m in enumerate(MOMENTS['moments']):
        for i in range(int(m['seconds'] * FPS)):
            yield s_moment(i / FPS, m, k)


if __name__ == '__main__':
    if MOMENTS:
        AI_CAPTION = tuple(MOMENTS.get('ladder_caption', ('', '')))
        AI_LINE = MOMENTS.get('close_line', '')
    if len(sys.argv) > 1 and sys.argv[1] == 'stills':
        s_hook(3.5).save(os.path.join(OUT, 'v2_hook.png'))
        s_skills(4.0).save(os.path.join(OUT, 'v2_skills.png'))
        s_scatter(6.0).save(os.path.join(OUT, 'v2_scatter_a.png'))
        s_scatter(10.5).save(os.path.join(OUT, 'v2_scatter_b.png'))
        s_ladder(4.0).save(os.path.join(OUT, 'v2_ladder.png'))
        s_close(5.0).save(os.path.join(OUT, 'v2_close.png'))
        if MOMENTS:
            for k, m in enumerate(MOMENTS['moments']):
                s_moment(m['seconds'] - 0.2, m, k).save(os.path.join(OUT, f'v2_moment{k}.png'))
        print('stills written')
    else:
        parts = [encode(scene(s_hook, 4.0), os.path.join(OUT, 'p1_hook.mp4')),
                 encode(scene(s_skills, 5.5), os.path.join(OUT, 'p2_skills.mp4')),
                 encode(scene(s_scatter, 12.0), os.path.join(OUT, 'p3_scatter.mp4'))]
        if MOMENTS:
            parts.append(encode(moments_frames(), os.path.join(OUT, 'p4_moments.mp4')))
        parts += [encode(scene(s_ladder, 8.0), os.path.join(OUT, 'p5_ladder.mp4')),
                  encode(scene(s_close, 6.5), os.path.join(OUT, 'p6_close.mp4'))]
        print(concat(parts, os.path.join(OUT, 'bluff_skills_ai.mp4')))
