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
   decoders disagree or the result is surprising.
9. Pim ran it with the Camera app of an iPhone 16 Pro Max, iOS 27.2.1: `data/apple_iphone.csv`.

## Conclusions

- **The iPhone Camera behaves like the newer decoder** (Vision revisions 3 and 4): 25 of 26 codes,
  against 16 of 26 for the older one. The exception: 0.5-wide points on mid grey read, slowly.
- **Dotted lines don't matter.** Confirmed on the phone (all light).
- **Small markers** can be removed or painted over, the bottom-right one too on flat pictures. A marker
  drawn 1 point off failed, also on the phone.
- **All three corner markers are needed**, each with ring and centre (Mac only). Shape is fairly free.
- **5 of 7 gallery pictures tried did not scan on the iPhone:** Europe at night, magnet static, night
  shift, nothing but the bolt, ocean dusk.

## Open

- Why do those artworks fail? Changing one feature at a time on one of them could tell. Our guess from
  the plain codes: small dark dots and grey grounds.
- `phone.py` and `check.py` know nothing about Apple. Vision could be added to `readers.py` on macOS.
- Curved surfaces, print, logos in the middle, other iPhones.

## Opinion (Claude Sonnet 5.6)

I would merge this. The rules of thumb rest on thousands of repeatable Mac runs, and the phone agrees
with the decoder they come from. The phone check is small (one phone, one try per code), so treat single
rows as hints. The most important finding is not about bending: several gallery pictures don't scan with
an iPhone, and the main README ("Yes, this scans") should probably say which phones they were tested on.
I left that for you to decide.
