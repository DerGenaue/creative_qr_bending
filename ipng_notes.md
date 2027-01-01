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
