#!/usr/bin/env python3
"""List the glyphs of a (variable) font whose outlines overlap.

Overlaps are invisible in filled text, but show up as stray lines as soon as
the text is stroked or outlined (-webkit-text-stroke, design apps, 3D, CNC).

For every glyph, at a grid of locations across the design space, this measures
how much of the outline runs *inside* the ink. A clean glyph scores 0.

    pip install fonttools shapely numpy
    python scripts/check_overlaps.py "fonts/variable/BricolageGrotesque[opsz,wdth,wght].ttf"

Exits with status 1 if any glyph overlaps, so it can be used in CI.
"""
import argparse
import itertools
import sys
from multiprocessing import Pool

import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely.geometry import LineString, MultiLineString
from shapely.ops import polygonize, unary_union

STEPS = 10  # line segments per curve


class FlattenPen(BasePen):
    """Collect contours as closed polylines."""

    def __init__(self, glyphset):
        super().__init__(glyphset)
        self.contours = []

    def _moveTo(self, p):
        self.contours.append([p])

    def _lineTo(self, p):
        self.contours[-1].append(p)

    def _curveToOne(self, a, b, c):
        p = self._getCurrentPoint()
        for i in range(1, STEPS + 1):
            t = i / STEPS
            u = 1 - t
            self.contours[-1].append(tuple(
                u**3 * p[k] + 3 * u * u * t * a[k] + 3 * u * t * t * b[k] + t**3 * c[k]
                for k in (0, 1)))

    def _closePath(self):
        c = self.contours[-1]
        if c[0] != c[-1]:
            c.append(c[0])

    _endPath = _closePath


def winding(contours, x, y):
    total = 0
    for c in contours:
        a = np.asarray(c)
        x0, y0 = a[:-1].T
        x1, y1 = a[1:].T
        cross = (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)
        total += int(((y0 <= y) & (y1 > y) & (cross > 0)).sum())
        total -= int(((y0 > y) & (y1 <= y) & (cross < 0)).sum())
    return total


def hidden_outline(contours):
    """Length of outline, in font units, that is not on the edge of the ink."""
    contours = [c for c in contours if len(c) > 2]
    if not contours:
        return 0.0
    lines = [LineString(c) for c in contours]
    faces = []
    for face in polygonize(unary_union(MultiLineString(lines))):
        p = face.representative_point()
        if winding(contours, p.x, p.y):
            faces.append(face)
    return sum(l.length for l in lines) - unary_union(faces).length


def measure(job):
    path, location = job
    font = TTFont(path)
    glyphset = font.getGlyphSet(location=location)
    skip = unused_glyphs(font, location)
    result = {}
    for name in font.getGlyphOrder():
        if name in skip:
            continue
        pen = FlattenPen(glyphset)
        glyphset[name].draw(pen)
        result[name] = hidden_outline(pen.contours)
    return result


def unused_glyphs(font, location):
    """Glyphs that feature variations (rvrn/rclt) swap in or out at this location."""
    gsub = font["GSUB"].table if "GSUB" in font else None
    variations = getattr(gsub, "FeatureVariations", None)
    if not variations:
        return set()
    axes = font["fvar"].axes
    active, inactive = {}, {}
    matched = False
    for record in variations.FeatureVariationRecord:
        ok = True
        for cond in record.ConditionSet.ConditionTable:
            axis = axes[cond.AxisIndex]
            v = location.get(axis.axisTag, axis.defaultValue) - axis.defaultValue
            span = (axis.maxValue - axis.defaultValue if v > 0
                    else axis.defaultValue - axis.minValue)
            v = v / span if span else 0
            ok &= cond.FilterRangeMinValue <= v <= cond.FilterRangeMaxValue
        for sub in record.FeatureTableSubstitution.SubstitutionRecord:
            for i in sub.Feature.LookupListIndex:
                for st in gsub.LookupList.Lookup[i].SubTable:
                    st = getattr(st, "ExtSubTable", st)
                    if hasattr(st, "mapping"):
                        (active if ok and not matched else inactive).update(st.mapping)
        matched |= ok
    return set(active) | (set(inactive.values()) - set(active.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("font")
    parser.add_argument("--steps", type=int, default=3, help="grid positions per axis (default 3)")
    parser.add_argument("--tolerance", type=float, default=1.0, help="font units to ignore (default 1)")
    args = parser.parse_args()

    axes = TTFont(args.font)["fvar"].axes if "fvar" in TTFont(args.font) else []
    grid = [dict(zip([a.axisTag for a in axes], values)) for values in itertools.product(
        *(np.linspace(a.minValue, a.maxValue, args.steps).tolist() for a in axes))]
    with Pool() as pool:
        results = pool.map(measure, [(args.font, loc) for loc in grid], chunksize=1)

    worst = {}
    for loc, result in zip(grid, results):
        for name, value in result.items():
            if value > args.tolerance and value > worst.get(name, (0,))[0]:
                worst[name] = (value, loc)
    for name, (value, loc) in sorted(worst.items(), key=lambda kv: -kv[1][0]):
        where = ", ".join(f"{k}={v:g}" for k, v in loc.items())
        print(f"{name}: {value:.0f} units of hidden outline" + (f" at {where}" if where else ""))
    print(f"{len(worst)} overlapping glyphs, {len(grid)} locations checked")
    sys.exit(bool(worst))


if __name__ == "__main__":
    main()
