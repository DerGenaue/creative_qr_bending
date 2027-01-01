# What you can bend for Apple's scanners

**The iPhone Camera app behaves like Apple's newer detector.** When in doubt, go by the "New decoder"
columns below.

Measured with Apple's detectors on picture files (macOS 26.6.2), then checked with the Camera app of an
iPhone 16 Pro Max (iOS 27.2.1) on 26 of the codes. For what each part of a code is, see
[the elements of a QR code](elements.md). All sizes are in points.

## Two decoders

| Here called | Vision revisions and APIs that behaved that way | iPhone agreed on |
|---|---|---|
| **Old** | `VNDetectBarcodesRequest` revisions 1 and 2, Core Image `CIDetector` | 16 of 26 |
| **New** | `VNDetectBarcodesRequest` revisions 3 and 4 (4 is the default) | 25 of 26 |

"Agreed" means the phone read a code that the detector read in half of its views or more, and didn't
read one that the detector read in fewer. The one exception to New: small dots on mid grey, which the
phone read slowly.

We infer two decoders from behaviour: revisions 3 and 4 gave identical results on all 9,802 pictures,
revisions 1, 2 and Core Image differed on one.

- **New** forgives more: low contrast, corner marker proportions, turned or odd shapes.
- **Old** forgives small dots and points on a grey ground, and reads far more of our artworks. Apps that
  still use it may exist.

## iPhone check

One try per code, from a monitor, in random order.

<!-- iphone -->
| Code | Grid | iPhone | Old decoder | New decoder |
|---|---|---|---|---|
| magnet_iron_filings_static | artwork | ❌ no | 11/13 | 0/13 |
| windscreen_wiper | artwork | ✅ at once | 5/13 | 9/13 |
| all light | 97 | ✅ at once | 19/26 | 20/26 |
| gap in ring facing next marker | 45 | ❌ no | 0/26 | 0/26 |
| nothing_but_the_bolt | artwork | ❌ no | 9/13 | 0/13 |
| plain code | 97 | ✅ at once | 19/26 | 20/26 |
| 0.5 wide on mid grey | 97 | ✅ takes a while | 16/26 | 4/26 |
| liquid | artwork | ✅ at once | 12/13 | 12/13 |
| ocean_dusk | artwork | ❌ no | 10/13 | 0/13 |
| moved diagonally by 1 | 45 | ❌ no | 0/26 | 0/26 |
| round | 45 | ✅ at once | 24/26 | 24/26 |
| 0 points | 45 | ✅ at once | 24/26 | 24/26 |
| 25% dark | 45 | ❌ no | 2/26 | 1/26 |
| plain code | 45 | ✅ at once | 24/26 | 24/26 |
| heart centre | 69 | ✅ at once | 12/26 | 19/26 |
| night_shift_truck | artwork | ❌ no | 8/13 | 0/13 |
| turned 15 degrees | 45 | ✅ at once | 15/26 | 20/26 |
| noise | 97 | ✅ at once | 18/26 | 20/26 |
| europe_at_night | artwork | ❌ no | 7/13 | 0/13 |
| blank | 97 | ✅ at once | 19/26 | 20/26 |
| moved diagonally by 1 | 45 | ❌ no | 4/26 | 3/26 |
| contrast 1.25:1 | 45 | ✅ at once | 6/26 | 24/26 |
| ring 0.5 thick, centre 3 | 45 | ✅ at once | 4/26 | 18/26 |
| unreadable on purpose | 45 | ❌ no | 0/26 | 0/26 |
| inverted | 45 | ✅ at once | 22/26 | 23/26 |
| dark points as dots 0.3 | 69 | ❌ no | 14/26 | 4/26 |
<!-- end -->

The last two columns are Mac views read. **Five of the seven artworks tried did not scan:** Europe at
night, magnet (static), night shift, nothing but the bolt and ocean dusk. Windscreen wiper and liquid did.

## Rules of thumb (safe for both)

| Part | What you can do |
|---|---|
| **Corner markers** | All three must be there, each with a ring **and** a centre. Round, soft, leaf, octagon, mixed, dotted rings: free. Each marker may differ. |
| Proportions | Whole marker 6.6 to 7.2 wide, ring 0.7 to 1.3 thick, centre 2.6 to 3.4 wide. |
| Gap in the ring | At a corner: fine. Facing the next marker: fails. |
| Strip around them | A little dirt (10%) is fine, a quarter dark fails. |
| **Dotted lines** | Free. Random, solid, blank or out of step made no difference. |
| **Small markers, not bottom right** | Free: blank, noise, round, ring only, dot only. But don't draw one **1 point off** its place: on a 45 × 45 code that failed every time. |
| **Small marker, bottom right** | Also free to remove here (flat pictures, tilt up to 30°). Don't move it by 1 point or more: a wrong marker is worse than none. |
| **Quiet zone** | 1 point is enough. None at all on a dark page: risky. |
| **Format information** | One copy may be destroyed. Not both. |
| **Size information** | One copy may be destroyed. Not both, and they must not state a wrong size. |
| **Points** | Keep them 0.8 wide or more, and within 0.15 of their place. |
| **Contrast** | 3:1 or more is safe for both. The iPhone also read 1.25:1 here. |
| **Inverted, mirrored** | Read, by both. |

![Corner marker examples](images/apple-corners.png)

![Dotted lines and small marker examples](images/apple-small-markers.png)

## All results

The share of reads **compared with a plain code** in the same 78 views. ✅ 90% or more, ⚠️ 30 to 89%,
❌ below 30%.

### Corner markers
<!-- corner markers -->
| Change | Old decoder | New decoder |
|---|---|---|
| round | ✅ 98% | ✅ 98% |
| soft corners | ✅ 97% | ✅ 100% |
| leaf | ✅ 98% | ✅ 100% |
| octagon | ✅ 100% | ✅ 98% |
| diamond | ⚠️ 89% | ✅ 97% |
| hexagon | ⚠️ 66% | ⚠️ 79% |
| turned 15 degrees | ⚠️ 34% | ⚠️ 64% |
| star | ❌ 8% | ❌ 8% |
| flower | ❌ 0% | ❌ 3% |
| three different shapes | ✅ 95% | ✅ 97% |
| square ring, round centre | ✅ 91% | ✅ 94% |
| round ring, square centre | ⚠️ 88% | ✅ 91% |
| heart centre | ⚠️ 60% | ⚠️ 82% |
| star centre | ❌ 12% | ❌ 23% |
| hole in the centre | ❌ 0% | ❌ 2% |
| ring of 16 dots (round) | ✅ 100% | ✅ 98% |
| ring of 24 dots (square) | ⚠️ 86% | ✅ 91% |
| gap in ring facing next marker | ❌ 3% | ❌ 2% |
| gap in ring at a corner | ⚠️ 88% | ✅ 91% |
| whole marker 6.8 wide | ✅ 100% | ✅ 100% |
| whole marker 6.6 wide | ✅ 97% | ✅ 100% |
| whole marker 6.3 wide | ⚠️ 51% | ⚠️ 70% |
| whole marker 5.9 wide | ⚠️ 31% | ⚠️ 61% |
| whole marker 7.2 wide | ✅ 91% | ✅ 97% |
| whole marker 7.4 wide | ⚠️ 75% | ⚠️ 89% |
| whole marker 7.7 wide | ❌ 11% | ❌ 24% |
| whole marker 8.2 wide | ❌ 20% | ⚠️ 42% |
| centre 2.6 wide | ✅ 98% | ✅ 100% |
| centre 2.2 wide | ❌ 14% | ⚠️ 32% |
| centre 1.8 wide | ❌ 0% | ❌ 0% |
| centre 3.4 wide | ✅ 97% | ✅ 100% |
| centre 3.8 wide | ⚠️ 83% | ⚠️ 89% |
| centre 4.2 wide | ❌ 3% | ❌ 3% |
| ring 0.3 thick, centre 3 | ❌ 3% | ❌ 8% |
| ring 0.5 thick, centre 3 | ⚠️ 37% | ⚠️ 74% |
| ring 0.7 thick, centre 3 | ✅ 98% | ✅ 98% |
| ring 1.3 thick, centre 3 | ✅ 97% | ✅ 97% |
| ring 1.6 thick, centre 3 | ❌ 8% | ❌ 2% |
| centre only, no ring | ❌ 0% | ❌ 0% |
| ring only, no centre | ❌ 0% | ❌ 0% |
| solid dark square | ❌ 0% | ❌ 0% |
| top left marker missing | ❌ 0% | ❌ 0% |
| top left marker has no ring | ❌ 0% | ❌ 0% |
| only top left marker round | ✅ 94% | ✅ 92% |
| top right marker missing | ❌ 0% | ❌ 0% |
| top right marker has no ring | ❌ 0% | ❌ 0% |
| only top right marker round | ✅ 97% | ✅ 100% |
| bottom left marker missing | ❌ 0% | ❌ 0% |
| bottom left marker has no ring | ❌ 0% | ❌ 0% |
| only bottom left marker round | ⚠️ 89% | ✅ 100% |
<!-- end -->

### Strip around the corner markers
<!-- strip around corner markers -->
| Change | Old decoder | New decoder |
|---|---|---|
| 10% dark | ✅ 97% | ✅ 100% |
| 25% dark | ❌ 3% | ❌ 9% |
| 50% dark | ❌ 5% | ❌ 6% |
| 100% dark | ❌ 0% | ❌ 0% |
<!-- end -->

### Dotted lines
<!-- dotted lines -->
| Change | Old decoder | New decoder |
|---|---|---|
| random | ✅ 100% | ✅ 100% |
| solid dark | ✅ 100% | ✅ 100% |
| all light | ✅ 97% | ✅ 100% |
| alternation shifted by one | ✅ 100% | ✅ 100% |
<!-- end -->

### Small markers, except bottom right
<!-- small markers, except bottom right -->
| Change | Old decoder | New decoder |
|---|---|---|
| blank | ✅ 98% | ✅ 100% |
| noise | ✅ 98% | ✅ 100% |
| round | ✅ 98% | ✅ 100% |
| ring-only | ✅ 98% | ✅ 100% |
| dot-only | ✅ 98% | ✅ 100% |
| moved diagonally by 0.5 | ✅ 95% | ✅ 97% |
| moved diagonally by 1 | ⚠️ 62% | ⚠️ 64% |
| moved diagonally by 2 | ✅ 98% | ✅ 98% |
| left out, filled with data | ✅ 98% | ✅ 100% |
| solid dark | ✅ 98% | ✅ 100% |
<!-- end -->

### Small marker, bottom right
<!-- small markers, bottom right -->
| Change | Old decoder | New decoder |
|---|---|---|
| blank | ✅ 100% | ✅ 100% |
| noise | ⚠️ 88% | ✅ 95% |
| round | ✅ 100% | ✅ 100% |
| ring-only | ⚠️ 77% | ⚠️ 88% |
| dot-only | ✅ 100% | ✅ 100% |
| moved diagonally by 0.5 | ✅ 97% | ✅ 100% |
| moved diagonally by 1 | ⚠️ 37% | ⚠️ 35% |
| moved diagonally by 2 | ❌ 2% | ❌ 5% |
| left out, filled with data | ✅ 100% | ✅ 100% |
<!-- end -->

### Small markers, all dots
<!-- small markers, all -->
| Change | Old decoder | New decoder |
|---|---|---|
| dot 0.8 wide | ⚠️ 88% | ✅ 98% |
| dot 0.6 wide | ⚠️ 71% | ⚠️ 86% |
| dot 0.4 wide | ⚠️ 60% | ⚠️ 67% |
| dot 1.25 wide | ✅ 100% | ✅ 100% |
| dot 1.6 wide | ✅ 97% | ✅ 98% |
| dot 2.2 wide | ⚠️ 66% | ⚠️ 67% |
<!-- end -->

### Quiet zone
<!-- quiet zone on a dark page -->
| Change | Old decoder | New decoder |
|---|---|---|
| 3 points | ✅ 100% | ✅ 100% |
| 2 points | ✅ 97% | ✅ 100% |
| 1 points | ✅ 98% | ✅ 100% |
| 0 points | ⚠️ 74% | ⚠️ 85% |
<!-- end -->

### Format information
<!-- format information -->
| Change | Old decoder | New decoder |
|---|---|---|
| first copy destroyed | ✅ 100% | ✅ 100% |
| second copy destroyed | ✅ 100% | ✅ 100% |
| both copies destroyed | ❌ 0% | ❌ 0% |
| 1 wrong points in both copies | ✅ 100% | ✅ 100% |
| 2 wrong points in both copies | ✅ 100% | ✅ 100% |
| 3 wrong points in both copies | ✅ 100% | ✅ 100% |
| one copy names another mask | ✅ 100% | ✅ 100% |
<!-- end -->

### Size information
<!-- size information -->
| Change | Old decoder | New decoder |
|---|---|---|
| one copy destroyed | ✅ 97% | ✅ 100% |
| both copies destroyed | ❌ 0% | ❌ 0% |
| both copies state a wrong size | ❌ 0% | ❌ 0% |
<!-- end -->

### Always-dark point
<!-- always-dark point -->
| Change | Old decoder | New decoder |
|---|---|---|
| light | ✅ 100% | ✅ 100% |
<!-- end -->

### Damaged bytes
<!-- damaged bytes -->
| Change | Old decoder | New decoder |
|---|---|---|
| 3 wrong bytes in every block (limit 10) | ✅ 100% | ✅ 100% |
| 6 wrong bytes in every block (limit 10) | ✅ 100% | ✅ 100% |
| 8 wrong bytes in every block (limit 10) | ✅ 100% | ✅ 100% |
| 10 wrong bytes in every block (limit 10) | ✅ 98% | ✅ 98% |
<!-- end -->

### Points
<!-- points -->
| Change | Old decoder | New decoder |
|---|---|---|
| dark points as dots 0.8 | ✅ 97% | ✅ 97% |
| dark points as dots 0.6 | ⚠️ 85% | ⚠️ 59% |
| dark points as dots 0.45 | ⚠️ 71% | ⚠️ 36% |
| dark points as dots 0.3 | ⚠️ 49% | ❌ 18% |
| light points as dots 0.8 | ⚠️ 88% | ✅ 97% |
| light points as dots 0.6 | ⚠️ 80% | ⚠️ 80% |
| light points as dots 0.45 | ⚠️ 62% | ⚠️ 58% |
| light points as dots 0.3 | ⚠️ 46% | ❌ 27% |
| dots 0.8 wide, off centre by 0.15 | ✅ 91% | ✅ 95% |
| dots 0.8 wide, off centre by 0.25 | ⚠️ 63% | ⚠️ 70% |
| dots 0.8 wide, off centre by 0.35 | ❌ 11% | ❌ 15% |
| 0.5 wide on mid grey | ✅ 92% | ⚠️ 52% |
<!-- end -->

### Colour and contrast
<!-- colour -->
| Change | Old decoder | New decoder |
|---|---|---|
| contrast 3:1 | ✅ 98% | ✅ 100% |
| contrast 2:1 | ⚠️ 74% | ✅ 100% |
| contrast 1.5:1 | ❌ 18% | ✅ 92% |
| contrast 1.25:1 | ❌ 15% | ⚠️ 80% |
| red on green of equal brightness | ❌ 25% | ⚠️ 36% |
<!-- end -->

### Whole code
<!-- whole code -->
| Change | Old decoder | New decoder |
|---|---|---|
| inverted | ⚠️ 89% | ✅ 100% |
| mirror image | ✅ 100% | ✅ 100% |
<!-- end -->

## Our artworks

Views read, out of 13 each (3 clean sizes, turned, tilted, blurred, 6 simulated photos).

<!-- artworks -->
| Artwork | Old decoder | New decoder |
|---|---|---|
| circuit | 11 of 13 | 10 of 13 |
| europe_at_night | 7 of 13 | 0 of 13 |
| first_snow_at_the_shared_depot | 8 of 13 | 4 of 13 |
| liquid | 12 of 13 | 12 of 13 |
| magnet_iron_filings_static | 11 of 13 | 0 of 13 |
| magnet_iron_filings_thick_lines | 6 of 13 | 8 of 13 |
| moonlit_pass_mountains | 7 of 13 | 7 of 13 |
| newspaper | 9 of 13 | 0 of 13 |
| night_shift_truck | 8 of 13 | 0 of 13 |
| nothing_but_the_bolt | 9 of 13 | 0 of 13 |
| ocean_dusk | 10 of 13 | 0 of 13 |
| raked_sand | 4 of 13 | 2 of 13 |
| ripple_water | 11 of 13 | 6 of 13 |
| they_didnt_hear_it_coming_sheep | 9 of 13 | 3 of 13 |
| windscreen_wiper | 5 of 13 | 9 of 13 |
| newspaper example | 8 of 13 | 0 of 13 |
<!-- end -->

## How far to trust this

- **One iPhone, one screen, one try per code.** Most of the tables are macOS libraries on picture files.
  Other iPhones and iOS versions may differ.
- **The photos are simulated** with [`sim.py`](../creative_qr_bending/sim.py), which was fitted to a Sony
  phone. It has only 3 hand positions per size.
- **One change at a time.** A real picture has many small weaknesses, and they add up.
- **Not tested:** curved surfaces (where the small markers should matter most), print, glare, logos in
  the middle, grids under 45 or over 97, other levels than L, animation, distance and focus.
- Scores are small samples. Read a difference under about 10% as noise.

## Run it yourself

Needs a Mac with the Swift command line tools, Node.js and `pip install .`. Takes about 8 minutes.

```sh
python apple_test/run.py                # writes data/apple_mac*.csv
python apple_test/summary.py --write    # updates the tables above
python apple_test/figures.py            # the example pictures
python apple_test/page.py               # iphone.html: open it, scan with a phone, save the CSV
```

If Swift complains that the SDK is not supported, point `SDKROOT` at an older one in
`/Library/Developer/CommandLineTools/SDKs/`.
