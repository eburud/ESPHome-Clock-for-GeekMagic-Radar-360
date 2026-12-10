#!/usr/bin/env python3
"""Generate the PCB background for the Flip clock face.

Draws a green circuit board (traces, vias, SMD parts, silkscreen) with the
two empty flip cards on top, and writes it to dist/radar360-clock/flip-pcb.png.
The clock draws this image as one block and then only adds the digits, the
card split lines, the seconds LEDs, the date and AM/PM. Everything else is
baked in, which keeps each redraw fast.

The layout constants at the top must match the Flip face in the display
lambda of radar360-clock.yaml (CARD_*, LED_R, DATE_*, AMPM_*).

Needs Pillow (ESPHome's own Python has it):

  $(brew --prefix esphome)/libexec/bin/python3 tools/gen_flip_background.py

The output is deterministic (fixed random seed), so re-running it gives the
same image unless you change the script.
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "radar360-clock" / "flip-pcb.png"

SIZE, CX, CY = 360, 180, 180
BOARD_R = 175            # board edge; the panel shows a circle of r=180

# Flip cards (must match the YAML)
CARD_W, CARD_H, CARD_GAP, CARD_Y = 124, 136, 12, 112
CARD_X = (CX - CARD_GAP // 2 - CARD_W, CX + CARD_GAP // 2)
CARD_RADIUS = 10

# Areas the clock prints into; kept free of traces
AMPM_BOX = (150, 70, 210, 104)
DATE_BOX = (92, 260, 268, 300)

LED_R = 163              # seconds LEDs (drawn lit by the clock)

# Colours
MASK = (18, 86, 46)       # green solder mask
TRACE = (44, 138, 74)     # copper under the mask
TRACE_EDGE = (30, 110, 60)
GOLD = (200, 164, 88)     # exposed copper (ENIG)
GOLD_DARK = (150, 118, 60)
HOLE = (12, 18, 14)
SILK = (230, 230, 220)
EDGE = (8, 46, 26)
CARD_TOP = (50, 50, 54)
CARD_BOT = (42, 42, 46)
CARD_SHADOW = (8, 40, 22)
HINGE = (22, 22, 24)

rng = random.Random(360)


def card_boxes(margin=0):
    return [(x - margin, CARD_Y - margin, x + CARD_W + margin, CARD_Y + CARD_H + margin)
            for x in CARD_X]


def inside(box, x, y):
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


KEEPOUT = card_boxes(6) + [
    (AMPM_BOX[0] - 6, AMPM_BOX[1] - 6, AMPM_BOX[2] + 6, AMPM_BOX[3] + 6),
    (DATE_BOX[0] - 6, DATE_BOX[1] - 6, DATE_BOX[2] + 6, DATE_BOX[3] + 6),
    (138, 26, 222, 56),   # silkscreen title
    (126, 314, 234, 334),  # silkscreen footer
]


def free(x, y, r_max=LED_R - 10):
    if math.hypot(x - CX, y - CY) > r_max:
        return False
    return not any(inside(b, x, y) for b in KEEPOUT)


def free_box(box, r_max=LED_R - 10):
    x0, y0, x1, y1 = box
    pts = [(x0, y0), (x1, y0), (x0, y1), (x1, y1), ((x0 + x1) / 2, (y0 + y1) / 2)]
    if not all(free(x, y, r_max) for x, y in pts):
        return False
    return not any(b[0] < x1 and x0 < b[2] and b[1] < y1 and y0 < b[3] for b in KEEPOUT)


DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def route(start, d, steps):
    """Walk from start in 45-degree directions; returns the polyline."""
    pts = [start]
    x, y = start
    seg = rng.randint(6, 16)
    for _ in range(steps):
        dx, dy = DIRS[d]
        nx, ny = x + dx * 3, y + dy * 3
        if not free(nx, ny):
            # try to turn 45 degrees either way
            for nd in ((d + 1) % 8, (d - 1) % 8, (d + 2) % 8, (d - 2) % 8):
                tx, ty = x + DIRS[nd][0] * 3, y + DIRS[nd][1] * 3
                if free(tx, ty):
                    d, seg = nd, rng.randint(4, 12)
                    pts.append((x, y))
                    break
            else:
                break
            continue
        x, y = nx, ny
        seg -= 1
        if seg <= 0:
            pts.append((x, y))
            d = (d + rng.choice((-1, 1))) % 8
            seg = rng.randint(6, 16)
    pts.append((x, y))
    return pts


def main():
    img = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    d = ImageDraw.Draw(img)

    # Board and edge
    d.ellipse([CX - 179, CY - 179, CX + 179, CY + 179], fill=EDGE)
    d.ellipse([CX - BOARD_R, CY - BOARD_R, CX + BOARD_R, CY + BOARD_R], fill=MASK)

    # SMD parts: 0603-style resistors / capacitors with silkscreen outlines.
    # Placed first, so the traces route around them and start at their pads.
    parts = []
    for _ in range(3000):
        if len(parts) >= 12:
            break
        horiz = rng.random() < 0.5
        w, h = (14, 7) if horiz else (7, 14)
        x, y = rng.randrange(30, 330 - w), rng.randrange(30, 330 - h)
        box = (x - 3, y - 3, x + w + 3, y + h + 3)
        if not free_box((box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6)):
            continue
        parts.append((x, y, w, h, horiz))
        KEEPOUT.append(box)

    def via_ok(v, vias):
        return free(*v) and all(math.dist(v, o) >= 12 for o in vias)

    # Traces with 45-degree bends: one from each part pad, plus some loose
    # ones between vias. Every trace ends in a via.
    starts = []
    for x, y, w, h, horiz in parts:
        if horiz:
            starts += [((x - 6, y + h // 2), 4), ((x + w + 6, y + h // 2), 0)]
        else:
            starts += [((x + w // 2, y - 6), 6), ((x + w // 2, y + h + 6), 2)]
    for _ in range(160):
        v = (rng.randrange(30, 330, 3), rng.randrange(30, 330, 3))
        starts.append((v, rng.randrange(8)))

    vias = []
    for (sx, sy), d0 in starts:
        if not free(sx, sy):
            continue
        pts = route((sx, sy), d0, rng.randint(15, 70))
        end_pt = pts[-1]
        if math.dist(pts[0], end_pt) < 15 or not via_ok(end_pt, vias):
            continue
        d.line(pts, fill=TRACE_EDGE, width=5, joint="curve")
        d.line(pts, fill=TRACE, width=3, joint="curve")
        vias.append(end_pt)
        # loose traces get a via at their start too
        if (sx, sy) not in [s for s, _ in starts[:2 * len(parts)]] and via_ok((sx, sy), vias):
            vias.append((sx, sy))

    for vx, vy in vias:
        d.ellipse([vx - 4, vy - 4, vx + 4, vy + 4], fill=GOLD)
        d.ellipse([vx - 1, vy - 1, vx + 1, vy + 1], fill=HOLE)

    for x, y, w, h, horiz in parts:
        d.rectangle((x - 3, y - 3, x + w + 3, y + h + 3), outline=SILK)
        if horiz:
            d.line([(x - 6, y + h // 2), (x, y + h // 2)], fill=TRACE, width=3)
            d.line([(x + w, y + h // 2), (x + w + 6, y + h // 2)], fill=TRACE, width=3)
            d.rectangle([x, y, x + 4, y + h], fill=GOLD)
            d.rectangle([x + w - 4, y, x + w, y + h], fill=GOLD)
        else:
            d.line([(x + w // 2, y - 6), (x + w // 2, y)], fill=TRACE, width=3)
            d.line([(x + w // 2, y + h), (x + w // 2, y + h + 6)], fill=TRACE, width=3)
            d.rectangle([x, y, x + w, y + 4], fill=GOLD)
            d.rectangle([x, y + h - 4, x + w, y + h], fill=GOLD)

    # Seconds LED footprints: gold pads the clock lights up
    for i in range(60):
        a = i * math.pi / 30
        x, y = CX + LED_R * math.sin(a), CY - LED_R * math.cos(a)
        r = 4 if i % 5 == 0 else 2
        d.ellipse([x - r - 1, y - r - 1, x + r + 1, y + r + 1], fill=GOLD_DARK)
        d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD)

    # Silkscreen text (Aileron, public domain, bundled with Pillow)
    f_title = ImageFont.load_default(15)
    f_small = ImageFont.load_default(11)
    d.text((CX, 41), "RADAR 360", font=f_title, fill=SILK, anchor="mm")
    d.text((CX, 324), "FLIP REV A", font=f_small, fill=SILK, anchor="mm")

    # Flip cards with a drop shadow; top half a little lighter than the bottom
    for x0, y0, x1, y1 in card_boxes():
        d.rounded_rectangle([x0 + 3, y0 + 4, x1 + 3, y1 + 4], CARD_RADIUS, fill=CARD_SHADOW)
        d.rounded_rectangle([x0, y0, x1, y1], CARD_RADIUS, fill=CARD_BOT)
        mid = (y0 + y1) // 2
        top = Image.new("L", img.size, 0)
        ImageDraw.Draw(top).rounded_rectangle([x0, y0, x1, y1], CARD_RADIUS, fill=255)
        ImageDraw.Draw(top).rectangle([0, mid, SIZE, SIZE], fill=0)
        img.paste(Image.new("RGB", img.size, CARD_TOP), (0, 0), top)
        # hinges at both sides of the split
        d.rectangle([x0 - 2, mid - 6, x0 + 2, mid + 6], fill=HINGE)
        d.rectangle([x1 - 2, mid - 6, x1 + 2, mid + 6], fill=HINGE)

    img.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
