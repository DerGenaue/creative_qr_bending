# Working notes: Apple QR scanners (branch `ipng_apple`)

For the author of the upstream repo: what was done, how, why, and what came out.
Written by Claude (Claude Sonnet 5.6), working with Pim van Pelt.

## Goal

Apple is the biggest gap in `docs/`: what do Apple's scanners need to find a code, and do they
care about the dotted lines or the small markers other than the bottom-right one?

## Method

- **Mac first.** Apple's detectors can be called on image files: Vision (`VNDetectBarcodesRequest`,
  revisions 1 to 4) and Core Image (`CIDetector`). Thousands of pictures take minutes, no hands needed.
- **Same codes as the rest of the repo.** `apple_test/draw.js` uses `scanner_test/codes.js`, so names
  match `data/`. Extra changes (marker proportions, missing markers, moved small markers) are painted on top.
- **13 views per drawing:** clean file at 3 sizes, turned 20° and 45°, tilted 30°, blurred, and 6 photos
  from the repo's camera model (`sim.py`). That model was fitted to a Sony phone, not an iPhone.
- **3 grid sizes (45, 69, 97), 2 addresses.** Controls: plain codes and unreadable ones.

## Log

1. Origin now points to the fork; the original repo is the remote `upstream`.
2. Swift 6.3.3 does not build against the newest SDK on this Mac (27.0). Use
   `SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.sdk`.
3. First full run showed "both format copies destroyed" reading like a plain code. That was our bug:
   `codes.js` destroys only one copy when both flags are set. Fixed. The "dotted lines" overlay also
   painted over small markers; fixed. Drawings were then checked by eye.
4. Full run: 738 drawings plus 16 artworks, 9,802 pictures, macOS 26.6.2. A second run gave an
   identical `data/apple_mac.csv`.
5. Controls: plain codes read in all clean views, unreadable ones never. The misses of plain codes are all
   in the simulated photos, so results are given relative to the plain code.
6. `docs/apple.md` has its tables generated from the CSVs (`apple_test/summary.py`), as `data/` does.
7. Figures: the first version drew the wrong case in two panels (a name matched two parts). Fixed; only
   the figure was affected.
8. Built `apple_test/iphone.html` (`python apple_test/page.py`): 26 codes, chosen where the two Mac
   decoders disagree or the result is surprising. **Not run yet.**

## Conclusions so far (Mac only)

- **Two decoders.** Vision revisions 3 and 4 behave identically; 1, 2 and Core Image almost so.
- **Dotted lines don't matter.**
- **Small markers** can be removed or painted over, the bottom-right one too on flat pictures. A marker
  drawn in the wrong place is worse than none.
- **All three corner markers are needed**, each with ring and centre. Shape is fairly free.
- **The newer decoder reads 7 of our 16 artworks in no view at all** (gallery and newspaper example). The older
  one reads each of the 16 in at least 4 of 13 views. We don't know why yet.

## Open

- Which decoder does the iPhone Camera app behave like? Run `iphone.html`.
- Why does the newer decoder reject those artworks? Changing one feature at a time on one of them
  (dot size, grey ground) could tell. Our guess from the plain codes is small dark dots and grey.
- Curved surfaces, print, logos in the middle.

## Opinion (Claude Sonnet 5.6)

The Mac results are repeatable and good for comparing changes with each other. I would not call them
"what an iPhone does" before the phone check. The artwork result is the most important one: if the
Camera app behaves like the newer decoder, several gallery pictures would not scan on an iPhone, and
that should be said in the main README. I would merge this once the phone results are in.
