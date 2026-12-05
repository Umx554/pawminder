"""Render every animation state to a PNG contact sheet.

    python3 tools/preview.py out.png [scale]
"""

import os
import sys

import cairo

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pawminder import art  # noqa: E402


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "preview.png"
    scale = float(sys.argv[2]) if len(sys.argv) > 2 else 4
    rows = [(s, art.frames(s)) for s in art.STATES]
    cols = max(len(f) for _, f in rows) + 1
    cw, ch = art.CANVAS_W * scale, art.CANVAS_H * scale
    label_w = 0
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(cols * cw + label_w),
                              int(len(rows) * ch))
    cr = cairo.Context(surf)
    cr.set_source_rgb(0.16, 0.17, 0.2)
    cr.paint()
    for r, (name, poses) in enumerate(rows):
        cr.save()
        cr.translate(0, r * ch)
        cr.set_source_rgb(0.85, 0.85, 0.85)
        cr.select_font_face("sans")
        cr.set_font_size(12 * scale / 4)
        cr.move_to(6, 18 * scale / 4)
        cr.show_text(name)
        cr.restore()
        for c, pose in enumerate(poses):
            cr.save()
            cr.translate((c + 1) * cw, r * ch)
            cr.scale(scale, scale)
            art.draw_cat(cr, pose)
            cr.restore()
        # a mirrored copy of the first frame in the label column
        cr.save()
        cr.translate(cw, r * ch)
        cr.scale(-scale, scale)
        art.draw_cat(cr, poses[0], flip=True)
        cr.restore()
    surf.write_to_png(out)
    print(out)


if __name__ == "__main__":
    main()
