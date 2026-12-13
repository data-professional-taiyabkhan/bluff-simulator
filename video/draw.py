"""Shared drawing helpers for the videos (Pillow, drawn at 2x and scaled down for smooth edges)."""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

W, H, S, FPS = 1080, 1350, 2, 30
FONT_DIR = '/usr/share/fonts/opentype/inter/'

BG = (14, 24, 21)
FELT = (22, 86, 63)
FELT_RIM = (13, 58, 42)
INK = (245, 245, 240)
INK2 = (160, 178, 170)
PANEL = (24, 37, 33)
GRIDC = (40, 56, 51)
RED = (235, 98, 99)
GREEN = (52, 199, 89)
BLUE = (51, 140, 237)
AQUA = (17, 186, 150)
ORANGE = (231, 102, 36)
VIOLET = (152, 120, 245)
YELLOW = (226, 168, 32)
GREY = (120, 136, 130)
CARD_BACK = (43, 47, 107)

_fonts = {}


def font(size, weight='Regular'):
    key = (int(size * S), weight)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_DIR + f'Inter-{weight}.otf', key[0])
    return _fonts[key]


def sc(v):
    return v * S


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def frame():
    img = Image.new('RGB', (W * S, H * S), BG)
    return img, ImageDraw.Draw(img)


def done(img):
    return img.resize((W, H), Image.LANCZOS)


def rrect(d, box, r, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([sc(x0), sc(y0), sc(x1), sc(y1)], radius=sc(r), fill=fill, outline=outline,
                        width=max(1, int(width * S)) if outline else 0)


def text(d, xy, s, size, weight='Regular', fill=INK, anchor='la'):
    d.text((sc(xy[0]), sc(xy[1])), s, font=font(size, weight), fill=fill, anchor=anchor)


def text_w(s, size, weight='Regular'):
    return font(size, weight).getlength(s) / S


def wrap(s, size, weight, width):
    words, lines, cur = s.split(), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if text_w(trial, size, weight) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def line(d, a, b, fill, width=2):
    d.line([sc(a[0]), sc(a[1]), sc(b[0]), sc(b[1])], fill=fill, width=int(width * S))


def dot(d, x, y, r, fill, ring=None):
    if ring:
        d.ellipse([sc(x - r - 3), sc(y - r - 3), sc(x + r + 3), sc(y + r + 3)], fill=ring)
    d.ellipse([sc(x - r), sc(y - r), sc(x + r), sc(y + r)], fill=fill)


def card_back(d, x, y, w=46, h=64, alpha=1.0, bg=BG):
    rrect(d, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), 6, fill=mix(bg, CARD_BACK, alpha),
          outline=mix(bg, (120, 128, 200), alpha), width=1.5)
    rrect(d, (x - w / 2 + 6, y - h / 2 + 6, x + w / 2 - 6, y + h / 2 - 6), 3, outline=mix(bg, (86, 94, 170), alpha), width=1)


def card_face(d, x, y, rank, w=92, h=128, highlight=None):
    rrect(d, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), 10, fill=(250, 250, 247),
          outline=highlight or (200, 200, 195), width=3 if highlight else 1.5)
    text(d, (x - w / 2 + 10, y - h / 2 + 8), rank, 19, 'Bold', fill=(30, 30, 30))
    text(d, (x, y + 4), rank, 44, 'ExtraBold', fill=(30, 30, 30), anchor='mm')


def encode(frames, path):
    """Pipe frames into one H.264 file; write to a temp name and rename when ffmpeg succeeds."""
    tmp = path[:-4] + '.tmp.mp4'
    proc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                             '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                             '-crf', '18', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait() == 0:
        os.replace(tmp, path)
    return path


def concat(parts, out):
    lst = out + '.list.txt'
    with open(lst, 'w') as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c', 'copy', '-movflags', '+faststart', out], check=True)
    os.remove(lst)
    return out
