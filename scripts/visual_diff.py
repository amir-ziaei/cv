#!/usr/bin/env python3
"""Visual comparison of two PDFs, page by page.

Renders both PDFs and writes, for each page, a side-by-side image of the
reference, the new PDF and their difference (changed pixels in red). Prints
the share of changed pixels. Use it to review a layout change against the
last published CV:

  curl -sLo build/ref.pdf https://amir-ziaei.github.io/cv/Amir_Ziaei_CV.pdf
  mise run diff:visual build/ref.pdf

It never fails on a difference (every content edit changes pixels); it fails
only if the page count or page size differs, or with --max-changed.

Usage: visual_diff.py REFERENCE.pdf NEW.pdf [--out DIR] [--dpi N]
                      [--max-changed PERCENT]
"""

import argparse
import sys
from pathlib import Path

import pymupdf


def gray(page: pymupdf.Page, dpi: int) -> pymupdf.Pixmap:
  return page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)


def main() -> int:
  ap = argparse.ArgumentParser(
    description=__doc__,
    formatter_class=argparse.RawDescriptionHelpFormatter,
  )
  ap.add_argument("reference", type=Path)
  ap.add_argument("new", type=Path)
  ap.add_argument("--out", type=Path, default=Path("build/visual"))
  ap.add_argument("--dpi", type=int, default=110)
  ap.add_argument("--max-changed", type=float)
  args = ap.parse_args()

  ref, new = pymupdf.open(args.reference), pymupdf.open(args.new)
  if len(ref) != len(new):
    print(f"FAIL page count: reference {len(ref)}, new {len(new)}")
    return 1
  args.out.mkdir(parents=True, exist_ok=True)
  worst = 0.0
  for a, b in zip(ref, new, strict=True):
    n = a.number + 1
    # Engines round A4 differently (595.28 vs 595.276pt): allow 0.1pt.
    if any(abs(u - v) > 0.1 for u, v in zip(a.rect, b.rect, strict=True)):
      print(f"FAIL page {n} size: reference {a.rect}, new {b.rect}")
      return 1
    pa, pb = gray(a, args.dpi), gray(b, args.dpi)
    w, h = min(pa.width, pb.width), min(pa.height, pb.height)
    sa, sb = pa.samples, pb.samples
    # Side by side: reference | new | difference (white, red where changed).
    out = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 3 * w, h), False)
    out.set_rect(out.irect, (255, 255, 255))
    changed, rows = 0, []
    for y in range(h):
      for x in range(w):
        va, vb = sa[y * pa.width + x], sb[y * pb.width + x]
        out.set_pixel(x, y, (va, va, va))
        out.set_pixel(w + x, y, (vb, vb, vb))
        if abs(va - vb) > 32:
          changed += 1
          rows.append(y)
          out.set_pixel(2 * w + x, y, (220, 0, 0))
        elif va < 200:
          out.set_pixel(2 * w + x, y, (225, 225, 225))
    share = 100 * changed / (w * h)
    worst = max(worst, share)
    path = args.out / f"page-{n}-diff.png"
    out.save(path)
    where = (
      f", rows {100 * min(rows) / h:.0f}%-{100 * max(rows) / h:.0f}% "
      "of the page height"
      if rows
      else ""
    )
    print(f"page {n}: {share:.2f}% of pixels changed{where} -> {path}")
  if args.max_changed is not None and worst > args.max_changed:
    print(f"FAIL more than {args.max_changed}% of pixels changed")
    return 1
  return 0


if __name__ == "__main__":
  sys.exit(main())
