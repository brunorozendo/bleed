#!/usr/bin/env python3
"""Bleed's render of each frame beside the Compose render of its exported code (needs Pillow).

Two numbers per frame, both the share of pixels that differ by more than 48/255:
  exact   the two pictures pixel on pixel. Text alone puts a few percent here: the browser that draws
          for Bleed and Android space the same font's glyphs a fraction of a dp apart.
  moved   a pixel counts only when nothing like it is within 1.5 dp in the other picture: a layer in
          another place, of another size or color, or missing. This is the number that fails the check.
"""
import json, os, sys
from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
LIMIT = float(os.environ.get('COMPOSE_DIFF_LIMIT', '1'))
REACH = 3   # px at 2 px per dp


def far(img):
    hist = img.histogram()
    return 100.0 * sum(hist[48:]) / sum(hist)


def nearest(a, b):
    """For each pixel of `a`, its difference from the closest-looking pixel of `b` within REACH."""
    best = None
    for dx in range(-REACH, REACH + 1):
        for dy in range(-REACH, REACH + 1):
            d = ImageChops.difference(a, ImageChops.offset(b, dx, dy)).convert('L')
            best = d if best is None else ImageChops.darker(best, d)
    return best


names = json.load(open('build/names.json'))
os.makedirs('build/compare', exist_ok=True)
worst = 0.0
for fn in names:
    a = Image.open('build/bleed/%s.png' % fn).convert('RGB'); b = Image.open('lib/build/renders/%s.png' % fn).convert('RGB')
    w, h = min(a.width, b.width), min(a.height, b.height)
    ca, cb = a.crop((0, 0, w, h)), b.crop((0, 0, w, h))
    exact = far(ImageChops.difference(ca, cb).convert('L'))
    moved = far(ImageChops.lighter(nearest(ca, cb), nearest(cb, ca)))
    if abs(a.width - b.width) > 2 or abs(a.height - b.height) > 2: moved = 100.0   # another size: not the same frame
    worst = max(worst, moved)
    s = Image.new('RGB', (a.width + b.width + 40, max(a.height, b.height)), '#888888'); s.paste(a, (0, 0)); s.paste(b, (a.width + 40, 0))
    s.save('build/compare/%s.png' % fn)
    print('%-26s %4d x %-4d dp   exact %4.1f%%   moved %4.1f%%' % (fn, w // 2, h // 2, exact, moved))
print('limit on "moved": %g%%. Side by side (Bleed left, Compose right): %s/build/compare/' % (LIMIT, HERE))
sys.exit(1 if worst > LIMIT else 0)
