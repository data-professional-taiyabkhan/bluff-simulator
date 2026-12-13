"""Render the Bluff video (1080x1350, 30 fps) from replay.json and results/exp2_mixed_table.csv.

Usage: python render.py [stills]     'stills' writes a few test frames instead of the video.
"""
import csv
import json
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, 'build')
os.makedirs(OUTDIR, exist_ok=True)

W, H, S, FPS = 1080, 1350, 2, 30
FONT = '/usr/share/fonts/opentype/inter/'


def font(size, weight='Regular'):
    return ImageFont.truetype(FONT + f'Inter-{weight}.otf', int(size * S))


BG = (14, 24, 21)
FELT = (22, 86, 63)
FELT_RIM = (13, 58, 42)
INK = (245, 245, 240)
INK2 = (169, 186, 178)
PANEL = (24, 37, 33)
RED = (235, 98, 99)
GREEN = (52, 199, 89)
CARD_BACK = (43, 47, 107)
COL = {'Memory': (51, 140, 237), 'Trickster': (231, 102, 36), 'Counter': (0, 168, 136),
       'Honest': (210, 142, 5), 'Random': (226, 77, 139)}
BRAIN = {'Memory': 'remembers the table', 'Trickster': 'fake four of a kind',
         'Counter': 'counts its own cards', 'Honest': 'never lies',
         'Random': 'flips a coin'}
RANK_WORD = {'A': 'Aces', 'K': 'Kings', 'Q': 'Queens', 'J': 'Jacks'}
RANK_ONE = {'A': 'Ace', 'K': 'King', 'Q': 'Queen', 'J': 'Jack'}


def word(rank, n=2):
    return (RANK_ONE.get(rank, rank) if n == 1 else RANK_WORD.get(rank, rank + 's'))


data = json.load(open(os.path.join(HERE, 'replay.json')))
NAMES = data['players']
N = len(NAMES)
CX, CY, RX, RY = 540, 640, 390, 305


def seat_xy(i):
    a = math.radians(-90 + i * 360 / N)
    return CX + RX * math.cos(a), CY + RY * math.sin(a)


# ------------------------------------------------------------------ drawing helpers (in 1x units)
def sc(v):
    return v * S


def rrect(d, box, r, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([sc(x0), sc(y0), sc(x1), sc(y1)], radius=sc(r), fill=fill, outline=outline,
                        width=int(width * S))


def text(d, xy, s, size, weight='Regular', fill=INK, anchor='la'):
    d.text((sc(xy[0]), sc(xy[1])), s, font=font(size, weight), fill=fill, anchor=anchor)


def text_w(s, size, weight='Regular'):
    return font(size, weight).getlength(s) / S


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def card_back(d, x, y, w=46, h=64, alpha=1.0):
    rrect(d, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), 6, fill=mix(BG, CARD_BACK, alpha),
          outline=mix(BG, (120, 128, 200), alpha), width=1.5)
    rrect(d, (x - w / 2 + 6, y - h / 2 + 6, x + w / 2 - 6, y + h / 2 - 6), 3, outline=mix(BG, (86, 94, 170), alpha), width=1)


def card_face(d, x, y, rank, w=96, h=134, highlight=None):
    rrect(d, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), 10, fill=(250, 250, 247),
          outline=highlight or (200, 200, 195), width=3 if highlight else 1.5)
    text(d, (x - w / 2 + 10, y - h / 2 + 8), rank, 20, 'Bold', fill=(30, 30, 30))
    text(d, (x, y + 4), rank, 46, 'ExtraBold', fill=(30, 30, 30), anchor='mm')


def base_frame():
    img = Image.new('RGB', (W * S, H * S), BG)
    d = ImageDraw.Draw(img)
    return img, d


def table(d):
    d.ellipse([sc(CX - RX - 26), sc(CY - RY - 26), sc(CX + RX + 26), sc(CY + RY + 26)], fill=FELT_RIM)
    d.ellipse([sc(CX - RX + 4), sc(CY - RY + 4), sc(CX + RX - 4), sc(CY + RY - 4)], fill=FELT)


def seat(d, i, count, active=False, glow=0.0, winner=False):
    x, y = seat_xy(i)
    name = NAMES[i]
    c = COL[name]
    w, h = 236, 112
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    if active or winner:
        rrect(d, (box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6), 18, outline=c, width=4)
    rrect(d, box, 14, fill=PANEL)
    rrect(d, (box[0], box[1], box[0] + 8, box[3]), 4, fill=c)
    text(d, (box[0] + 22, box[1] + 16), name, 24, 'Bold', fill=INK)
    text(d, (box[0] + 22, box[1] + 50), BRAIN[name], 15, fill=INK2)
    text(d, (box[2] - 18, box[1] + 14), f'{count}', 30, 'ExtraBold', fill=INK, anchor='ra')
    text(d, (box[0] + 22, box[1] + 80), 'cards in hand' if count != 1 else 'card in hand', 13, fill=INK2)
    if winner:
        text(d, (x, box[3] + 30), 'WINNER', 22, 'ExtraBold', fill=c, anchor='mm')


def bubble(d, i, s, color, t=1.0, reach=0.45):
    if t <= 0:
        return
    x, y = seat_xy(i)
    if reach is None:                 # sit just above the seat card
        bx, by = x, y - 92
    else:
        bx, by = x + (CX - x) * reach, y + (CY - y) * reach
    size = 26
    tw = text_w(s, size, 'Bold')
    pad = 16
    k = ease(t)
    box = (bx - tw / 2 - pad, by - 26, bx + tw / 2 + pad, by + 26)
    rrect(d, box, 26, fill=mix(FELT, color, k))
    text(d, (bx, by), s, size, 'Bold', fill=mix(FELT, (255, 255, 255), k), anchor='mm')


def pile(d, n, claim=None):
    if n > 0:
        shown = min(n, 12)
        for k in range(shown):
            ang = (k * 37) % 21 - 10
            card_back(d, CX - 20 + (k % 4) * 6 + ang * 0.6, CY + 18 - k * 1.6)
        text(d, (CX, CY + 78), f'pile: {n} card{"s" if n != 1 else ""}', 16, 'SemiBold', fill=INK2, anchor='mm')
    if claim:
        text(d, (CX, CY - 64), claim, 22, 'Bold', fill=INK, anchor='mm')


def header(d, sub):
    text(d, (60, 52), 'Bluff, played by five bots', 38, 'ExtraBold')
    text(d, (60, 104), sub, 18, fill=INK2)


def caption(d, line1, line2='', color2=INK2):
    rrect(d, (40, 1106, W - 40, 1290), 18, fill=PANEL)
    text(d, (72, 1146), line1, 27, 'Bold')
    if line2:
        text(d, (72, 1198), line2, 21, fill=color2)


# ------------------------------------------------------------------ build beats from the recorded game
steps = data['steps']
start_counts = {i: 0 for i in range(N)}
for k in range(52):
    start_counts[k % N] += 1

beats = []
trick = None   # rank of a fake four-of-a-kind the Trickster is sitting on
i = 0
counts = dict(start_counts)
pile_n = 0
rank = None
while i < len(steps):
    s = steps[i]
    k = s['kind']
    if k in ('open', 'continue') and i + 1 < len(steps) and steps[i + 1]['kind'] == 'play':
        p = steps[i + 1]
        beats.append({'type': 'play', 'mode': k, **p, 'before': dict(counts), 'pile_before': pile_n})
        if k == 'open':
            trick = p['rank'] if (NAMES[p['player']] == 'Trickster' and not p['honest'] and p['count'] == 4) else None
        counts = {int(a): b for a, b in p['counts'].items()}
        pile_n = p['pile_after']
        rank = p['rank']
        i += 2
        continue
    if k == 'play':
        beats.append({'type': 'play', 'mode': 'play', **s, 'before': dict(counts), 'pile_before': pile_n})
    elif k == 'skip':
        beats.append({'type': 'skip', **s, 'before': dict(counts), 'pile_before': pile_n})
    elif k == 'check':
        sprung = bool(trick) and NAMES[s['target']] == 'Trickster' and s['truthful']
        beats.append({'type': 'check', **s, 'before': dict(counts), 'pile_before': pile_n, 'sprung': sprung})
        trick = None
    elif k == 'discard':
        beats.append({'type': 'discard', **s, 'before': dict(counts), 'pile_before': pile_n})
        trick = None
    counts = {int(a): b for a, b in s['counts'].items()}
    pile_n = s['pile_after']
    i += 1
beats.append({'type': 'win', 'player': data['winner'], 'before': dict(counts), 'pile_before': 0})

DUR = {'play': 1.05, 'skip': 0.6, 'check': 2.7, 'discard': 1.3, 'win': 2.6}
rank_now = {'v': None}


def draw_play(b, t, d):
    p = b['player']
    c = b['count']
    r = b['rank']
    moved = ease(t / 0.35)
    counts = dict(b['before'])
    pile_now = b['pile_before']
    if t >= 0.35:
        counts = {int(a): v for a, v in b['counts'].items()}
        pile_now = b['pile_after']
    for j in range(N):
        seat(d, j, counts[j], active=(j == p))
    pile(d, pile_now, f'claim: {word(r)}')
    if t < 0.35:
        sx, sy = seat_xy(p)
        for k in range(c):
            x = sx + (CX - sx) * moved + k * 8
            y = sy + (CY - sy) * moved
            card_back(d, x, y)
    bubble(d, p, f'{c} {word(r, c)}', COL[NAMES[p]], t / 0.2)
    name = NAMES[p]
    if b['mode'] == 'open':
        l1 = f'{name} starts a round: "{c} {word(r, c)}"'
    elif b['mode'] == 'continue':
        l1 = f'Back to {name}, nobody checked. It keeps going: "{c} more {word(r, c)}"'
    else:
        l1 = f'{name}: "{c} {word(r, c)}"'
    real = ', '.join(b['real'])
    if b['honest']:
        l2, col2 = f'Really: {real}. The truth.', GREEN
    else:
        trick = name == 'Trickster' and b['mode'] == 'open' and c == 4
        l2 = f'Really: {real}. ' + ('The trick: real Kings held back.' if trick else 'A bluff.')
        col2 = RED
    caption(d, l1, 'Only you can see: ' + l2, col2)


def draw_skip(b, t, d):
    p = b['player']
    for j in range(N):
        seat(d, j, b['before'][j], active=(j == p))
    pile(d, b['pile_before'], f"claim: {word(b['rank'])}")
    bubble(d, p, 'skip', (90, 100, 96), t / 0.2)
    caption(d, f"{NAMES[p]} skips", 'A skip leaves the last play open to be checked')


def draw_discard(b, t, d):
    p = b['player']
    for j in range(N):
        seat(d, j, b['before'][j], active=(j == p))
    fade = 1 - ease(t / 0.6)
    if fade > 0:
        for k in range(min(b['pile_before'], 12)):
            card_back(d, CX - 20 + (k % 4) * 6, CY + 18 - k * 1.6, alpha=fade)
    caption(d, f"Back to {NAMES[p]} with no check", f"{b['pile']} cards discarded. Fresh round.")


def draw_check(b, t, d):
    checker, target, loser = b['player'], b['target'], b['loser']
    truthful = b['truthful']
    after = {int(a): v for a, v in b['counts'].items()}
    fly = ease((t - 1.7) / 0.5)
    counts = after if t >= 2.2 else b['before']
    for j in range(N):
        seat(d, j, counts[j], active=(j == checker))
    bubble(d, checker, 'Check!', COL[NAMES[checker]], t / 0.2, reach=None)
    # reveal the last play
    cards = b['revealed']
    reveal = ease((t - 0.45) / 0.5)
    if t < 1.7:
        if reveal <= 0:
            pile(d, b['pile_before'])
        else:
            n = len(cards)
            text(d, (CX, CY - 128), f"claimed {n} {word(b['rank'], n)}", 22, 'Bold', anchor='mm')
            n = len(cards)
            gap = 108
            x0 = CX - gap * (n - 1) / 2
            for k, rk in enumerate(cards):
                yy = CY - 40 + (1 - reveal) * 40
                card_face(d, x0 + k * gap, yy, rk,
                          highlight=None if rk == b['rank'] else RED)
    stamp = ease((t - 1.0) / 0.25)
    if 1.0 <= t < 1.7:
        s = 'TRUE' if truthful else 'LIE'
        col = GREEN if truthful else RED
        tw = text_w(s, 30, 'ExtraBold')
        rrect(d, (CX - tw / 2 - 26, CY + 64, CX + tw / 2 + 26, CY + 120), 28, fill=mix(FELT, col, stamp))
        text(d, (CX, CY + 92), s, 30, 'ExtraBold', fill=mix(FELT, (255, 255, 255), stamp), anchor='mm')
    if 1.7 <= t < 2.2:
        lx, ly = seat_xy(loser)
        for k in range(min(b['pile_before'], 8)):
            card_back(d, CX + (lx - CX) * fly + k * 5, CY + (ly - CY) * fly - k * 2)
    cn, tn, ln = NAMES[checker], NAMES[target], NAMES[loser]
    if t < 1.0:
        caption(d, f'{cn} checks {tn}', f"Why: {b['why']}" if b['why'] else '')
    else:
        verdict = 'It was true.' if truthful else 'It was a lie.'
        line2 = f"Why {cn} checked: {b['why']}" if b['why'] else ''
        if b.get('sprung'):
            line2 = f"The trap worked: those {b['pile']} include the 4 fake {word(b['rank'])} from earlier"
        caption(d, f'{verdict} {ln} picks up {b["pile"]} card{"s" if b["pile"] != 1 else ""}',
                line2, GREEN if truthful else RED)


def draw_win(b, t, d):
    w = b['player']
    for j in range(N):
        seat(d, j, b['before'][j], winner=(j == w))
    caption(d, f'{NAMES[w]} wins', 'Its last card survived the check')


DRAW = {'play': draw_play, 'skip': draw_skip, 'check': draw_check, 'discard': draw_discard, 'win': draw_win}


def replay_frame(b, t, move_no):
    img, d = base_frame()
    header(d, 'A real game from the simulator  ·  ' +
           ('game over' if b['type'] == 'win' else f'move {move_no} of {len(beats) - 1}'))
    table(d)
    DRAW[b['type']](b, t, d)
    return img.resize((W, H), Image.LANCZOS)


# ------------------------------------------------------------------ intro and outro
def intro_frame(t):
    img, d = base_frame()
    a = ease(t / 0.5)
    text(d, (60, 210), 'Five brains.', 76, 'ExtraBold', fill=mix(BG, INK, a))
    text(d, (60, 300), 'One deck.', 76, 'ExtraBold', fill=mix(BG, INK, ease((t - 0.3) / 0.5)))
    text(d, (60, 400), 'Who wins at Bluff?', 34, 'SemiBold', fill=mix(BG, INK2, ease((t - 0.6) / 0.5)))
    order = ['Random', 'Honest', 'Counter', 'Trickster', 'Memory']
    for k, name in enumerate(order):
        f = ease((t - 1.0 - k * 0.25) / 0.4)
        y = 540 + k * 112
        x = 60 + (1 - f) * 40
        rrect(d, (x, y, x + 960, y + 92), 16, fill=mix(BG, PANEL, f))
        rrect(d, (x, y, x + 10, y + 92), 4, fill=mix(BG, COL[name], f))
        text(d, (x + 34, y + 46), name, 30, 'Bold', fill=mix(BG, INK, f), anchor='lm')
        text(d, (x + 300, y + 46), BRAIN[name].capitalize(), 24, fill=mix(BG, INK2, f), anchor='lm')
    text(d, (60, 1150), 'Nobody can see anyone else\'s cards.', 24, fill=mix(BG, INK2, ease((t - 2.6) / 0.5)))
    text(d, (60, 1190), 'Only the next player can call "check".', 24, fill=mix(BG, INK2, ease((t - 2.8) / 0.5)))
    return img.resize((W, H), Image.LANCZOS)


exp2 = {}
with open(os.path.join(os.path.dirname(HERE), 'results', 'exp2_mixed_table.csv')) as f:
    for r in csv.DictReader(f):
        exp2[r['player']] = float(r['win_rate'])
games2 = 40000


def outro_frame(t):
    img, d = base_frame()
    text(d, (60, 120), f'After {games2:,} games', 52, 'ExtraBold')
    text(d, (60, 190), 'at this same table', 52, 'ExtraBold')
    text(d, (60, 262), 'Win rate. A fair share is 20%.', 22, fill=INK2)
    order = ['Memory', 'Counter', 'Trickster', 'Honest', 'Random']
    x0, x1 = 300, 960
    fair_x = x0 + (x1 - x0) * 0.2 / 0.4
    d.line([sc(fair_x), sc(332), sc(fair_x), sc(860)], fill=(70, 84, 78), width=int(2 * S))
    for k, name in enumerate(order):
        y = 340 + k * 104
        grow = ease((t - 0.3 - k * 0.12) / 0.8)
        v = exp2[name]
        wbar = (x1 - x0) * (v / 0.4) * grow
        text(d, (x0 - 24, y + 34), name, 28, 'Bold', anchor='rm')
        rrect(d, (x0, y + 8, x0 + max(wbar, 8), y + 60), 6, fill=COL[name])
        if grow > 0.05:
            text(d, (x0 + wbar + 16, y + 34), f'{v * grow:.0%}', 28, 'ExtraBold', anchor='lm')
    text(d, (fair_x, 880), 'fair share', 18, fill=INK2, anchor='mm')
    f = ease((t - 2.4) / 0.6)
    text(d, (60, 960), 'Memory beats careless liars.', 38, 'Bold', fill=mix(BG, INK, f))
    f2 = ease((t - 3.2) / 0.6)
    text(d, (60, 1016), 'Tricks beat players who don\'t keep score.', 38, 'Bold', fill=mix(BG, INK, f2))
    f3 = ease((t - 4.4) / 0.6)
    text(d, (60, 1200), 'Taiyab Khan  ·  Bluff Simulator, built in Python', 24, fill=mix(BG, INK2, f3))
    text(d, (60, 1240), 'github.com/data-professional-taiyabkhan/bluff-simulator', 20, fill=mix(BG, INK2, f3))
    return img.resize((W, H), Image.LANCZOS)


# ------------------------------------------------------------------ encode
def encode(name, frames):
    tmp = os.path.join(OUTDIR, name + '.tmp.mp4')
    final = os.path.join(OUTDIR, name + '.mp4')
    proc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                             '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                             '-crf', '18', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() == 0:
        os.replace(tmp, final)
    return final


def scene_intro():
    for k in range(int(5.5 * FPS)):
        yield intro_frame(k / FPS)


def scene_replay():
    for n, b in enumerate(beats):
        for k in range(int(DUR[b['type']] * FPS)):
            yield replay_frame(b, k / FPS, n + 1)


def scene_outro():
    for k in range(int(7.5 * FPS)):
        yield outro_frame(k / FPS)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'stills':
        intro_frame(4.5).save(os.path.join(OUTDIR, 'still_intro.png'))
        outro_frame(7).save(os.path.join(OUTDIR, 'still_outro.png'))
        trick = next(b for b in beats if b['type'] == 'play' and NAMES[b['player']] == 'Trickster' and b['mode'] == 'open' and not b['honest'])
        replay_frame(trick, 0.8, 1).save(os.path.join(OUTDIR, 'still_trick.png'))
        chk = next(b for b in beats if b['type'] == 'check')
        replay_frame(chk, 1.4, 2).save(os.path.join(OUTDIR, 'still_check.png'))
        replay_frame(chk, 0.6, 2).save(os.path.join(OUTDIR, 'still_check_why.png'))
        print('beats', len(beats), 'replay seconds', sum(DUR[b['type']] for b in beats))
    else:
        parts = [encode('1_intro', scene_intro()), encode('2_replay', scene_replay()), encode('3_outro', scene_outro())]
        lst = os.path.join(OUTDIR, 'list.txt')
        with open(lst, 'w') as f:
            for p in parts:
                f.write(f"file '{p}'\n")
        out = os.path.join(OUTDIR, 'bluff_game.mp4')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                        '-c', 'copy', '-movflags', '+faststart', out], check=True)
        print(out)
