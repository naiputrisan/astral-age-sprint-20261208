"""Astral Age Sprint -- procedural scene renderer.

Renders a 60 second vertical (720x1280) 80s New Age space-magic pilot:
nebula skies, chrome geometry, glowing sigils and the Hooded Traveller,
an original character drawn entirely from polygons and glow layers.

Everything is procedural: seeded value-noise nebulae, parallax starfields,
PIL-drawn sigils / chrome sprites / traveller silhouette.  Frames are
rendered one at a time and piped as raw RGB into ffmpeg (libx264), so the
whole film is never held in memory.
"""

import math
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1280
FPS = 24
DURATION = 60.0
NFRAMES = int(FPS * DURATION)
SEED = 19830807

# Canvas the nebula lives on (bigger than the frame so it can drift).
CW, CH = 900, 1560

rng = np.random.default_rng(SEED)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def value_noise(w, h, cells, rng):
    """One octave of smooth value noise, returned as float array h x w."""
    gh, gw = cells + 1, int(cells * w / h) + 1
    grid = rng.random((gh, gw)).astype(np.float32)
    img = Image.fromarray((grid * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) / 255.0


def make_nebula(palette, seed):
    """Multi-octave nebula on the big canvas, colourised with a palette.

    palette: list of (stop, (r, g, b)) with stops in 0..1.
    """
    r = np.random.default_rng(seed)
    n = np.zeros((CH, CW), dtype=np.float32)
    amp, cells = 1.0, 3
    for _ in range(5):
        n += amp * value_noise(CW, CH, cells, r)
        amp *= 0.55
        cells *= 2
    n /= n.max()
    n = np.power(n, 1.35)
    # a second, offset field breaks up the colour bands
    m = value_noise(CW, CH, 5, r)
    field = np.clip(0.72 * n + 0.45 * m, 0, 1)

    stops = np.array([p[0] for p in palette], dtype=np.float32)
    cols = np.array([p[1] for p in palette], dtype=np.float32)
    out = np.zeros((CH, CW, 3), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(field, stops, cols[:, c])
    # bright star-forming knots where the field peaks
    knots = np.clip((field - 0.78) * 4.0, 0, 1) ** 2
    out += knots[..., None] * np.array([0.55, 0.35, 0.55], dtype=np.float32)
    return out, field


def make_stars(count, seed, big=False):
    r = np.random.default_rng(seed)
    xs = r.random(count) * CW
    ys = r.random(count) * CH
    br = r.random(count) ** 2 * 0.85 + 0.15
    tw = r.random(count) * math.tau
    if big:  # a few bright stars get a cross sparkle drawn later
        br[: max(6, count // 14)] = 1.0
    return xs, ys, br, tw


def splat_stars(frame, stars, dx, dy, t, gain=1.0):
    xs, ys, br, tw = stars
    x = ((xs + dx) % CW).astype(np.int32)
    y = ((ys + dy) % CH).astype(np.int32)
    x0 = np.clip(x - (CW - W) // 2, 0, W - 1)
    y0 = np.clip(y - (CH - H) // 2, 0, H - 1)
    inside = (x >= (CW - W) // 2) & (x < (CW + W) // 2) & \
             (y >= (CH - H) // 2) & (y < (CH + H) // 2)
    twinkle = 0.72 + 0.28 * np.sin(t * 1.7 + tw)
    val = br * twinkle * gain
    np.add.at(frame[..., 0], (y0[inside], x0[inside]), val[inside] * 0.9)
    np.add.at(frame[..., 1], (y0[inside], x0[inside]), val[inside] * 0.95)
    np.add.at(frame[..., 2], (y0[inside], x0[inside]), val[inside])


def screen_add(base_img, glow_img):
    """Screen-blend a glow layer over a PIL image, in numpy."""
    a = np.asarray(base_img, dtype=np.float32) / 255.0
    b = np.asarray(glow_img, dtype=np.float32) / 255.0
    out = 1.0 - (1.0 - a) * (1.0 - b)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


# --------------------------------------------------------------------------
# palettes / fields (one per scene family)
# --------------------------------------------------------------------------

PAL_OPEN = [(0.0, (0.015, 0.01, 0.06)), (0.35, (0.10, 0.04, 0.28)),
            (0.62, (0.38, 0.10, 0.52)), (0.82, (0.85, 0.30, 0.62)),
            (1.0, (0.45, 0.85, 0.95))]
PAL_CHROME = [(0.0, (0.01, 0.02, 0.09)), (0.4, (0.05, 0.16, 0.38)),
              (0.68, (0.10, 0.42, 0.62)), (0.88, (0.30, 0.75, 0.85)),
              (1.0, (0.75, 0.45, 0.95))]
PAL_SIGIL = [(0.0, (0.02, 0.01, 0.05)), (0.38, (0.16, 0.05, 0.34)),
             (0.66, (0.45, 0.14, 0.40)), (0.86, (0.20, 0.55, 0.75)),
             (1.0, (0.95, 0.65, 0.35))]
PAL_WALK = [(0.0, (0.01, 0.01, 0.07)), (0.42, (0.07, 0.10, 0.36)),
            (0.7, (0.30, 0.22, 0.55)), (0.9, (0.80, 0.42, 0.55)),
            (1.0, (0.98, 0.78, 0.50))]

NEB = {}
FIELD = {}
for name, pal, sd in (("open", PAL_OPEN, 11), ("chrome", PAL_CHROME, 23),
                      ("sigil", PAL_SIGIL, 37), ("walk", PAL_WALK, 51)):
    NEB[name], FIELD[name] = make_nebula(pal, sd)

STARS_FAR = make_stars(420, 101)
STARS_NEAR = make_stars(150, 202, big=True)

# vignette
_vy, _vx = np.mgrid[0:H, 0:W]
_vd = np.sqrt(((_vx - W / 2) / (W * 0.72)) ** 2 + ((_vy - H / 2) / (H * 0.72)) ** 2)
VIGNETTE = np.clip(1.12 - 0.5 * np.clip(_vd - 0.55, 0, None) ** 2, 0.45, 1.0).astype(np.float32)


# --------------------------------------------------------------------------
# drawn elements
# --------------------------------------------------------------------------

def draw_sigil(draw, cx, cy, radius, rot, colour, width=3, sweep=1.0,
               spokes=True):
    """An original geometric sigil: ring, rune ticks, triangle + hexagon."""
    end = -90 + 360 * sweep
    if sweep >= 0.999:
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                     outline=colour, width=width)
        r2 = radius * 0.86
        draw.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], outline=colour, width=1)
    else:
        draw.arc([cx - radius, cy - radius, cx + radius, cy + radius],
                 start=-90, end=end, fill=colour, width=width)
    # rune ticks around the ring
    n = 24
    for i in range(n):
        a = rot + i * math.tau / n
        if math.degrees(a - rot) / 360.0 > sweep:
            continue
        r1, r2 = radius * 0.97, radius * (1.10 if i % 3 == 0 else 1.05)
        draw.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                   cx + r2 * math.cos(a), cy + r2 * math.sin(a)],
                  fill=colour, width=2)
    if sweep > 0.45:
        # triangle
        pts = []
        for i in range(3):
            a = rot * 1.6 - math.pi / 2 + i * 2 * math.pi / 3
            pts.append((cx + radius * 0.62 * math.cos(a),
                        cy + radius * 0.62 * math.sin(a)))
        draw.polygon(pts, outline=colour, width=2)
    if sweep > 0.7:
        pts = []
        for i in range(6):
            a = -rot - math.pi / 2 + i * math.pi / 3
            pts.append((cx + radius * 0.44 * math.cos(a),
                        cy + radius * 0.44 * math.sin(a)))
        draw.polygon(pts, outline=colour, width=2)
        if spokes:
            for (px, py) in pts[::2]:
                draw.line([cx, cy, px, py], fill=colour, width=1)
    draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=colour)


def draw_traveller(draw, cx, base_y, scale, rim=(150, 200, 255),
                   body=(6, 5, 16), staff_star=True, raise_staff=0.0):
    """The Hooded Traveller: an original cloaked figure with a star staff.

    Drawn from polygons: pointed hood, sweeping cloak, one arm raising a
    staff topped with a four-point star.  `raise_staff` 0..1 lifts the arm.
    """
    s = scale
    head_y = base_y - 300 * s
    # cloak: wide sweeping bell from shoulders to ground
    cloak = [
        (cx - 118 * s, base_y),
        (cx - 92 * s, base_y - 120 * s),
        (cx - 62 * s, head_y + 78 * s),
        (cx - 30 * s, head_y + 30 * s),
        (cx + 34 * s, head_y + 30 * s),
        (cx + 66 * s, head_y + 84 * s),
        (cx + 96 * s, base_y - 110 * s),
        (cx + 122 * s, base_y),
        (cx + 40 * s, base_y - 14 * s),
        (cx, base_y + 2 * s),
        (cx - 44 * s, base_y - 12 * s),
    ]
    draw.polygon(cloak, fill=body)
    # hood: pointed cowl with a dark face void
    hood = [
        (cx - 52 * s, head_y + 92 * s),
        (cx - 40 * s, head_y + 6 * s),
        (cx + 2 * s, head_y - 74 * s),
        (cx + 44 * s, head_y + 10 * s),
        (cx + 54 * s, head_y + 92 * s),
        (cx + 20 * s, head_y + 58 * s),
        (cx - 20 * s, head_y + 58 * s),
    ]
    draw.polygon(hood, fill=body)
    face = [(cx - 24 * s, head_y + 30 * s), (cx, head_y + 2 * s),
            (cx + 24 * s, head_y + 30 * s), (cx + 14 * s, head_y + 66 * s),
            (cx - 14 * s, head_y + 66 * s)]
    draw.polygon(face, fill=(2, 2, 8))
    # two faint star-eyes inside the hood
    for ex in (-9, 9):
        draw.ellipse([cx + (ex - 2.4) * s, head_y + 36 * s,
                      cx + (ex + 2.4) * s, head_y + 41 * s],
                     fill=(190, 230, 255))
    # rim light down the left edge of cloak and hood
    rim_pts = [(cx - 118 * s, base_y), (cx - 92 * s, base_y - 120 * s),
               (cx - 62 * s, head_y + 78 * s), (cx - 40 * s, head_y + 6 * s),
               (cx + 2 * s, head_y - 74 * s)]
    draw.line(rim_pts, fill=rim, width=max(2, int(4 * s)))
    # sash of small stars across the chest
    for i in range(5):
        px = cx + (-30 + i * 15) * s
        py = head_y + (120 + i * 16) * s
        draw.ellipse([px - 2.6 * s, py - 2.6 * s, px + 2.6 * s, py + 2.6 * s],
                     fill=(255, 214, 130))
    # staff arm: from shoulder out to the staff
    lift = raise_staff
    hand_x = cx + lerp(96, 128, lift) * s
    hand_y = head_y + lerp(150, 66, lift) * s
    draw.line([cx + 40 * s, head_y + 110 * s, hand_x, hand_y],
              fill=body, width=max(3, int(15 * s)))
    top_y = hand_y - 215 * s
    bot_y = base_y - 6 * s
    draw.line([hand_x, top_y, hand_x, bot_y], fill=(30, 22, 44),
              width=max(2, int(6 * s)))
    draw.line([hand_x, top_y, hand_x, bot_y], fill=(120, 100, 160),
              width=max(1, int(2 * s)))
    if staff_star:
        r1, r2 = 30 * s, 9 * s
        star = []
        for i in range(8):
            a = -math.pi / 2 + i * math.pi / 4 + 0.3 * math.sin(lift * 3)
            rr = r1 if i % 2 == 0 else r2
            star.append((hand_x + rr * math.cos(a), top_y + rr * math.sin(a)))
        draw.polygon(star, fill=(255, 226, 150))
        draw.ellipse([hand_x - 4 * s, top_y - 4 * s, hand_x + 4 * s,
                      top_y + 4 * s], fill=(255, 250, 230))


def chrome_sprite(size, kind):
    """A fake-chrome sprite: horizontal gradient bands + horizon glint."""
    y = np.linspace(0, 1, size)[:, None]
    band = 0.5 + 0.5 * np.sin(y * math.pi * 3.2 - 0.6)
    horizon = np.exp(-((y - 0.52) ** 2) / 0.002)
    top = np.exp(-((y - 0.10) ** 2) / 0.01)
    r = np.clip(0.25 + 0.55 * band + 0.7 * horizon + 0.3 * top, 0, 1)
    g = np.clip(0.35 + 0.55 * band + 0.75 * horizon + 0.35 * top, 0, 1)
    b = np.clip(0.55 + 0.40 * band + 0.55 * horizon + 0.45 * top, 0, 1)
    tex = (np.dstack([r, g, b]) * 255).astype(np.uint8)
    img = Image.fromarray(tex, "RGB").resize((size, size))
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    if kind == "ring":
        md.ellipse([size * 0.06, size * 0.06, size * 0.94, size * 0.94], fill=255)
        md.ellipse([size * 0.30, size * 0.30, size * 0.70, size * 0.70], fill=0)
    elif kind == "pyramid":
        md.polygon([(size * 0.5, size * 0.05), (size * 0.95, size * 0.92),
                    (size * 0.05, size * 0.92)], fill=255)
    elif kind == "diamond":
        md.polygon([(size * 0.5, size * 0.02), (size * 0.88, size * 0.5),
                    (size * 0.5, size * 0.98), (size * 0.12, size * 0.5)],
                   fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    edge = mask.filter(ImageFilter.GaussianBlur(1.2))
    return out, edge


CHROME_RING, _ = chrome_sprite(430, "ring")
CHROME_PYR, _ = chrome_sprite(360, "pyramid")
CHROME_DIA, _ = chrome_sprite(300, "diamond")


def make_crystal(w, h, colour):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(w * 0.5, 0), (w * 0.92, h * 0.38), (w * 0.78, h),
               (w * 0.22, h), (w * 0.08, h * 0.38)], fill=colour + (235,))
    d.polygon([(w * 0.5, 0), (w * 0.92, h * 0.38), (w * 0.5, h)],
              fill=(255, 255, 255, 70))
    d.line([(w * 0.5, 0), (w * 0.5, h)], fill=(255, 255, 255, 130), width=3)
    d.line([(w * 0.08, h * 0.38), (w * 0.92, h * 0.38)],
           fill=(255, 255, 255, 90), width=2)
    return img


CRYSTALS = [make_crystal(150, 330, (64, 200, 235)),
            make_crystal(110, 240, (200, 110, 255)),
            make_crystal(190, 420, (90, 240, 200)),
            make_crystal(90, 190, (255, 170, 90))]


# --------------------------------------------------------------------------
# frame composition
# --------------------------------------------------------------------------

def base_frame(neb_key, t, drift=14.0):
    neb = NEB[neb_key]
    ox = int((CW - W) // 2 + drift * math.sin(t * 0.11))
    oy = int((CH - H) // 2 + drift * 0.7 * math.cos(t * 0.09))
    frame = neb[oy:oy + H, ox:ox + W].copy()
    frame *= 0.92
    splat_stars(frame, STARS_FAR, t * 1.2, t * 0.5, t, 0.55)
    splat_stars(frame, STARS_NEAR, t * 3.0, t * 1.1, t * 1.3, 0.95)
    return frame


def glow_layer():
    return Image.new("RGB", (W, H), (0, 0, 0))


def finish(frame, glow=None, img=None):
    if img is None:
        img = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
    if glow is not None:
        img = screen_add(img, glow.filter(ImageFilter.GaussianBlur(6)))
        img = screen_add(img, glow.filter(ImageFilter.GaussianBlur(1.2)))
    arr = np.asarray(img, dtype=np.float32) / 255.0
    arr *= VIGNETTE[..., None]
    return Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))


def scene_opening(t):
    """0-8s: nebula bloom, sigil draws itself, the Traveller fades in."""
    frame = base_frame("open", t)
    img = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
    glow = glow_layer()
    gd = ImageDraw.Draw(glow)
    sweep = smoothstep(0.4, 4.6, t)
    pulse = 0.85 + 0.15 * math.sin(t * 2.0)
    col = tuple(int(c * pulse) for c in (255, 190, 90))
    draw_sigil(gd, W / 2, 400, 205, t * 0.15, col, width=5, sweep=float(sweep))
    # light rays from the sigil heart
    for i in range(6):
        a = t * 0.15 + i * math.pi / 3
        gd.line([W / 2, 400, W / 2 + 300 * math.cos(a), 400 + 300 * math.sin(a)],
                fill=(70, 45, 20), width=3)
    img = finish(None, glow, img)
    d = ImageDraw.Draw(img, "RGBA")
    fade = float(smoothstep(0.8, 2.6, t))
    if fade > 0:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        draw_traveller(ld, W / 2, 1130, 1.12, raise_staff=float(
            smoothstep(4.5, 7.5, t)))
        layer.putalpha(layer.getchannel("A").point(lambda a: int(a * fade)))
        img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    # ground mist band
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(26):
        yy = 1150 + i * 5
        d.line([0, yy, W, yy], fill=(120, 80, 180, max(0, 26 - i)))
    return img


def scene_chrome(t):
    """8-22s: chrome geometry drifting over a teal nebula."""
    lt = t - 8.0
    frame = base_frame("chrome", t, drift=22.0)
    img = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
    glow = glow_layer()
    gd = ImageDraw.Draw(glow)
    draw_sigil(gd, 120, 180, 78, -lt * 0.3, (90, 200, 255), width=3)
    draw_sigil(gd, 610, 1080, 92, lt * 0.22, (255, 120, 220), width=3)
    img = finish(None, glow, img)
    # chrome sprites on slow orbits
    items = [
        (CHROME_RING, 360 + 190 * math.sin(lt * 0.23), 400 + 60 * math.cos(lt * 0.31), lt * 9),
        (CHROME_PYR, 180 + 60 * math.sin(lt * 0.4 + 2), 830 + 90 * math.sin(lt * 0.27), lt * 6),
        (CHROME_DIA, 560 + 50 * math.cos(lt * 0.35), 760 + 110 * math.cos(lt * 0.21 + 1), -lt * 11),
        (CHROME_PYR, 520 + 70 * math.sin(lt * 0.18 + 4), 220 + 40 * math.sin(lt * 0.5), -lt * 5),
    ]
    for sprite, cx, cy, ang in items:
        sp = sprite.rotate(ang, resample=Image.BICUBIC, expand=False)
        img.paste(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)), sp)
    d = ImageDraw.Draw(img, "RGBA")
    # horizon grid glow, pure 80s
    hy = 1010
    for i in range(9):
        yy = hy + int(14 * (1.6 ** i))
        if yy < H:
            d.line([0, yy, W, yy], fill=(40, 190, 230, 120), width=2)
    for i in range(-6, 7):
        d.line([W / 2 + i * 26, hy, W / 2 + i * 130, H],
               fill=(40, 190, 230, 70), width=2)
    return img


def scene_sigils(t):
    """22-38s: a garden of crystals under rotating sigils."""
    lt = t - 22.0
    frame = base_frame("sigil", t, drift=18.0)
    img = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
    glow = glow_layer()
    gd = ImageDraw.Draw(glow)
    pulse = 0.8 + 0.2 * math.sin(lt * 1.6)
    draw_sigil(gd, W / 2, 360, 235, lt * 0.25,
               tuple(int(c * pulse) for c in (255, 170, 80)), width=5)
    draw_sigil(gd, 130, 760, 95, -lt * 0.4, (110, 230, 255), width=3)
    draw_sigil(gd, 596, 830, 80, lt * 0.5, (235, 130, 255), width=3)
    # rising sparks
    r = np.random.default_rng(7)
    for i in range(46):
        sx = (r.random() * W + 30 * math.sin(lt * 0.8 + i)) % W
        sy = (1150 - ((lt * 46 + i * 97) % 900))
        gd.ellipse([sx - 2.4, sy - 2.4, sx + 2.4, sy + 2.4],
                   fill=(120, 90, 40))
    img = finish(None, glow, img)
    # crystal garden along the bottom
    spots = [(70, 1280, 0), (215, 1280, 1), (330, 1280, 2), (520, 1280, 3),
             (600, 1280, 1), (150, 1280, 3), (440, 1280, 0)]
    for (cx, by, ci) in spots:
        cr = CRYSTALS[ci]
        img.paste(cr, (int(cx - cr.width / 2), int(by - cr.height)), cr)
    return img


RIDGE = [(0, 1010), (120, 972), (260, 1004), (400, 958), (540, 996),
         (720, 962)]


def ridge_y(x):
    for (x0, y0), (x1, y1) in zip(RIDGE, RIDGE[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return RIDGE[-1][1]


def scene_walk(t):
    """38-50s: the Traveller crosses a starlit ridge, staff raised."""
    lt = t - 38.0
    frame = base_frame("walk", t, drift=26.0)
    img = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
    glow = glow_layer()
    gd = ImageDraw.Draw(glow)
    # a great ringed planet hangs in the sky
    pcx, pcy, pr = 520, 300, 130
    for rr in range(pr, 0, -6):
        c = int(30 + 90 * (1 - rr / pr))
        gd.ellipse([pcx - rr, pcy - rr * 0.92, pcx + rr, pcy + rr * 0.92],
                   fill=(c // 3, c // 2, c))
    gd.ellipse([pcx - pr * 1.7, pcy - 16, pcx + pr * 1.7, pcy + 16],
               outline=(140, 110, 60), width=5)
    draw_sigil(gd, 130, 210, 84, lt * 0.3, (255, 190, 110), width=3)
    img = finish(None, glow, img)
    d = ImageDraw.Draw(img, "RGBA")
    # ridge silhouette
    ridge = RIDGE + [(720, 1280), (0, 1280)]
    d.polygon(ridge, fill=(5, 4, 14, 255))
    d.line(RIDGE, fill=(150, 130, 220, 200), width=3)
    # the traveller walks the ridge, staff raised high, feet on the crest
    wx = lerp(150, 545, lt / 12.0)
    bob = 4 * math.sin(lt * 4.4)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    draw_traveller(ld, wx, ridge_y(wx) + 10 + bob, 0.62,
                   rim=(255, 200, 140), raise_staff=1.0)
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    return img


def scene_finale(t):
    """50-60s: the opening composition returns, complete and glowing."""
    lt = t - 50.0
    frame = base_frame("open", t)
    img = Image.fromarray((np.clip(frame, 0, 1) * 255).astype(np.uint8))
    glow = glow_layer()
    gd = ImageDraw.Draw(glow)
    swell = 0.8 + 0.35 * float(smoothstep(0, 6, lt)) + 0.1 * math.sin(lt * 1.4)
    col = tuple(int(min(255, c * swell)) for c in (255, 196, 96))
    draw_sigil(gd, W / 2, 400, 218, lt * 0.12, col, width=6, sweep=1.0)
    draw_sigil(gd, W / 2, 400, 130, -lt * 0.2, (140, 220, 255), width=3,
               sweep=1.0)
    for i in range(8):
        a = lt * 0.12 + i * math.pi / 4
        gd.line([W / 2, 400, W / 2 + 330 * math.cos(a), 400 + 330 * math.sin(a)],
                fill=(64, 44, 18), width=3)
    img = finish(None, glow, img)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    draw_traveller(ld, W / 2, 1130, 1.12, raise_staff=1.0)
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(26):
        yy = 1150 + i * 5
        d.line([0, yy, W, yy], fill=(120, 80, 180, max(0, 26 - i)))
    # gentle fade only in the final second
    fade = float(smoothstep(59.0, 60.0, t))
    if fade > 0:
        black = Image.new("RGB", (W, H), (0, 0, 0))
        img = Image.blend(img, black, fade * 0.85)
    return img


SCENES = [(0.0, 8.0, scene_opening), (8.0, 22.0, scene_chrome),
          (22.0, 38.0, scene_sigils), (38.0, 50.0, scene_walk),
          (50.0, 60.0, scene_finale)]


def render_frame(idx):
    t = idx / FPS
    for (a, b, fn) in SCENES:
        if a <= t < b or (t >= 59.9 and fn is scene_finale):
            return fn(t)
    return scene_finale(t)


def main():
    out_silent = "video_silent.mp4"
    cmd = ["/usr/bin/ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
           "-pix_fmt", "yuv420p", out_silent]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(NFRAMES):
        img = render_frame(i)
        proc.stdin.write(img.tobytes())
        if i % 240 == 0:
            print(f"frame {i}/{NFRAMES}", file=sys.stderr)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit("ffmpeg video encode failed")
    return out_silent


if __name__ == "__main__":
    main()
