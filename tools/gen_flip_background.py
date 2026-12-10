#!/usr/bin/env python3
"""Generate the PCB background for the Flip clock face.

Draws a green circuit board (traces, vias, SMD parts, silkscreen) with the
two empty flip cards on top, and writes it to dist/radar360-clock/flip-pcb.png.
The clock draws this image as one block and then only adds the digits, the
card split lines, the seconds LEDs, the date and AM/PM. Everything else is
baked in, which keeps each redraw fast.

Routing rules: traces run in 45-degree steps, never cross or touch other
copper (an occupancy map keeps a clearance around everything placed), and
every trace ends in a via or a part pad. Parts are kept only if both their
pads connect.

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
STEP = 3          # routing grid in px
TRACE_W = 3       # copper width
CLEAR = 5         # copper-to-copper gap
VIA_R = 4         # via pad radius

# Occupancy map: everything placed so far, grown by the clearance. A new
# trace or via may only go where this is still 0, so nothing touches or
# crosses.
occ = occ_d = occ_px = None


def set_occ(image):
    global occ, occ_d, occ_px
    occ, occ_d, occ_px = image, ImageDraw.Draw(image), image.load()


set_occ(Image.new("L", (SIZE, SIZE), 0))


def clear_at(x, y, r):
    """True if a round copper shape of radius r at (x, y) fits."""
    if not free(x, y):
        return False
    for ox, oy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r),
                   (r * .7, r * .7), (-r * .7, r * .7), (r * .7, -r * .7), (-r * .7, -r * .7)):
        px, py = round(x + ox), round(y + oy)
        if not (0 <= px < SIZE and 0 <= py < SIZE) or occ_px[px, py]:
            return False
    return True


def away_from_own(pt, path, dist, skip):
    """True if pt keeps dist from the trace's own earlier points."""
    return all(math.dist(pt, q) >= dist for q in path[:-skip] if path)


def route(start, d):
    """Route from start in 45-degree steps until blocked or done, then back
    up until a via fits at the end. Returns the points, or None."""
    path = [start]
    x, y = start
    seg = rng.randint(5, 14)
    for _ in range(rng.randint(15, 70)):
        order = [d] if seg > 0 else []
        order += [(d + t) % 8 for t in rng.sample((1, -1), 2) + rng.sample((2, -2), 2)]
        for nd in order:
            nx, ny = x + DIRS[nd][0] * STEP, y + DIRS[nd][1] * STEP
            if clear_at(nx, ny, TRACE_W / 2 + 1) and away_from_own((nx, ny), path, TRACE_W + CLEAR, 4):
                if nd != d:
                    seg = rng.randint(5, 14)
                d, x, y = nd, nx, ny
                path.append((x, y))
                seg -= 1
                break
        else:
            break
    # back up until the end has room for a via
    while len(path) > 6:
        end = path[-1]
        if clear_at(*end, VIA_R + 1) and away_from_own(end, path, VIA_R + CLEAR + TRACE_W / 2, 5):
            return path
        path.pop()
    return None


def corners(path):
    """Keep only the points where the direction changes."""
    out = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            out.append(b)
    out.append(path[-1])
    return out


def main():
    img = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
    d = ImageDraw.Draw(img)

    # Board and edge
    d.ellipse([CX - 179, CY - 179, CX + 179, CY + 179], fill=EDGE)
    d.ellipse([CX - BOARD_R, CY - BOARD_R, CX + BOARD_R, CY + BOARD_R], fill=MASK)

    traces, vias = [], []

    # Keep copper clear of the seconds LED pads around the edge
    for i in range(60):
        ang = i * math.pi / 30
        lx, ly = CX + LED_R * math.sin(ang), CY - LED_R * math.cos(ang)
        r = (4 if i % 5 == 0 else 2) + 1 + CLEAR
        occ_d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=255)

    def accept(path, start_via):
        occ_d.line(path, fill=255, width=TRACE_W + 2 * CLEAR, joint="curve")
        ends = [path[-1]] + ([path[0]] if start_via else [])
        for vx, vy in ends:
            occ_d.ellipse([vx - VIA_R - CLEAR, vy - VIA_R - CLEAR, vx + VIA_R + CLEAR, vy + VIA_R + CLEAR], fill=255)
        return corners(path), ends

    # 1. SMD parts (0603-style, with silkscreen outlines). A part is kept only
    #    if both its pads can be routed to a via; otherwise it's dropped.
    parts = []
    for _ in range(3000):
        if len(parts) >= 12:
            break
        horiz = rng.random() < 0.5
        w, h = (14, 7) if horiz else (7, 14)
        x, y = rng.randrange(30, 330 - w), rng.randrange(30, 330 - h)
        box = (x - 3, y - 3, x + w + 3, y + h + 3)
        if not free_box(box) or not all(clear_at(px_, py_, 2) for px_, py_ in
                                        ((box[0], box[1]), (box[2], box[1]), (box[0], box[3]), (box[2], box[3]))):
            continue
        snapshot = occ.copy()
        occ_d.rectangle((box[0] - 2, box[1] - 2, box[2] + 2, box[3] + 2), fill=255)
        if horiz:
            pads = [((x, y + h // 2), (x - 12, y + h // 2), 4), ((x + w, y + h // 2), (x + w + 12, y + h // 2), 0)]
        else:
            pads = [((x + w // 2, y), (x + w // 2, y - 12), 6), ((x + w // 2, y + h), (x + w // 2, y + h + 12), 2)]
        done = []
        for pad, start, d0 in pads:
            path = route(start, d0) if clear_at(*start, TRACE_W / 2 + 1) else None
            if not path:
                break
            done.append(accept([pad] + path, False))
        if len(done) < 2:
            set_occ(snapshot)
            continue
        parts.append((x, y, w, h, horiz))
        KEEPOUT.append(box)
        for pts, ends in done:
            traces.append(pts)
            vias += ends

    # 2. Loose traces from via to via
    for _ in range(400):
        start = (rng.randrange(30, 330, STEP), rng.randrange(30, 330, STEP))
        if not clear_at(*start, VIA_R + 1):
            continue
        path = route(start, rng.randrange(8))
        if path and math.dist(path[0], path[-1]) >= 24:
            pts, ends = accept(path, True)
            traces.append(pts)
            vias += ends

    for pts in traces:
        d.line(pts, fill=TRACE_EDGE, width=TRACE_W + 2, joint="curve")
        d.line(pts, fill=TRACE, width=TRACE_W, joint="curve")

    for vx, vy in vias:
        d.ellipse([vx - VIA_R, vy - VIA_R, vx + VIA_R, vy + VIA_R], fill=GOLD)
        d.ellipse([vx - 1, vy - 1, vx + 1, vy + 1], fill=HOLE)

    for x, y, w, h, horiz in parts:
        d.rectangle((x - 3, y - 3, x + w + 3, y + h + 3), outline=SILK)
        if horiz:
            d.rectangle([x, y, x + 4, y + h], fill=GOLD)
            d.rectangle([x + w - 4, y, x + w, y + h], fill=GOLD)
        else:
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
