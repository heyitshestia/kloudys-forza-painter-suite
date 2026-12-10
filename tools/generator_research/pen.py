"""Deterministic CPU-only pen experiment. Pixel cells have centres at (x+.5,y+.5)."""

import heapq
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image


MAX_RADIUS = 9  # clearance in whole neighbours; actual nib radius is r + 0.5
FIXED_RADIUS = 2
SCALE = 4  # legacy JSON units per study pixel, including subpixel dab centres


@dataclass(frozen=True)
class Dab:
    x: int
    y: int
    r: int

    def footprint(self):
        x, y, r = self.x, self.y, self.r
        yy, xx = np.ogrid[-r:r+1, -r:r+1]
        return (slice(y-r, y+r+1), slice(x-r, x+r+1)), xx*xx + yy*yy <= (r+.5)**2

    def shape(self, rgb):
        r = (self.r+.5)*SCALE
        return geometry(8, [(self.x+.5)*SCALE, (self.y+.5)*SCALE, r, r, 0], rgb)


def geometry(kind, data, rgb):
    return {"type": kind, "data": [int(v) for v in data], "color": [*map(int, rgb), 255]}


def pen_field(image):
    quantized = Image.fromarray(image).quantize(colors=32, method=Image.Quantize.MEDIANCUT,
                                                dither=Image.Dither.NONE)
    labels = np.asarray(quantized)
    colours = np.asarray(quantized.getpalette(), dtype=np.uint8).reshape(-1, 3)
    # Repeated 8-neighbour erosion measures the largest entirely same-colour square.
    safe = np.ones(labels.shape, dtype=bool)
    clearance = np.zeros(labels.shape, dtype=np.uint8)
    for _ in range(MAX_RADIUS):
        inner = np.ones_like(labels[1:-1, 1:-1], dtype=bool)
        h, w = labels.shape
        for dy, dx in ((0,0), (0,1), (0,2), (1,0), (1,2), (2,0), (2,1), (2,2)):
            region = np.s_[dy:dy+h-2, dx:dx+w-2]
            inner &= safe[region] & (labels[region] == labels[1:-1, 1:-1])
        safe[:] = False
        safe[1:-1, 1:-1] = inner
        clearance += safe
    return labels, colours, clearance


def replay(field, vertices, *, variable=True):
    """Replay one pen-down then drags (pixel x, y, pressure). Contact lifts the pen.

    A new pen-down is required to pick up a different colour. Walk intervening
    pixels even when drag events are sparse. Pressure zero ends the stroke.
    """
    labels, _, clearance = field
    h, w = labels.shape
    if not vertices:
        raise ValueError("one pen-down is required")
    for x, y, pressure in vertices:
        if not (0 <= x < w and 0 <= y < h and 0 <= pressure <= 1):
            raise ValueError("pen event outside canvas or pressure range")
    x0, y0, p0 = vertices[0]
    ink = labels[y0, x0]
    dabs = []
    for event, (x1, y1, p1) in enumerate(vertices):
        steps = max(1, abs(x1-x0), abs(y1-y0))
        for i in range(0 if event == 0 else 1, steps+1):
            x = round(x0 + (x1-x0)*i/steps)
            y = round(y0 + (y1-y0)*i/steps)
            pressure = p0 + (p1-p0)*i/steps
            if pressure <= 0 or labels[y, x] != ink:
                return dabs
            room = int(clearance[y, x])
            if not variable and room < FIXED_RADIUS:
                return dabs
            r = min(room, round(pressure*MAX_RADIUS)) if variable else FIXED_RADIUS
            if dabs:
                last = dabs[-1]
                dist = math.hypot(last.x-x, last.y-y)
                if dist == 0 or (dist < max(1, min(last.r+.5, r+.5)) and i != steps):
                    continue
            dabs.append(Dab(x, y, r))
        x0, y0, p0 = x1, y1, p1
    return dabs


def rectangle_base(image, budget):
    """Best-first axis-aligned splits, prioritised by immediate RGB SSE reduction."""
    h, w = image.shape[:2]
    integral = np.pad(image.astype(np.int64), ((1,0),(1,0),(0,0))).cumsum(0).cumsum(1)
    leaves = {}
    heap = []

    def total(x0, y0, x1, y1):
        return integral[y1,x1]-integral[y0,x1]-integral[y1,x0]+integral[y0,x0]

    def add(box):
        x0, y0, x1, y1 = box
        full = total(*box)
        n = (x1-x0)*(y1-y0)
        leaves[box] = np.rint(full/n).astype(np.uint8)
        best = None
        for axis, lo, hi, across in ((0,x0,x1,y1-y0), (1,y0,y1,x1-x0)):
            splits = np.arange(lo+1, hi)
            if not splits.size:
                continue
            a = (splits-lo)*across
            sums = total(x0,y0,splits,y1) if axis == 0 else total(x0,y0,x1,splits)
            # Between-group variance; avoids subtracting two nearly equal SSEs.
            diff = sums/a[:,None] - (full-sums)/(n-a)[:,None]
            gains = np.sum(diff**2, axis=1)*a*(n-a)/n
            k = int(np.argmax(gains))
            choice = (-float(gains[k]), axis, int(splits[k]))
            if best is None or choice < best:
                best = choice
        if best and best[0] < 0:
            heapq.heappush(heap, (best[0], box, *best[1:]))

    add((0,0,w,h))
    while heap and len(leaves) < budget:
        _, box, axis, k = heapq.heappop(heap)
        del leaves[box]
        x0, y0, x1, y1 = box
        for child in (((x0,y0,k,y1),(k,y0,x1,y1)) if axis == 0 else
                      ((x0,y0,x1,k),(x0,k,x1,y1))):
            add(child)
    canvas = np.empty_like(image)
    shapes = []
    for (x0,y0,x1,y1), rgb in sorted(leaves.items()):
        canvas[y0:y1,x0:x1] = rgb
        shapes.append(geometry(2, [(x0+x1)*SCALE//2, (y0+y1)*SCALE//2,
                                   (x1-x0)*SCALE, (y1-y0)*SCALE, 0], rgb))
    return canvas, shapes


def error2(a, b):
    delta = a.astype(np.int32) - b
    return (delta*delta).sum(axis=-1, dtype=np.int32)


def generate(image, field, budget, mode):
    if budget < 1 or mode not in ("rectangles", "fixed", "variable"):
        raise ValueError("invalid budget or method")
    base = budget if mode == "rectangles" else max(1, budget*3//4)
    canvas, shapes = rectangle_base(image, base)
    strokes = []
    if mode == "rectangles":
        return canvas, shapes, strokes
    labels, palette, clearance = field
    variable = mode == "variable"
    gain = error2(canvas, image) - error2(palette[labels], image)
    weight = (clearance.astype(np.int32)+1) if variable else (clearance >= FIXED_RADIUS)
    h, w = labels.shape
    while len(shapes) < budget:
        priority = gain * weight
        y, x = map(int, np.unravel_index(priority.argmax(), priority.shape))
        if priority[y,x] <= 0:
            break
        ink = palette[labels[y,x]]
        # Choose a ray with positive residual on this side of the boundary.
        best = (-1, x, y)
        for dx, dy in ((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1)):
            score = 0
            for step in range(1, 33):
                xx, yy = x+step*dx, y+step*dy
                if not (0 <= xx < w and 0 <= yy < h and labels[yy,xx] == labels[y,x]):
                    break
                score += int(gain[yy,xx])
                if score > best[0]:
                    best = (score, xx, yy)
        path = [(x,y,1.), (best[1],best[2],1.)]
        accepted = []
        for dab in replay(field, path, variable=variable):
            sl, mask = dab.footprint()
            if gain[sl][mask].sum() <= 0:
                break
            canvas[sl][mask] = ink
            gain[sl][mask] = 0
            shapes.append(dab.shape(ink))
            accepted.append(dab.r)
            if len(shapes) == budget:
                break
        if accepted:
            strokes.append({"events": path, "radii": accepted, "ink": ink.tolist()})
        else:
            # Reject the seed, not its residual (neighbourhood scores still need it).
            weight[y,x] = 0
    return canvas, shapes, strokes
