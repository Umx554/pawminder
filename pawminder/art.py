"""Marasi's look: an original white Persian cat drawn with cairo.

Everything is drawn from simple shapes, so there are no sprite files to ship.
A pose is a small dict; ``draw_cat`` turns it into a picture inside a
CANVAS_W x CANVAS_H box (in "art units"), facing right. The caller scales and
mirrors it. Fluffiness comes from drawing each body part as a cloud of
overlapping circles: all outlines first, then all fills, so only the outer
silhouette keeps a line.
"""

from __future__ import annotations

import math

CANVAS_W = 64
CANVAS_H = 56
GROUND = 53

FUR = (0.975, 0.965, 0.95)
FUR_SHADE = (0.90, 0.875, 0.85)
OUTLINE = (0.47, 0.42, 0.40)
EAR_PINK = (0.95, 0.72, 0.76)
NOSE_PINK = (0.91, 0.58, 0.64)
MOUTH = (0.55, 0.35, 0.37)
TONGUE = (0.95, 0.55, 0.62)
PUPIL = (0.13, 0.11, 0.10)
EYE_BLUE = (0.42, 0.70, 0.98)
EYE_ORANGE = (0.96, 0.64, 0.20)
SHADOW = (0.0, 0.0, 0.0, 0.16)

# fur colour presets (name -> hex) and eye presets (name -> (cat's right, left))
FUR_PRESETS = {
    "white": "#f9f6f2", "cream": "#f2dfbd", "silver": "#c9ccd3",
    "blue": "#8f99aa", "ginger": "#e59a52", "chocolate": "#87583f",
    "black": "#3b3737",
}
EYE_PRESETS = {
    "odd": ("#6bb3fa", "#f5a333"), "blue": ("#6bb3fa", "#6bb3fa"),
    "copper": ("#f5a333", "#f5a333"), "green": ("#7cc96b", "#7cc96b"),
    "gold": ("#f2c94c", "#f2c94c"),
}


def _hex(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def fur_hex(fur):
    """A preset name or '#rrggbb' -> '#rrggbb' (white if unknown)."""
    hx = FUR_PRESETS.get(fur, fur)
    try:
        _hex(hx)
        return hx if hx.startswith("#") else "#" + hx
    except (ValueError, AttributeError):
        return FUR_PRESETS["white"]


def set_palette(fur="white", eyes="odd"):
    """Recolour Marasi. Shading and outline are derived from the fur."""
    global FUR, FUR_SHADE, OUTLINE, EYE_BLUE, EYE_ORANGE, NOSE_PINK
    base = _hex(fur_hex(fur))
    lum = 0.2126 * base[0] + 0.7152 * base[1] + 0.0722 * base[2]
    FUR = base
    if lum < 0.35:   # dark fur: shade lighter, outline near-black
        FUR_SHADE = _mix(base, (1, 1, 1), 0.10)
        OUTLINE = _mix(base, (0, 0, 0), 0.55)
        NOSE_PINK = (0.62, 0.38, 0.42)
    else:
        FUR_SHADE = _mix(base, (0.45, 0.38, 0.33), 0.16)
        OUTLINE = _mix(base, (0.18, 0.14, 0.13), 0.62)
        NOSE_PINK = (0.91, 0.58, 0.64)
    right, left = EYE_PRESETS.get(eyes, EYE_PRESETS["odd"])
    EYE_BLUE, EYE_ORANGE = _hex(right), _hex(left)

LINE = 1.15


def _cloud(cr, circles, fill=None, line=LINE):
    """Draw overlapping circles as one fluffy shape with a single outline."""
    fill = FUR if fill is None else fill
    cr.set_source_rgb(*OUTLINE)
    for x, y, r in circles:
        cr.arc(x, y, r + line, 0, 2 * math.pi)
        cr.fill()
    cr.set_source_rgb(*fill)
    for x, y, r in circles:
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.fill()


def _shade(cr, circles, color=None):
    color = FUR_SHADE if color is None else color
    cr.set_source_rgb(*color)
    for x, y, r in circles:
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.fill()


def _plume(cr, points, r0, r1):
    """A Persian plume tail: circles along a polyline, thinning to the tip."""
    n = len(points)
    circles = []
    for i, (x, y) in enumerate(points):
        t = i / max(1, n - 1)
        circles.append((x, y, r0 + (r1 - r0) * t))
    _cloud(cr, circles)
    # a soft inner shade line gives the tail some volume
    _shade(cr, [(x, y + r * 0.35, r * 0.45) for x, y, r in circles[1:-1]])


def _tail_points(base, angle, length, curl, steps=7):
    """Points along a tail starting at base, heading at angle, curling."""
    x, y = base
    pts = [(x, y)]
    seg = length / steps
    a = angle
    for _ in range(steps):
        x += math.cos(a) * seg
        y += math.sin(a) * seg
        a += curl
        pts.append((x, y))
    return pts


def _ears(cr, hx, hy, r, tilt=0.0):
    """Small, wide-set, rounded Persian ears."""
    for side in (-1, 1):
        ang = -math.pi / 2 + side * (0.78 + tilt * side)
        bx = hx + math.cos(ang) * r * 0.80
        by = hy + math.sin(ang) * r * 0.80
        tip_ang = ang + side * 0.12
        tx = hx + math.cos(tip_ang) * (r + 5.2)
        ty = hy + math.sin(tip_ang) * (r + 5.2)
        perp = ang + math.pi / 2
        w = 4.6
        p1 = (bx + math.cos(perp) * w, by + math.sin(perp) * w)
        p2 = (bx - math.cos(perp) * w, by - math.sin(perp) * w)
        cr.move_to(*p1)
        cr.curve_to(p1[0], p1[1], tx, ty - 0.4, tx, ty)
        cr.curve_to(tx, ty, p2[0], p2[1], *p2)
        cr.close_path()
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(LINE * 2)
        cr.stroke_preserve()
        cr.set_source_rgb(*FUR)
        cr.fill()
        # inner pink
        ix = bx + (tx - bx) * 0.25
        iy = by + (ty - by) * 0.25
        cr.move_to(ix + math.cos(perp) * w * 0.5, iy + math.sin(perp) * w * 0.5)
        cr.line_to(bx + (tx - bx) * 0.82, by + (ty - by) * 0.82)
        cr.line_to(ix - math.cos(perp) * w * 0.5, iy - math.sin(perp) * w * 0.5)
        cr.close_path()
        cr.set_source_rgb(*EAR_PINK)
        cr.fill()


def _eye(cr, x, y, color, state, look=(0.0, 0.0)):
    r = 3.3
    if state == "open":
        cr.set_source_rgb(*OUTLINE)
        cr.arc(x, y, r + 0.7, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgb(*color)
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.fill()
        lx, ly = look
        cr.set_source_rgb(*PUPIL)
        cr.save()
        cr.translate(x + lx * 0.8, y + ly * 0.6)
        cr.scale(0.62, 1.0)
        cr.arc(0, 0, r * 0.78, 0, 2 * math.pi)
        cr.restore()
        cr.fill()
        cr.set_source_rgb(1, 1, 1)
        cr.arc(x - 1.0, y - 1.2, 1.05, 0, 2 * math.pi)
        cr.fill()
        cr.arc(x + 1.1, y + 1.0, 0.45, 0, 2 * math.pi)
        cr.fill()
    elif state == "happy":  # ^ ^
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(1.2)
        cr.set_line_cap(1)
        cr.move_to(x - 2.6, y + 1.0)
        cr.curve_to(x - 1.2, y - 2.0, x + 1.2, y - 2.0, x + 2.6, y + 1.0)
        cr.stroke()
    else:  # closed / sleepy: a soft downward curve with lashes
        cr.set_source_rgb(*OUTLINE)
        cr.set_line_width(1.2)
        cr.set_line_cap(1)
        cr.move_to(x - 2.8, y)
        cr.curve_to(x - 1.2, y + 1.8, x + 1.2, y + 1.8, x + 2.8, y)
        cr.stroke()


def _face(cr, hx, hy, pose, flip):
    eyes = pose.get("eyes", "open")
    mouth = pose.get("mouth", "closed")
    look = pose.get("look", (0.0, 0.0))
    # odd eyes: the cat's right eye is blue, its left eye orange; keep that
    # true when the whole drawing is mirrored.
    left, right = (EYE_BLUE, EYE_ORANGE)
    if flip:
        left, right = right, left
    ex = 5.4
    ey = hy + 0.6
    _eye(cr, hx - ex, ey, left, eyes, look)
    _eye(cr, hx + ex, ey, right, eyes, look)
    # blush
    cr.set_source_rgba(0.96, 0.62, 0.68, 0.35)
    for s in (-1, 1):
        cr.save()
        cr.translate(hx + s * 8.2, hy + 4.6)
        cr.scale(1.6, 1.0)
        cr.arc(0, 0, 1.4, 0, 2 * math.pi)
        cr.restore()
        cr.fill()
    # flat Persian nose: a tiny rounded triangle right between the eyes
    ny = hy + 4.0
    cr.set_source_rgb(*NOSE_PINK)
    cr.move_to(hx - 1.5, ny - 0.6)
    cr.line_to(hx + 1.5, ny - 0.6)
    cr.line_to(hx, ny + 1.0)
    cr.close_path()
    cr.fill()
    cr.set_source_rgb(*MOUTH)
    cr.set_line_width(0.75)
    cr.set_line_cap(1)
    if mouth == "open":
        cr.save()
        cr.translate(hx, ny + 2.9)
        cr.scale(1.0, 1.2)
        cr.arc(0, 0, 1.45, 0, 2 * math.pi)
        cr.restore()
        cr.fill_preserve()
        cr.set_source_rgb(*TONGUE)
        cr.fill()
    else:
        cr.move_to(hx, ny + 1.0)
        cr.line_to(hx, ny + 1.8)
        cr.move_to(hx - 1.9, ny + 2.0)
        cr.curve_to(hx - 1.0, ny + 2.8, hx, ny + 2.4, hx, ny + 1.8)
        cr.curve_to(hx, ny + 2.4, hx + 1.0, ny + 2.8, hx + 1.9, ny + 2.0)
        cr.stroke()
        if mouth == "tongue":
            cr.set_source_rgb(*TONGUE)
            cr.arc(hx + 0.4, ny + 3.0, 0.9, 0, math.pi)
            cr.fill()
    # whiskers, faint
    cr.set_source_rgba(*OUTLINE, 0.45)
    cr.set_line_width(0.5)
    for s in (-1, 1):
        for dy in (-0.6, 0.8):
            cr.move_to(hx + s * 7.5, ny + 1.0 + dy * 0.6)
            cr.line_to(hx + s * 12.5, ny + dy * 1.6)
    cr.stroke()


def _head(cr, hx, hy, pose, flip):
    tilt = pose.get("head_tilt", 0.0)
    cr.save()
    cr.translate(hx, hy)
    cr.rotate(tilt)
    _ears(cr, 0, 0, 10.5)
    # round head plus a ruff of cheek fluff
    _cloud(cr, [
        (0, 0.5, 11.0),
        (-8.5, 4.5, 5.0), (8.5, 4.5, 5.0),
        (-5.0, 8.2, 4.6), (5.0, 8.2, 4.6), (0, 9.4, 4.4),
        (-10.6, 1.0, 3.2), (10.6, 1.0, 3.2),
    ])
    _face(cr, 0, 0, pose, flip)
    cr.restore()


def _ground_shadow(cr, cx, w):
    cr.save()
    cr.translate(cx, GROUND + 1.0)
    cr.scale(w, 2.4)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(*SHADOW)
    cr.fill()


def _sit(cr, pose, flip):
    b = pose.get("breathe", 0.0)
    _ground_shadow(cr, 32, 17)
    sway = pose.get("tail", 0.0)
    tail = _tail_points((21, 50), math.pi * 1.0, 20, 0.10 + sway * 0.05)
    _plume(cr, tail, 5.0, 3.0)
    # body: a pear of fluff
    _cloud(cr, [
        (30, 41 - b, 13.5 + b * 0.4),
        (23, 45, 9.5), (37, 45, 9.5),
        (30, 31 - b, 10.5),
        (21, 37, 6.0), (39, 37, 6.0),
    ])
    _shade(cr, [(30, 47, 6.5)])
    # chest ruff
    _shade(cr, [(34, 36 - b, 5.0), (31, 40 - b, 4.5), (37, 40 - b, 4.2)], FUR)
    # front paws, one possibly raised
    paw_up = pose.get("paw_up", 0.0)
    _cloud(cr, [(29, 50.5, 3.6)])
    if paw_up <= 0:
        _cloud(cr, [(37, 50.5, 3.6)])
    _head(cr, 34 + pose.get("head_dx", 0.0),
          21 - b * 0.6 + pose.get("head_dy", 0.0), pose, flip)
    if paw_up > 0:  # grooming paw in front of the mouth
        _cloud(cr, [(38, 37 - paw_up, 3.0), (40, 32 - paw_up * 2.5, 3.3)])


def _walk(cr, pose, flip):
    phase = pose.get("phase", 0.0)
    bob = abs(math.sin(phase)) * 0.9
    _ground_shadow(cr, 31, 20)
    tail_sway = math.sin(phase * 0.5) * 0.12 + pose.get("tail", 0.0) * 0.2
    tail = _tail_points((14, 36 - bob), math.pi * 1.22 + tail_sway, 21,
                        0.17)
    _plume(cr, tail, 5.0, 3.2)
    # back legs first (far side), then body, then near legs
    legs = [(19, 0.0), (26, math.pi), (38, math.pi), (45, 0.0)]
    for i, (lx, off) in enumerate(legs):
        if i % 2 == 1:
            continue
        _leg(cr, lx, phase + off, bob, far=True)
    _cloud(cr, [
        (21, 39 - bob, 10.5), (31, 38 - bob, 11.5), (41, 39 - bob, 10.5),
        (26, 44 - bob, 7.0), (37, 44 - bob, 7.0),
    ])
    _shade(cr, [(31, 46 - bob, 5.0)])
    for i, (lx, off) in enumerate(legs):
        if i % 2 == 0:
            continue
        _leg(cr, lx, phase + off, bob, far=False)
    _head(cr, 48, 26 - bob, pose, flip)


def _leg(cr, lx, ph, bob, far):
    lift = max(0.0, math.sin(ph)) * 2.6
    dx = math.cos(ph) * 2.4
    top = 44 - bob
    foot_y = GROUND - 2.4 - lift
    color = FUR_SHADE if far else FUR
    cr.set_source_rgb(*OUTLINE)
    cr.set_line_width(7.6)
    cr.set_line_cap(1)
    cr.move_to(lx, top)
    cr.line_to(lx + dx, foot_y)
    cr.stroke()
    cr.set_source_rgb(*color)
    cr.set_line_width(5.4)
    cr.move_to(lx, top)
    cr.line_to(lx + dx, foot_y)
    cr.stroke()


def _sleep(cr, pose, flip):
    b = pose.get("breathe", 0.0)
    _ground_shadow(cr, 32, 21)
    # curled loaf
    _cloud(cr, [
        (30, 44 - b, 12.0 + b * 0.5), (20, 46, 8.5), (40, 46, 8.5),
        (27, 38 - b, 8.0), (35, 39 - b, 7.5),
    ])
    _shade(cr, [(28, 49, 6.0)])
    # tail wrapped around the front
    tail = _tail_points((16, 48), math.pi * 0.5 - 0.6, 30, -0.10, steps=8)
    tail = [(x, min(y, 50.5)) for x, y in tail]
    _plume(cr, tail, 4.6, 3.0)
    pose = dict(pose, eyes="closed", mouth="closed")
    _head(cr, 42, 39 - b * 0.4, pose, flip)
    # paws peeking out under the chin
    _cloud(cr, [(38, 50.5, 3.0), (45, 50.5, 3.0)])


def draw_cat(cr, pose, flip=False):
    """Draw Marasi in art units (CANVAS_W x CANVAS_H), facing right."""
    cr.save()
    sq = pose.get("squash", 0.0)
    lift = pose.get("lift", 0.0)
    cr.translate(CANVAS_W / 2, GROUND)
    cr.scale(1 + sq * 0.12, 1 - sq * 0.12)
    cr.translate(-CANVAS_W / 2, -GROUND - lift)
    kind = pose.get("kind", "sit")
    {"sit": _sit, "walk": _walk, "sleep": _sleep}[kind](cr, pose, flip)
    cr.restore()


# ---------------------------------------------------------------------------
# animation frames per behaviour state

def frames(state):
    """Return the list of poses that make up one loop of a state."""
    if state == "sit":
        poses = []
        for i in range(8):
            b = math.sin(i / 8 * 2 * math.pi) * 0.6
            poses.append({"kind": "sit", "breathe": b,
                          "tail": math.sin(i / 8 * 2 * math.pi)})
        poses[5] = dict(poses[5], eyes="closed")  # blink
        return poses
    if state == "look":  # sitting, eyes following something
        return [{"kind": "sit", "look": (1.0, 0.2)},
                {"kind": "sit", "look": (1.0, 0.2), "tail": 0.6},
                {"kind": "sit", "look": (-1.0, 0.2), "tail": 0.0},
                {"kind": "sit", "look": (-1.0, 0.2), "tail": -0.6}]
    if state == "walk":
        return [{"kind": "walk", "phase": i / 8 * 2 * math.pi}
                for i in range(8)]
    if state == "sleep":
        return [{"kind": "sleep", "breathe": math.sin(i / 6 * 2 * math.pi)}
                for i in range(6)]
    if state == "groom":
        seq = [0.0, 0.5, 1.0, 0.6, 1.0, 0.6, 1.0, 0.4]
        return [{"kind": "sit", "paw_up": p, "eyes": "happy",
                 "mouth": "tongue" if p > 0.8 else "closed",
                 "head_tilt": 0.10, "head_dy": 1.0} for p in seq]
    if state == "bounce":
        seq = [(0.6, 0), (-0.5, 5), (-0.3, 9), (0.0, 10), (-0.3, 8),
               (-0.4, 4), (0.8, 0), (0.0, 0)]
        return [{"kind": "sit", "squash": s, "lift": l, "eyes": "happy"}
                for s, l in seq]
    if state == "talk":
        return [{"kind": "sit", "mouth": "open"}, {"kind": "sit"},
                {"kind": "sit", "mouth": "open", "breathe": 0.4},
                {"kind": "sit", "eyes": "happy"}]
    if state == "stretch":  # waking up
        return [{"kind": "sit", "eyes": "closed", "mouth": "open",
                 "head_dy": -1.0, "squash": -0.4},
                {"kind": "sit", "eyes": "closed", "mouth": "open",
                 "head_dy": -1.5, "squash": -0.6},
                {"kind": "sit", "eyes": "closed", "squash": -0.2},
                {"kind": "sit", "eyes": "open"}]
    raise KeyError(state)


STATES = ("sit", "look", "walk", "sleep", "groom", "bounce", "talk", "stretch")
