#!/usr/bin/env python3
"""Recolour the cyan HUD look into the red "ops mode" look.

Every blue / cyan / green hue becomes a muted military red; low-saturation tints become a
faint warm tint, and brightness drops a little so nothing glares. Works on:
  - text files with colours (#rrggbb, #rgb, rgb()/rgba()): GTK CSS, SVG, xfwm4 themerc…
  - images (PNG/JPG): wallpapers, xfwm4 button images, icon PNGs

usage: recolor.py SRC DST            (file or directory; directories are copied recursively)
"""
import colorsys, os, re, shutil, sys

from PIL import Image
import numpy as np

RED_H = 357 / 360.0


def map_rgb(r, g, b):
    """0..255 ints → 0..255 ints."""
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    deg = h * 360
    if 135 <= deg <= 250:
        if s > 0.25:
            s, v = min(s, 0.75) * 0.95, v * 0.82
        else:
            s = s * 0.6
        h = RED_H
        r2, g2, b2 = colorsys.hsv_to_rgb(h, s, v)
        return round(r2 * 255), round(g2 * 255), round(b2 * 255)
    return r, g, b


HEX6 = re.compile(r"#([0-9a-fA-F]{6})\b")
HEX3 = re.compile(r"#([0-9a-fA-F]{3})\b")
RGB = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")


def recolor_text(s):
    def h6(m):
        v = m.group(1)
        r, g, b = map_rgb(int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))
        out = f"{r:02x}{g:02x}{b:02x}"
        return "#" + (out.upper() if v.isupper() else out)

    def h3(m):
        v = m.group(1)
        r, g, b = map_rgb(*(int(c * 2, 16) for c in v))
        return f"#{r:02x}{g:02x}{b:02x}"

    def rgb(m):
        r, g, b = map_rgb(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return m.group(0)[:m.group(0).index("(") + 1] + f"{r}, {g}, {b}"
    s = HEX6.sub(h6, s)
    s = HEX3.sub(h3, s)
    return RGB.sub(rgb, s)


def recolor_image_array(a):
    """a: float32 HxWx3 in 0..1 → recoloured array (vectorised version of map_rgb)."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    v = mx
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    h = np.zeros_like(mx)
    m = d > 1e-6
    rc = np.where(m, (mx - r) / np.maximum(d, 1e-6), 0)
    gc = np.where(m, (mx - g) / np.maximum(d, 1e-6), 0)
    bc = np.where(m, (mx - b) / np.maximum(d, 1e-6), 0)
    h = np.where(r == mx, bc - gc, np.where(g == mx, 2.0 + rc - bc, 4.0 + gc - rc))
    h = (h / 6.0) % 1.0
    deg = h * 360
    sel = (deg >= 135) & (deg <= 250) & m
    strong = sel & (s > 0.25)
    weak = sel & ~strong
    s2 = np.where(strong, np.minimum(s, 0.75) * 0.95, np.where(weak, s * 0.6, s))
    v2 = np.where(strong, v * 0.82, v)
    h2 = np.where(sel, RED_H, h)
    # hsv → rgb
    i = np.floor(h2 * 6).astype(int) % 6
    f = h2 * 6 - np.floor(h2 * 6)
    p, q, t = v2 * (1 - s2), v2 * (1 - f * s2), v2 * (1 - (1 - f) * s2)
    out = np.choose(i[..., None].repeat(3, -1).transpose(2, 0, 1),
                    [np.stack(x) for x in ((v2, t, p), (q, v2, p), (p, v2, t), (p, q, v2), (t, p, v2), (v2, p, q))])
    return np.moveaxis(out, 0, -1)


def recolor_image(src, dst, darken=1.0):
    im = Image.open(src)
    mode = im.mode
    rgba = im.convert("RGBA")
    a = np.asarray(rgba).astype(np.float32) / 255
    rgb = recolor_image_array(a[..., :3]) * darken
    out = np.concatenate([np.clip(rgb, 0, 1), a[..., 3:]], -1)
    img = Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")
    if mode not in ("RGBA", "LA", "P") or dst.lower().endswith((".jpg", ".jpeg")):
        img = img.convert("RGB")
    img.save(dst)


TEXT_EXT = (".css", ".svg", ".themerc", ".theme", ".xml", ".scss", ".rc", ".ini")


def process(src, dst, name_from=None, name_to=None):
    if os.path.isdir(src):
        for root, dirs, files in os.walk(src):
            rel = os.path.relpath(root, src)
            os.makedirs(os.path.join(dst, rel), exist_ok=True)
            for f in files:
                process(os.path.join(root, f), os.path.join(dst, rel, f), name_from, name_to)
        return
    low = src.lower()
    if os.path.islink(src):
        if os.path.lexists(dst):
            os.remove(dst)
        os.symlink(os.readlink(src), dst)
    elif low.endswith((".png", ".jpg", ".jpeg")):
        recolor_image(src, dst)
    elif low.endswith(TEXT_EXT) or os.path.basename(low) in ("themerc", "gtkrc", "index.theme"):
        with open(src, encoding="utf-8", errors="surrogateescape") as f:
            s = f.read()
        s = recolor_text(s)
        if name_from:
            s = s.replace(name_from, name_to)
        with open(dst, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write(s)
    else:
        shutil.copy2(src, dst)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    nf = sys.argv[3] if len(sys.argv) > 3 else None
    nt = sys.argv[4] if len(sys.argv) > 4 else None
    process(src, dst, nf, nt)
