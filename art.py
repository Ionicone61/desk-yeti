"""The dark desk yeti, drawn with Cairo.

Geometry is ported 1:1 from ICE BOX's hugo.js (viewBox 0 0 120 132) so he is
recognisably Frosty's sibling; only the palette is dark/HUD and a few extra moods
and animation hooks are added.

draw(cr, pose) draws him in the 120x132 coordinate space. `pose` is a dict:
  mood   : happy | think | alert | sleep | giggle | worried | surprised
  bob    : vertical offset (breathing / hopping)
  blink  : 0..1 eyelid closure
  look   : (dx, dy) pupil offset, roughly -3..3
  arm_l, arm_r : arm rotation in radians (wave = negative for left arm raise)
  shiver : horizontal jitter in px
  glow   : outline colour override (r, g, b) for alerts
  t      : time in seconds (sparkles, Zs)
  foot_l, foot_r : foot lift in px (walking)
  lean   : body lean in radians (walking direction)
  shade  : 0..1 darkness (stepping into the cave)
  depth  : 0..1 scale-down + raise (walking deeper into the cave)

draw_cave(cr, open_, alpha, t) draws Bruce's cave door in the same 120x132 space.
"""
import math
import cairo

# palette ------------------------------------------------------------------------------
CYAN = (0.0, 0.847, 1.0)
CYAN_DEEP = (0.0, 0.66, 0.80)
FUR_IN = (0.20, 0.27, 0.36)
FUR_MID = (0.12, 0.17, 0.235)
FUR_OUT = (0.07, 0.10, 0.145)
SKIN = (0.10, 0.19, 0.27)
BELLY = (0.16, 0.235, 0.32)
INK = (0.02, 0.05, 0.08)
BROW = (0.80, 0.95, 1.0)
SCLERA = (0.90, 0.97, 1.0)
CHEEK = (1.0, 0.45, 0.72)
NOSE = CYAN_DEEP
SPARK = (0.75, 0.97, 1.0)

# Two suits share every shape. "bruce" is the everyday cyan look; "dark" is Dark Night:
# raven-black feathers, owl mask with helmet wings, a war hammer, and a muted ops-red glow.
SUIT = "bruce"
PALETTES = {
    "bruce": dict(CYAN=CYAN, CYAN_DEEP=CYAN_DEEP, FUR_IN=FUR_IN, FUR_MID=FUR_MID, FUR_OUT=FUR_OUT,
                  SKIN=SKIN, BELLY=BELLY, INK=INK, BROW=BROW, SCLERA=SCLERA, CHEEK=CHEEK,
                  NOSE=NOSE, SPARK=SPARK),
    "dark": dict(CYAN=(0.80, 0.20, 0.24), CYAN_DEEP=(0.52, 0.11, 0.14),
                 FUR_IN=(0.17, 0.16, 0.19), FUR_MID=(0.10, 0.095, 0.115), FUR_OUT=(0.05, 0.045, 0.055),
                 SKIN=(0.12, 0.10, 0.11), BELLY=(0.19, 0.16, 0.18), INK=(0.04, 0.02, 0.025),
                 BROW=(0.95, 0.74, 0.72), SCLERA=(1.0, 0.93, 0.90), CHEEK=(0.85, 0.25, 0.30),
                 NOSE=(0.30, 0.27, 0.28), SPARK=(1.0, 0.55, 0.55)),
}
_DARK_DEFAULT = dict(PALETTES["dark"])   # the hand-tuned muted military red


def _mix(c, t, k):
    return tuple(c[i] * (1 - k) + t[i] * k for i in range(3))


def set_accent(rgb=None):
    """Dark Night's glow colour as 0..1 floats (e.g. a green HUD); None = the default muted red.
    Only the glow and the tints follow the accent: the raven suit stays black."""
    pal = dict(_DARK_DEFAULT)
    if rgb:
        a = tuple(max(0.0, min(1.0, float(x))) for x in rgb)
        white = (1.0, 1.0, 1.0)
        pal.update(CYAN=a, CYAN_DEEP=tuple(x * 0.65 for x in a), CHEEK=_mix(a, white, 0.08),
                   BROW=_mix(a, white, 0.72), SCLERA=_mix(a, white, 0.88), SPARK=_mix(a, white, 0.45))
    PALETTES["dark"] = pal
    if SUIT == "dark":
        set_suit("dark")


STEEL_HI = (0.30, 0.28, 0.31)
STEEL_LO = (0.09, 0.085, 0.10)


def set_suit(name):
    """Switch every colour (and the costume) between "bruce" and "dark"."""
    global SUIT
    if name not in PALETTES:
        name = "bruce"
    SUIT = name
    globals().update(PALETTES[name])
    _BODY_CACHE.clear(); _ARM_CACHE.clear()


def _q(cr, x0, y0, qx, qy, ex, ey):
    """Quadratic Bézier as Cairo cubic."""
    cr.curve_to(x0 + 2 / 3 * (qx - x0), y0 + 2 / 3 * (qy - y0),
                ex + 2 / 3 * (qx - ex), ey + 2 / 3 * (qy - ey), ex, ey)


def shag(cr, cx, cy, rx, ry, n, amp, rot=0.0):
    """Fluffy scalloped outline, same maths as hugo.js shag()."""
    step = math.pi * 2 / n

    def P(a, k):
        return cx + math.cos(a + rot) * rx * k, cy + math.sin(a + rot) * ry * k
    x, y = P(0, 1 - amp * 0.35)
    cr.move_to(x, y)
    for i in range(n):
        a = i * step
        wob = 1 + amp * (0.75 + 0.5 * math.sin(i * 2.3))
        qx, qy = P(a + step / 2, wob)
        ex, ey = P(a + step, 1 - amp * 0.35)
        _q(cr, x, y, qx, qy, ex, ey)
        x, y = ex, ey
    cr.close_path()


def ellipse(cr, cx, cy, rx, ry):
    cr.save(); cr.translate(cx, cy); cr.scale(rx, ry)
    cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore()


def fur():
    g = cairo.RadialGradient(54, 46, 2, 60, 60, 75)
    g.add_color_stop_rgb(0, *FUR_IN)
    g.add_color_stop_rgb(0.6, *FUR_MID)
    g.add_color_stop_rgb(1, *FUR_OUT)
    return g


def outline(cr, col, width, glow=True):
    """Stroke current path with a soft HUD glow, preserving the path."""
    if glow:
        cr.set_source_rgba(*col, 0.22); cr.set_line_width(width + 3.2); cr.stroke_preserve()
    cr.set_source_rgba(*col, 0.95); cr.set_line_width(width); cr.stroke()


def fill_outline(cr, src, col, width, glow=True):
    cr.set_source(src) if isinstance(src, cairo.Pattern) else cr.set_source_rgb(*src)
    cr.fill_preserve()
    outline(cr, col, width, glow)


def horn(cr, pts, col):
    (x0, y0), (q1x, q1y), (x1, y1), (q2x, q2y), (x2, y2) = pts
    cr.move_to(x0, y0); _q(cr, x0, y0, q1x, q1y, x1, y1); _q(cr, x1, y1, q2x, q2y, x2, y2); cr.close_path()
    g = cairo.LinearGradient(0, 4, 0, 30)
    g.add_color_stop_rgb(0, 0.92, 1.0, 1.0)
    g.add_color_stop_rgb(1, *CYAN)
    cr.set_source(g); cr.fill_preserve()
    outline(cr, col, 1.3)


def sparkle(cr, x, y, s, a):
    cr.save(); cr.translate(x, y); cr.scale(s, s)
    cr.move_to(0, -5); cr.line_to(1.2, -1.2); cr.line_to(5, 0); cr.line_to(1.2, 1.2)
    cr.line_to(0, 5); cr.line_to(-1.2, 1.2); cr.line_to(-5, 0); cr.line_to(-1.2, -1.2); cr.close_path()
    cr.set_source_rgba(*SPARK, a); cr.fill(); cr.restore()


# face parts ------------------------------------------------------------------------------
def brows(cr, mood):
    shapes = {
        "happy": [((42, 41), (50, 36), (57, 41)), ((63, 41), (70, 36), (78, 41))],
        "giggle": [((42, 40), (50, 35), (57, 40)), ((63, 40), (70, 35), (78, 40))],
        "think": [((42, 40), (50, 37), (57, 41)), ((63, 37), (71, 33), (78, 37))],
        "alert": [((42, 37), (50, 31), (57, 36)), ((63, 36), (70, 31), (78, 37))],
        "surprised": [((42, 36), (50, 30), (57, 35)), ((63, 35), (70, 30), (78, 36))],
        "worried": [((42, 38), (50, 37), (57, 34)), ((63, 34), (70, 37), (78, 38))],
        "sleep": [((42, 43), (50, 41), (57, 43)), ((63, 43), (70, 41), (78, 43))],
    }[mood]
    cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_width(2.4)
    cr.set_source_rgb(*BROW)
    for (a, q, b) in shapes:
        cr.move_to(*a); _q(cr, a[0], a[1], q[0], q[1], b[0], b[1]); cr.stroke()


def eyes(cr, mood, look, blink):
    dx, dy = look
    if mood in ("sleep", "giggle"):
        # closed: sleep = gentle arcs down, giggle = happy ^^ arcs up
        cr.set_source_rgb(*BROW); cr.set_line_width(2.2); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for x in (50, 70):
            if mood == "sleep":
                cr.move_to(x - 6, 52); _q(cr, x - 6, 52, x, 57, x + 6, 52)
            else:
                cr.move_to(x - 6, 55); _q(cr, x - 6, 55, x, 47, x + 6, 55)
            cr.stroke()
        return
    big = 1.15 if mood == "surprised" else 1.0
    for x in (50, 70):
        ellipse(cr, x, 52, 7.2 * big, 8.2 * big)
        cr.set_source_rgb(*SCLERA); cr.fill_preserve()
        cr.set_source_rgb(*INK); cr.set_line_width(1.3); cr.stroke()
        px, py = x + dx, 53 + dy
        r = 3.4 if mood == "surprised" else 4.2
        cr.arc(px, py, r + 1.1, 0, 2 * math.pi); cr.set_source_rgba(*CYAN, 0.9); cr.fill()  # iris glow ring
        cr.arc(px, py, r, 0, 2 * math.pi); cr.set_source_rgb(*INK); cr.fill()
        cr.arc(px + 1.6, py - 2, 1.5, 0, 2 * math.pi); cr.set_source_rgb(1, 1, 1); cr.fill()
        if blink > 0.01:  # lid slides down from the top
            h = 16.8 * blink
            cr.save()
            ellipse(cr, x, 52, 7.9 * big, 8.9 * big); cr.clip()
            cr.rectangle(x - 9, 43.0 - 0.5, 18, h + 0.5); cr.set_source_rgb(*SKIN); cr.fill()
            cr.restore()


def mouth(cr, mood, t):
    if mood in ("happy", "giggle"):
        open_ = 76 if mood == "happy" else 80
        cr.move_to(48, 63); _q(cr, 48, 63, 60, open_, 72, 63); _q(cr, 72, 63, 60, 69, 48, 63); cr.close_path()
        cr.set_source_rgb(*INK); cr.fill_preserve()
        cr.set_source_rgba(*CYAN, 0.6); cr.set_line_width(0.8); cr.stroke()
        cr.set_source_rgb(1, 1, 1)
        for tri in (((53, 64.6), (55.5, 68.5), (57.6, 65.6)), ((62.4, 65.6), (64.5, 68.5), (67, 64.6))):
            cr.move_to(*tri[0]); cr.line_to(*tri[1]); cr.line_to(*tri[2]); cr.close_path(); cr.fill()
    elif mood == "think":
        cr.move_to(52, 67); _q(cr, 52, 67, 58, 64.5, 68, 66.5)
        cr.set_source_rgb(*BROW); cr.set_line_width(2.2); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.stroke()
    elif mood in ("alert", "surprised"):
        ellipse(cr, 60, 67, 4.5, 5.5); cr.set_source_rgb(*INK); cr.fill_preserve()
        cr.set_source_rgba(*CYAN, 0.6); cr.set_line_width(0.8); cr.stroke()
        ellipse(cr, 60, 69, 2.5, 2); cr.set_source_rgb(1, 0.56, 0.69); cr.fill()
    elif mood == "worried":
        cr.move_to(51, 68); _q(cr, 51, 68, 55.5, 64, 60, 67); _q(cr, 60, 67, 64.5, 64, 69, 68)
        cr.set_source_rgb(*BROW); cr.set_line_width(2.0); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.stroke()
    elif mood == "sleep":
        ellipse(cr, 60, 66.5, 2.6, 2.0 + 0.6 * math.sin(t * 1.6)); cr.set_source_rgb(*INK); cr.fill()


def _mirror(pts):
    return [(120 - x, y) for x, y in pts]


def _path(cr, pts):
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.close_path()


def _steel():
    g = cairo.LinearGradient(0, 10, 0, 60)
    g.add_color_stop_rgb(0, *STEEL_HI); g.add_color_stop_rgb(1, *STEEL_LO)
    return g


# owl mask cap: covers the brow, dips to a point between the eyes
MASK_CAP = [(24, 47), (24, 34), (28, 24), (36, 17), (48, 13), (60, 12), (72, 13), (84, 17), (92, 24),
            (96, 34), (96, 47), (88, 41), (78, 39), (69, 41), (60, 50), (51, 41), (42, 39), (32, 41)]


def head_dark(cr, col):
    for side in (-1, 1):                                     # feathered helmet wings, behind the head
        bx = 60 + side * 31
        for ang, ln, w in ((-160, 21, 4.6), (-138, 24, 5.0), (-116, 21, 4.6)):
            a = math.radians(ang if side < 0 else -180 - ang)
            cx, cy = bx + math.cos(a) * ln * 0.55, 34 + math.sin(a) * ln * 0.55
            cr.save(); cr.translate(cx, cy); cr.rotate(a)
            ellipse(cr, 0, 0, ln * 0.55, w); cr.restore()
            fill_outline(cr, _steel(), col, 1.0)
            cr.save(); cr.translate(cx, cy); cr.rotate(a)
            cr.move_to(-ln * 0.45, 0); cr.line_to(ln * 0.45, 0); cr.restore()
            cr.set_source_rgba(*col, 0.45); cr.set_line_width(0.7); cr.stroke()
    shag(cr, 60, 50, 37, 33, 26, 0.08); fill_outline(cr, fur(), col, 1.5)   # sleeker: feathers
    ellipse(cr, 60, 57, 25.5, 19.5); fill_outline(cr, SKIN, col, 1.1, glow=False)
    for cx in (38.5, 81.5):
        ellipse(cr, cx, 64, 4.5, 2.6); cr.set_source_rgba(*CHEEK, 0.22); cr.fill()
    for ex in (50, 70):                                     # owl eye discs
        g = cairo.RadialGradient(ex, 52, 6, ex, 52, 13)
        g.add_color_stop_rgb(0, 0.42, 0.38, 0.40); g.add_color_stop_rgb(1, 0.20, 0.18, 0.20)
        cr.arc(ex, 52, 12.5, 0, 2 * math.pi); fill_outline(cr, g, col, 1.2, glow=False)
        cr.set_source_rgba(*col, 0.55); cr.set_line_width(0.8)
        for i in range(12):                                  # feather rays around each disc
            a = i * math.pi / 6
            cr.move_to(ex + 9.5 * math.cos(a), 52 + 9.5 * math.sin(a))
            cr.line_to(ex + 12 * math.cos(a), 52 + 12 * math.sin(a)); cr.stroke()
    _path(cr, MASK_CAP); fill_outline(cr, _steel(), col, 1.4)
    cr.move_to(60, 14); cr.line_to(60, 47)                  # centre ridge
    cr.set_source_rgba(*col, 0.55); cr.set_line_width(1.0); cr.stroke()
    _path(cr, [(55.5, 56), (64.5, 56), (60, 63.5)])         # beak
    fill_outline(cr, (0.26, 0.23, 0.24), col, 0.9, glow=False)


def head_static(cr, col):
    if SUIT == "dark":
        return head_dark(cr, col)
    horn(cr, ((37, 30), (22, 22), (24, 5), (33, 17), (45, 22)), col)
    horn(cr, ((83, 30), (98, 22), (96, 5), (87, 17), (75, 22)), col)
    shag(cr, 60, 50, 37, 33, 22, 0.13); fill_outline(cr, fur(), col, 1.5)
    shag(cr, 60, 30, 12, 7, 8, 0.35, -0.4); cr.set_source_rgba(*FUR_IN, 1); cr.fill()   # forelock tuft
    ellipse(cr, 60, 56, 25.5, 20.5); fill_outline(cr, SKIN, col, 1.1, glow=False)
    for cx in (38.5, 81.5):
        ellipse(cr, cx, 63, 5, 3); cr.set_source_rgba(*CHEEK, 0.33); cr.fill()
    ellipse(cr, 60, 59.5, 3.8, 2.6); cr.set_source_rgb(*NOSE); cr.fill()


def face(cr, mood, look, blink, t):
    brows(cr, mood)
    eyes(cr, mood, look, blink)
    mouth(cr, mood, t)


def head(cr, col, mood, look, blink, t):
    head_static(cr, col)
    face(cr, mood, look, blink, t)


# The torso + head never change shape, only colour, so they're rendered once per glow
# colour into an image and stamped each frame. Cuts per-frame drawing cost ~5x.
_BODY_CACHE = {}
_PAD_X, _PAD_Y, _CW, _CH, _OS = 20, 20, 160, 160, 1   # cache covers -20..140 × -20..140 at 1:1


def _body_surface(col):
    key = tuple(round(c, 3) for c in col)
    surf = _BODY_CACHE.get(key)
    if surf is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, _CW * _OS, _CH * _OS)
        c = cairo.Context(surf)
        c.scale(_OS, _OS); c.translate(_PAD_X, _PAD_Y)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        shag(c, 60, 94, 33, 30, 20, 0.12 if SUIT == "bruce" else 0.07); fill_outline(c, fur(), col, 1.5)
        ellipse(c, 60, 99, 17, 15); c.set_source_rgba(*BELLY, 0.95); c.fill()
        if SUIT == "dark":                                   # breast feathers
            c.set_source_rgba(*col, 0.22); c.set_line_width(0.9)
            for row, y in enumerate((90, 97, 104, 111)):
                for x in range(50 - (row % 2) * 4, 72, 8):
                    c.move_to(x - 3.5, y); _q(c, x - 3.5, y, x, y + 4, x + 3.5, y); c.stroke()
        head_static(c, col)
        if len(_BODY_CACHE) > 6:
            _BODY_CACHE.clear()
        _BODY_CACHE[key] = surf
    return surf


_ARM_CACHE = {}


def _arm_surface(col, side, cx, rot):
    key = (tuple(round(c, 3) for c in col), side)
    surf = _ARM_CACHE.get(key)
    if surf is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, _CW, _CH)
        c = cairo.Context(surf); c.translate(_PAD_X, _PAD_Y); c.set_line_join(cairo.LINE_JOIN_ROUND)
        if SUIT == "dark":
            if side == 1:
                hammer(c, col)
            raven_wing(c, side, cx, col)
        else:
            shag(c, cx, 95, 9.5, 19, 10, 0.2, rot); fill_outline(c, fur(), col, 1.3)
        if len(_ARM_CACHE) > 12:
            _ARM_CACHE.clear()
        _ARM_CACHE[key] = surf
    return surf


# wing in "outward" units: x = cx + side * u
WING = [(-5, 79), (5, 83), (11, 95), (11, 108), (7, 104), (6, 116), (2, 110), (-1, 119), (-4, 110),
        (-8, 100), (-8, 88)]


def raven_wing(c, side, cx, col):
    pts = [(cx + side * u, y) for u, y in WING]
    _path(c, pts); fill_outline(c, fur(), col, 1.3)
    c.set_source_rgba(*col, 0.35); c.set_line_width(0.8)
    for u, y in ((7, 104), (2, 110), (-4, 110)):            # feather lines to each notch
        c.move_to(cx + side * 1, 86); c.line_to(cx + side * u, y); c.stroke()


def hammer(c, col):
    """A plain Norse-style war hammer, held below the right wing: handle, wraps, block head, one rune."""
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.save(); c.translate(7, 0)
    c.move_to(97, 98); c.line_to(97, 117)                   # handle
    c.set_source_rgb(0.20, 0.13, 0.11); c.set_line_width(3.6); c.stroke()
    c.set_source_rgba(*col, 0.5); c.set_line_width(0.7)
    for y in (101, 104, 107, 110, 113):                     # leather wraps
        c.move_to(95.3, y); c.line_to(98.7, y + 1.4); c.stroke()
    c.arc(97, 96.5, 2.2, 0, 2 * math.pi); fill_outline(c, _steel(), col, 0.8, glow=False)  # pommel
    head_pts = [(86, 117), (108, 117), (110, 119.5), (110, 127), (108, 129.5), (86, 129.5), (84, 127),
                (84, 119.5)]
    g = cairo.LinearGradient(0, 117, 0, 130)
    g.add_color_stop_rgb(0, *STEEL_HI); g.add_color_stop_rgb(1, *STEEL_LO)
    _path(c, head_pts); fill_outline(c, g, col, 1.2)
    c.move_to(94, 121); c.line_to(97, 123.3); c.line_to(100, 121)   # rune: a simple chevron + bar
    c.move_to(97, 123.3); c.line_to(97, 127)
    c.set_source_rgba(*col, 0.9); c.set_line_width(1.1); c.stroke()
    c.restore()


def _stamp(cr, surf):
    cr.save()
    cr.translate(-_PAD_X, -_PAD_Y)
    cr.set_source_surface(surf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint()
    cr.restore()


def _stamp_body(cr, col):
    cr.save()
    cr.translate(-_PAD_X, -_PAD_Y); cr.scale(1 / _OS, 1 / _OS)
    cr.set_source_surface(_body_surface(col), 0, 0)
    cr.get_source().set_filter(cairo.FILTER_BILINEAR)
    cr.paint()
    cr.restore()


def draw(cr, pose):
    shade, depth = pose.get("shade", 0.0), pose.get("depth", 0.0)
    if shade > 0.001 or depth > 0.001:
        cr.push_group()
        cr.save()
        k = 1 - 0.22 * depth                      # smaller and a bit higher = further away
        cr.translate(60, 128 - 10 * depth); cr.scale(k, k); cr.translate(-60, -128)
        _draw(cr, dict(pose, shade=0, depth=0), extras=depth < 0.05)
        cr.restore()
        if shade > 0:
            cr.set_operator(cairo.OPERATOR_ATOP); cr.set_source_rgba(0.0, 0.01, 0.02, min(1.0, shade)); cr.paint()
        cr.pop_group_to_source(); cr.paint_with_alpha(max(0.0, 1 - max(0.0, shade - 0.75) * 4))
        return
    _draw(cr, pose)


def _draw(cr, pose, extras=True):
    mood = pose.get("mood", "happy")
    bob = pose.get("bob", 0.0)
    t = pose.get("t", 0.0)
    col = pose.get("glow", CYAN)
    cr.save()
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    # floor shadow + soft cyan floor glow
    ellipse(cr, 60, 128, 32 - bob * 0.6, 4); cr.set_source_rgba(0, 0, 0, 0.45); cr.fill()
    ellipse(cr, 60, 128, 26, 2.4); cr.set_source_rgba(*col, 0.18); cr.fill()

    for fx, lift in ((44, pose.get("foot_l", 0.0)), (76, pose.get("foot_r", 0.0))):
        ellipse(cr, fx + pose.get("shiver", 0.0), 121 - lift + max(0.0, bob) * 0.3, 12.5, 6.5)
        fill_outline(cr, SKIN, col, 1.2, glow=False)
    lean = pose.get("lean", 0.0)
    if lean:
        cr.translate(60, 120); cr.rotate(lean); cr.translate(-60, -120)
    cr.translate(pose.get("shiver", 0.0), bob)
    for side, cx, rot, ang in ((-1, 27, 0.35, pose.get("arm_l", 0.0)), (1, 93, -0.35, pose.get("arm_r", 0.0))):
        cr.save()
        sx, sy = cx - side * 2, 80            # shoulder pivot
        cr.translate(sx, sy); cr.rotate(ang); cr.translate(-sx, -sy)
        _stamp(cr, _arm_surface(col, side, cx, rot))
        cr.restore()
    _stamp_body(cr, col)
    # little HUD core on the belly, pulses with breathing
    ellipse(cr, 60, 100, 3.2, 3.2); cr.set_source_rgba(*col, 0.35 + 0.25 * math.sin(t * 2.2)); cr.fill()
    face(cr, mood, pose.get("look", (0, 0)), pose.get("blink", 0.0), t)
    cr.restore()

    # extras that don't bob
    if not extras:
        return
    if mood == "sleep":
        cr.select_font_face("Ubuntu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        for i in range(3):
            ph = (t * 0.35 + i / 3) % 1.0
            cr.set_font_size(7 + ph * 7)
            cr.set_source_rgba(*CYAN, math.sin(ph * math.pi) * 0.9)
            cr.move_to(90 + ph * 14, 30 - ph * 26); cr.show_text("z")
    elif mood in ("alert", "worried"):
        a = 0.6 + 0.4 * math.sin(t * 8)
        cr.select_font_face("Ubuntu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(20); cr.set_source_rgba(*col, a)
        cr.move_to(100, 18); cr.show_text("!")
    else:
        sparkle(cr, 106, 28, 0.9, max(0.0, math.sin(t * 1.8)) * 0.9)
        sparkle(cr, 13, 54, 0.7, max(0.0, math.sin(t * 1.5 + 1.6)) * 0.9)
    if mood == "think":
        for i in range(3):
            a = 0.3 + 0.7 * max(0.0, math.sin(t * 5 - i * 0.9))
            cr.arc(98 + i * 7, 12, 2.2, 0, 2 * math.pi); cr.set_source_rgba(*CYAN, a); cr.fill()


# --------------------------------------------------------------------------- the cave door
ROCK_IN = (0.13, 0.15, 0.18)
ROCK_OUT = (0.05, 0.06, 0.08)
STEEL = (0.09, 0.12, 0.16)

ARCH = [(4, 131), (2, 96), (6, 62), (14, 34), (28, 12), (46, 0), (68, -3), (88, 4), (104, 20),
        (113, 44), (117, 74), (116, 104), (118, 131)]
HOLE = [(22, 131), (21, 92), (24, 62), (33, 38), (46, 24), (62, 20), (78, 25), (90, 40),
        (97, 62), (99, 92), (98, 131)]


def _poly(cr, pts):
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)


def cave_hole(cr):
    """Path of the doorway (used to clip Bruce while he's inside)."""
    _poly(cr, HOLE); cr.close_path()


def draw_cave_back(cr, alpha, t):
    """Rock arch + dark interior. Drawn behind Bruce."""
    if alpha <= 0.01:
        return
    cr.push_group()
    # rock arch (outer minus doorway)
    _poly(cr, ARCH); cr.close_path()
    g = cairo.RadialGradient(60, 60, 10, 60, 70, 90)
    g.add_color_stop_rgb(0, *ROCK_IN); g.add_color_stop_rgb(1, *ROCK_OUT)
    cr.set_source(g); cr.fill_preserve()
    cr.set_source_rgba(*CYAN, 0.35); cr.set_line_width(1.2); cr.stroke()
    # rock cracks / facets
    cr.set_source_rgba(0.35, 0.45, 0.55, 0.35); cr.set_line_width(0.8)
    for a, b in (((10, 70), (20, 66)), ((12, 104), (21, 110)), ((104, 56), (112, 60)), ((101, 96), (115, 92)),
                 ((40, 8), (46, 16)), ((80, 6), (76, 18))):
        cr.move_to(*a); cr.line_to(*b); cr.stroke()
    # doorway interior
    cave_hole(cr)
    g = cairo.LinearGradient(0, 20, 0, 131)
    g.add_color_stop_rgb(0, 0.0, 0.01, 0.02); g.add_color_stop_rgb(1, 0.02, 0.05, 0.07)
    cr.set_source(g); cr.fill_preserve()
    cr.set_source_rgba(*CYAN, 0.75); cr.set_line_width(1.4); cr.stroke()
    # ground glow at the threshold
    ellipse(cr, 60, 130, 44, 3); cr.set_source_rgba(*CYAN, 0.18); cr.fill()
    cr.pop_group_to_source(); cr.paint_with_alpha(alpha)


def draw_cave_door(cr, open_, alpha, t):
    """Steel door in the doorway, hinged on the left. open_ 0 = shut, 1 = wide open."""
    if alpha <= 0.01 or open_ >= 0.999:
        return
    cr.push_group()
    cr.save()
    cave_hole(cr); cr.clip()
    w = 1 - open_                                  # visible width fraction (perspective swing)
    cr.translate(22, 0); cr.scale(max(w, 0.02), 1); cr.translate(-22, 0)
    cave_hole(cr)
    g = cairo.LinearGradient(22, 0, 99, 0)
    g.add_color_stop_rgb(0, *STEEL); g.add_color_stop_rgb(0.5, 0.13, 0.17, 0.22); g.add_color_stop_rgb(1, *STEEL)
    cr.set_source(g); cr.fill()
    # panels + rivets
    cr.set_source_rgba(*CYAN, 0.28); cr.set_line_width(1.0)
    for y in (52, 80, 108):
        cr.move_to(26, y); cr.line_to(95, y); cr.stroke()
    cr.move_to(60, 22); cr.line_to(60, 131); cr.stroke()
    for y in (40, 66, 94, 122):
        for x in (30, 90):
            cr.arc(x, y, 1.3, 0, 2 * math.pi); cr.set_source_rgba(0.6, 0.75, 0.85, 0.6); cr.fill()
    # keypad light
    cr.rectangle(84, 70, 7, 10); cr.set_source_rgba(0.02, 0.05, 0.08, 1); cr.fill()
    cr.arc(87.5, 73.5, 1.6, 0, 2 * math.pi)
    cr.set_source_rgba(*CYAN, 0.6 + 0.4 * math.sin(t * 3)); cr.fill()
    cr.restore()
    cr.pop_group_to_source(); cr.paint_with_alpha(alpha)
