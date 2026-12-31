# Overlap-free variable font

Fixes [#10](https://github.com/ateliertriay/bricolage/issues/10): stray lines inside letters when text is stroked or outlined.

![Shipped and overlap-free variable fonts, stroked in Chromium](overlap-removal.png)

210 of the 582 drawn glyphs had overlapping paths. They come down to 98 drawings; the rest inherit the fix through components. All 98 are now merged in `sources/BricolageGrotesque.glyphs`, compatibly across the 8 masters, so live variable text can be stroked.

## How each kind of glyph was handled

* **Most (73)**: the merged outline has the same structure in every master, so the paths are simply merged. Where a short edge is visible in some masters and buried in others, it collapses to zero length where buried. Those masters contain coincident nodes on purpose: please don't "tidy" them away.
* **Brace layers (24)**: where a slanted or curved crossing drifts between masters, intermediate layers keep it in place: `Ccedilla Ohorn Oslash a ae aogonek at e emptyset eogonek eth euro guarani hryvnia lari lira literSign manat oe ohorn oslash partialdiff sterling yen`.
* **Bracket layer (1)**: `ampersand`. Its upper loop is closed at 96pt and open at 12pt, so no single outline can be both. The masters hold the closed form, and a `]74]` layer holds the open form for optical sizes below 74. The loop already closed at opsz 69-77 depending on weight and width; now it closes at 74 everywhere.

`Aogonek Ccedilla Eogonek Iogonek Scedilla Uhorn` and similar glyphs, whose *components* overlapped each other, are now decomposed. Their inherited anchors are written out explicitly.

## What changes visually

Advance widths, kerning and mark positions do not change. Filled shapes match at the masters apart from rounding and the clean-ups below. In between, edges move by about 1 unit (of 1000) in a typical affected glyph, and about 4.5 at worst (`Oslash`). Very sharp inner corners, such as those in `Oslash`, can recede by up to about 10 units along their point.

Small deliberate clean-ups, worth a designer's eye:

* `yen`, `won`: the bars poked slightly through the far side of the light diagonals. They now stop inside the stroke.
* `Iogonek`, `iogonek` and similar: the ogonek stuck out up to 8 units past the stem. It is now flush.
* `ampersand`: the end of the loop moves by a few units close to opsz 74.

## Checking

    pip install fonttools shapely numpy
    python scripts/check_overlaps.py "fonts/variable/BricolageGrotesque[opsz,wdth,wght].ttf"

It lists overlapping glyphs and exits with an error if there are any, so it can run in CI.

## About the committed font files

The previous variable font was built before the last spacing tweaks to the source (`e0a00b3`, 18 July 2023: comma, period, question mark, fractions and others). The variable TTF and WOFF2 here keep that shipped spacing, so they are a drop-in replacement that does not reflow text. Running `make build` will pick up the newer spacing as well.

The source builds with current fontmake (3.12) and with the versions pinned in `requirements.txt` (fontmake 3.3.0). With the pinned versions, the `.notdef` box stops varying, because that older compiler mishandles it in fonts with brace layers. Current versions are not affected, and neither is the committed font.

## Font Bakery scores

Measured with the pinned toolchain and the CI's own command, on `make build` output before and after. Checks that need the network are left out of both.

* **Variable font**: the committed file scores the same as the previous one, and no check changes result.
* **Static fonts** (what the README badges measure): Universal goes from 81% to 76%, Outline Correctness from 40% to 38%, overall from 86% to 84%.

Almost all of that is one warning, `unreachable_glyphs`, in each of the 35 static fonts. A static font cannot switch `&` by optical size, so the builder keeps the form it needs as `&` and leaves the other one unused. It is harmless. Font Bakery's outline checks do not look for overlapping paths, so the fix itself earns no points.
