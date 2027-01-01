# The scan tests

Which changes to a QR code can scanners cope with, and which ones stop them? These are the raw results of our tests, one row per try or per picture, and the tables that matter most.

There are three kinds of test, and they don't prove the same thing:

- **Real phone** (`phone_live_*.csv`): a person pointed a phone at codes on a monitor. This is the closest to real use, but there are few tries.
- **Phone, still pictures** (`phone_still_pictures.csv`): Chrome's built-in reader on the same phone got 1,206 finished pictures. No camera was involved. Five open-source libraries read the same pictures.
- **Libraries only** (`libraries_*.csv`): open-source libraries on a computer read clean files and simulated photos. No phone was involved.

Everything was tested in December 2026. The phone was a Sony Xperia 1 VI with Android 16. A *point* is one square of the code grid. The other words are explained in [the elements of a QR code](../docs/elements.md).

**In short:**

<!-- in-short -->
- **No app on the real phone failed because of these alone:** round corner markers (22 reads), dark dots only 0.3 points wide (15), randomly drawn dotted lines (16), inverted codes (18).
- **The apps differ most** when the corner markers have gaps, holes or other proportions, when the bottom-right small marker is missing, and when a dark page has no quiet zone.
- **Chrome's reader is much weaker on our artworks.** Of 180 pictures of four artworks it read 1, zxing-cpp read 91. Only the sheep worked about equally well in both.
<!-- end -->

## Real phone: which change stops which app

Plain test codes, each with one or more changes, shown on a monitor. The rows follow the parts of a code, in the same order as in [the elements of a QR code](../docs/elements.md). "4 of 7" means read in 4 of 7 tries, empty means not tried. These changes were missed at least once:

<!-- live-missed -->
| Change | Quick settings scanner | Google Lens | Binary Eye | Sony camera app | QR Scanner (PFA) |
|---|---|---|---|---|---|
| corner markers hexagonal (6.06 wide one way) | 2 of 2 | 1 of 1 | 1 of 1 | 0 of 1 |  |
| corner markers flower-shaped (6 petals) | 0 of 1 | 0 of 1 | 1 of 1 | 0 of 1 |  |
| corner markers star-shaped (5 points) | 1 of 1 |  | 0 of 1 |  |  |
| corner markers turned by 15 degrees | 1 of 1 | 0 of 1 |  | 0 of 1 |  |
| corner marker width (normal 7) = 5.9 | 0 of 1 | 0 of 1 | 0 of 1 |  |  |
| corner marker width (normal 7) = 6.6 | 1 of 1 | 1 of 1 | 1 of 1 | 0 of 1 |  |
| corner marker width (normal 7) = 7.4 | 1 of 1 |  | 0 of 2 | 0 of 1 |  |
| corner marker width (normal 7) = 8.2 | 0 of 2 |  |  |  |  |
| corner marker centre width (normal 3) = 1.8 | 3 of 4 | 0 of 1 | 1 of 1 |  |  |
| round corner markers, centre 2 wide | 1 of 1 | 0 of 1 |  | 0 of 1 |  |
| corner marker centre a heart | 2 of 2 | 2 of 2 | 2 of 2 | 5 of 6 | 0 of 1 |
| corner marker centre a star | 3 of 3 | 2 of 2 | 0 of 2 | 0 of 2 |  |
| light hole in the corner marker centre (1 point) | 2 of 2 | 1 of 1 | 0 of 2 | 0 of 2 | 0 of 1 |
| corner marker ring of 12 dots | 1 of 1 | 1 of 1 |  | 0 of 1 |  |
| corner marker ring of 24 separate dots, square | 2 of 2 | 1 of 1 | 1 of 1 | 0 of 1 | 1 of 1 |
| gap in the corner marker ring at a corner (1.3 points) | 2 of 2 | 1 of 1 | 0 of 1 | 0 of 1 |  |
| gap in the corner marker ring facing the next marker (1 point) | 2 of 2 | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 1 |
| strip around the corner markers = a quarter dark |  | 1 of 1 | 0 of 2 | 0 of 3 |  |
| quiet zone on a dark page (normal 4) = 0 points | 4 of 4 | 4 of 4 | 0 of 2 | 0 of 5 | 0 of 2 |
| bottom-right small marker missing | 4 of 4 | 3 of 3 | 4 of 4 | 4 of 7 | 0 of 2 |
| small marker dot width (normal 1) = 0.4 | 2 of 2 | 2 of 2 | 2 of 2 | 1 of 4 | 0 of 1 |
| small marker dot width (normal 1) = 0.6 |  |  |  | 1 of 2 | 1 of 1 |
| small marker dot width (normal 1) = 1.6 |  |  |  | 0 of 1 |  |
| format information: top-left copy states another mask | 2 of 2 | 0 of 1 | 1 of 1 | 3 of 3 | 2 of 2 |
| size information: both copies destroyed | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 1 |  |
| size information: both copies state a wrong size | 0 of 1 |  | 0 of 1 |  |  |
| points 0.8 wide, pushed off centre = 0.35 points | 0 of 1 | 1 of 2 | 1 of 1 |  |  |
| contrast = 1.25:1 | 0 of 1 | 0 of 1 | 2 of 2 | 0 of 1 |  |
| contrast = 2:1 | 1 of 1 |  |  | 0 of 3 | 0 of 1 |
| red on green of equal brightness | 0 of 1 |  |  |  |  |
| code tilted back = 45 degrees |  |  |  | 0 of 2 |  |
| code tilted back = 55 degrees | 2 of 2 |  | 1 of 1 | 0 of 1 | 0 of 1 |
<!-- end -->

These changes were read in all five apps, and never missed on their own. The last column counts failed codes that had other changes as well:

<!-- live-read -->
| Change | Reads | Misses together with another change |
|---|---|---|
| corner markers round | 22 |  |
| corner markers round with square centre | 6 | 2 |
| corner markers square with round centre | 12 |  |
| corner markers with soft corners | 8 |  |
| corner markers leaf-shaped | 7 |  |
| corner markers octagonal | 7 |  |
| corner markers diamond-shaped | 7 |  |
| corner markers in three different shapes (round, leaf, octagon) | 12 |  |
| corner marker ring of 16 touching dots | 12 |  |
| quiet zone on a dark page (normal 4) = 1 point | 16 |  |
| small markers missing except bottom right | 17 |  |
| small markers solid dark except bottom right | 12 |  |
| dotted lines random | 16 | 2 |
| dotted lines solid dark | 12 |  |
| format information: other copy destroyed | 12 |  |
| format information: top-left copy destroyed | 15 | 1 |
| format information: wrong points in both copies = 3 | 12 |  |
| size information: one copy destroyed | 13 |  |
| always-dark point light | 12 |  |
| damaged bytes, share of what can be repaired = 100% | 16 |  |
| inverted | 18 | 3 |
| dark points as dots = 0.3 | 15 |  |
| light points as dots = 0.3 | 14 |  |
| points 0.5 wide on mid grey | 7 |  |
| points 0.8 wide, pushed off centre = 0.25 points | 7 |  |
| code turned 45 degrees | 13 |  |
| points per side (normal 45) = 125 | 8 |  |
| mirror image | 12 | 2 |
<!-- end -->

**How we counted.** Many codes had several changes at once. If such a code was read, that counts as a read for each of its changes. If it wasn't read, nobody knows which change was to blame, so the first table leaves that miss out. There were 13 such codes, and all of them are in the CSV.

**Why there is no score per app.** The test page chose each code from the answers before it, and preferred codes where the result was hard to predict. Each app therefore got different codes. An overall percentage would say more about that choice than about the app. Compare single rows, and treat "0 of 1" as a hint, not as a result.

**Checks.** Plain codes came up again and again in between, and the apps read every one of them. Some codes were damaged so badly that no scanner can read them. None of those was marked as read.

### How long a scan took

Only codes that were read:

<!-- live-times -->
| App | Plain codes, median | Range | Reads | Changed codes, median | Range | Reads |
|---|---|---|---|---|---|---|
| Quick settings scanner | 0.8 s | 0.6 to 1.9 s | 10 | 0.9 s | 0.6 to 3.9 s | 76 |
| Google Lens | 2.1 s | 0.8 to 4.4 s | 7 | 1.6 s | 0.6 to 7.5 s | 47 |
| Binary Eye | 0.5 s | 0.4 to 1.2 s | 8 | 0.6 s | 0.4 to 6.9 s | 52 |
| Sony camera app | 3.4 s | 0.7 to 8.1 s | 15 | 3.6 s | 0.8 to 9.8 s | 78 |
| QR Scanner (PFA) | 0.9 s | 0.7 to 1.2 s | 5 | 0.7 s | 0.5 to 2.6 s | 33 |
<!-- end -->

The clock started when the code appeared on the monitor and stopped when the person pressed "read". So the time includes the camera, the app, checking the link on the phone, and pressing the button. The fastest answers took about 0.4 seconds, so differences of a few tenths mean nothing. The Sony camera app was clearly slower, but part of that may be the handling of the app and not its reader. Compare the plain codes, because the changed ones differ from app to app. The first code of each run is left out, because it includes setting up.

For codes that weren't read, `ms` is only how long the person waited before giving up.

## Real phone: our artworks

An earlier test with our pictures, again on a monitor. The names are those of the [gallery](../gallery), and the second column says which version was tested. In brackets: the median time. "+1 closer" means that one more try worked after moving the phone closer.

<!-- live-artworks -->
| Artwork | Version | Shown | Round | QR Scanner (PFA) | Sony camera app |
|---|---|---|---|---|---|
| europe-at-night | earlier version | large | 1 | 3 of 3 (0.9 s) | 3 of 3 (3.3 s) |
| first-snow | as in the gallery | small | 1 | 3 of 3 (2.5 s) | 3 of 3 (4.7 s) |
| liquid | as in the gallery | large | 1 | 3 of 3 (0.9 s) | 3 of 3 (3.7 s) |
| magnet-animated | still picture of the animation in the gallery | large | 2 | 3 of 3 (1.7 s) | 1 of 1 |
| magnet-static | as in the gallery | large | 1 | 3 of 3 (1.1 s) | 3 of 3 (2.5 s) |
| moonlit-pass | earlier version | large | 1 | 0 of 3 | 1 of 3 (8.2 s) |
| moonlit-pass | earlier version | large | 2 | 3 of 3 (4.3 s) | 1 of 1 (11.7 s) |
| moonlit-pass | earlier version | small | 1 | 0 of 3 | 0 of 3 |
| moonlit-pass | earlier version, lighter dark areas | large | 2 | 0 of 3, +2 closer | 0 of 1, +1 closer |
| moonlit-pass | earlier version, more contrast | large | 2 | 2 of 3, +1 closer (1.45 s) | 0 of 1 |
| moonlit-pass | earlier version, with border | large | 2 | 1 of 3 | 0 of 2, +1 closer |
| moonlit-pass | earlier version, with border | small | 2 | 0 of 3, +2 closer | 0 of 2, +1 closer |
| moonlit-pass | earlier version, with border and extra small markers | large | 2 | 1 of 3, +1 closer | 0 of 1, +1 closer |
| moonlit-pass | earlier version, with border and more contrast | large | 2 | 2 of 3, +1 closer (4.9 s) | 0 of 1, +1 closer |
| newspaper | earlier version 1 | large | 1 | 3 of 3 (6.0 s) | 3 of 3 (5.2 s) |
| newspaper | earlier version 1 | small | 1 | 1 of 3 (8.5 s) | 0 of 3 |
| newspaper | earlier version 1 | small | 2 | 0 of 3, +2 closer | 0 of 2 |
| newspaper | earlier version 2 | small | 2 | 3 of 3 (2.3 s) | 0 of 1, +1 closer |
| newspaper | earlier version 2, some lines stick out of the columns | small | 2 | 2 of 3, +1 closer | 1 of 1 |
| night-shift | earlier version | large | 2 | 2 of 3 | 1 of 1 |
| nothing-but-the-bolt | as in the gallery | large | 1 | 3 of 3 (1.4 s) | 3 of 3 (4.4 s) |
| ocean-dusk | as in the gallery | large | 1 | 3 of 3 (3.1 s) | 3 of 3 (1.8 s) |
| ocean-dusk | as in the gallery | large | 2 | 3 of 3 (1.4 s) | 2 of 2 |
| ocean-dusk | as in the gallery | small | 1 | 3 of 3 (3.1 s) | 3 of 3 (6.5 s) |
| raked-sand | earlier version 1 | large | 1 | 0 of 3 | 0 of 3 |
| raked-sand | earlier version 2 | large | 2 | 2 of 3, +1 closer | 1 of 2 |
| ripple | as in the gallery | large | 1 | 3 of 3 (1.6 s) | 3 of 3 (3.5 s) |
| ripple | smaller dots in the small markers | large | 2 | 3 of 3 (2.3 s) | 1 of 1 |
<!-- end -->

Three tries are very few. The same earlier version of *moonlit-pass*, shown large, was read in 0 of 3 tries in round 1 and 3 of 3 in round 2, by the same app.

## Phone, still pictures: Chrome compared with open-source libraries

Every reader got exactly the same pictures, so here the numbers in a row can be compared. The cells show how many were read. Many pictures are small or blurred on purpose, and the plain codes show how much that alone costs.

<!-- still-parts -->
| Part that was changed | Pictures | Chrome on the phone | zxing-cpp | ZXing | WeChat | jsQR | zbar |
|---|---|---|---|---|---|---|---|
| nothing (plain code) | 36 | 28 | 36 | 28 | 36 | 31 | 26 |
| Corner markers | 300 | 156 | 130 | 84 | 260 | 110 | 98 |
| Strip around the corner markers | 45 | 10 | 6 | 5 | 43 | 3 | 13 |
| Quiet zone | 45 | 24 | 30 | 16 | 42 | 22 | 22 |
| Small markers | 105 | 64 | 104 | 26 | 97 | 23 | 52 |
| Dotted lines | 45 | 34 | 45 | 30 | 44 | 33 | 33 |
| Format information | 45 | 35 | 38 | 30 | 45 | 33 | 32 |
| Size information | 45 | 22 | 30 | 20 | 30 | 22 | 21 |
| Damaged bytes | 60 | 31 | 40 | 31 | 40 | 31 | 22 |
| Inverted | 60 | 38 | 60 | 0 | 54 | 22 | 0 |
| Points | 90 | 27 | 47 | 39 | 57 | 39 | 38 |
| Contrast | 60 | 41 | 51 | 7 | 45 | 7 | 38 |
<!-- end -->

ZXing and zbar don't look for inverted codes unless an app switches that on. Here it was off.

Our artworks, each as 6 clean files and 39 simulated photos:

<!-- still-artworks -->
| Artwork | Version | Pictures | Chrome on the phone | zxing-cpp | ZXing | WeChat | jsQR | zbar |
|---|---|---|---|---|---|---|---|---|
| moonlit-pass | as in the gallery | 45 | 1 | 26 | 21 | 26 | 22 | 0 |
| newspaper | same design as in the gallery, other text lines | 45 | 0 | 31 | 24 | 32 | 27 | 0 |
| night-shift | as in the gallery | 45 | 0 | 18 | 8 | 14 | 9 | 0 |
| raked-sand | as in the gallery | 45 | 0 | 16 | 7 | 9 | 20 | 0 |
| sheep | earlier version | 45 | 23 | 20 | 12 | 12 | 12 | 0 |
| plain code |  | 45 | 44 | 45 | 40 | 44 | 40 | 40 |
<!-- end -->

Chrome's reader is not a stand-in for the scanner in the quick settings. Of nine clean codes that we tried in both, Chrome read four and the live scanner read all nine.

## Libraries only: our artworks

20 pictures: 15 artworks, 5 of them in two versions. Each as a clean file in 5 sizes and as 8 simulated photos:

<!-- library-artworks -->
| Library | Pictures read at one size or more (of 20) | Clean files read (of 100) | Simulated photos read (of 160) |
|---|---|---|---|
| zxing-cpp | 20 | 100 | 105 |
| WeChat | 20 | 91 | 105 |
| rxing | 20 | 88 | 78 |
| ZXing | 20 | 76 | 60 |
| zxing-js | 19 | 76 | 59 |
| html5-qrcode | 19 | 76 | 59 |
| gozxing | 19 | 76 | 58 |
| qr-scanner | 19 | 75 | 81 |
| jsQR | 18 | 73 | 61 |
| zbar | 9 | 34 | 32 |
| paulmillr/qr | 4 | 18 | 16 |
| OpenCV, normal reader | 2 | 7 | 3 |
| OpenCV, Aruco reader | 2 | 5 | 0 |
| quirc | 2 | 5 | 0 |
| rqrr | 0 | 0 | 0 |
<!-- end -->

The simulated photos compare the libraries with each other. They don't predict how often a real phone succeeds. The results for corner marker shapes and inverted codes are behind the tables in [the elements of a QR code](../docs/elements.md).

## What the data cannot tell

- **Other people, phones and screens.** It was one person, one phone and one monitor. There is no iPhone, no Samsung and no print.
- **Success rates.** Most changes were tried once to four times per app.
- **App versions.** We only noted the version of Chrome (159). The apps may behave differently after an update.
- **How changes add up.** The test codes were perfect apart from their changes, and nearly all were shown large. An artwork has many small weaknesses at once.

## The files

`python data/summary.py` prints the summary and all tables on this page, and `--write` puts them into it. It needs only Python.

Every file has one row per try or picture, except `phone_live_artworks.csv`. Columns named after a reader say whether it read the exact text, `yes` or `no`.

### phone_live_codes.csv

Real phone, plain codes with changes. 474 rows: six runs of the test page (447 tries) and nine fixed codes in three apps (27 tries). The six runs were made with the [scanner test](../scanner_test), which you can use to test your own phone.

| Column | Meaning |
|---|---|
| run | 1 to 6: the test page, in the order of the runs. 7 to 9: the nine fixed codes, tried before that |
| test | `adaptive test` or `nine codes` |
| app | the scanner app |
| order | position within the run |
| code | `plain`, `changed`, or `unreadable on purpose` |
| number_of_changes, changes | what was changed, separated by ` + `. The value after ` = ` is the level. Sizes are in points |
| screen_pixels_per_point | size on the monitor; empty for the nine codes |
| read | `yes` or `no` |
| speed | the person's impression: `at once` or `takes a while`. For Google Lens in run 9 it means little, because the person was still learning how to reset the app |
| ms | milliseconds from the code appearing to the button press; empty for the nine codes |

### phone_live_artworks.csv

Real phone, our artworks. 66 rows, one per round, picture, size and app.

| Column | Meaning |
|---|---|
| round | `round 1` and `round 2`: counted tries. `recording`: seen in a screen recording of the app. `binary eye`: a separate short test |
| artwork, version | name of the picture, and [which version](#versions-of-the-artworks) was tested |
| size | `large` = 465 pixels wide on the web page, `small` = 230 |
| app | the scanner app |
| tries | empty if not counted |
| reads | tries that worked at the usual distance; `yes` if only that was noted |
| reads_closer | further tries that only worked after moving the phone closer; empty if not noted |
| median_seconds | median time of the reads, from the code appearing to the button press; empty if not noted |
| each_seconds | the single times, where we still have them |
| note | anything unusual |

### phone_still_pictures.csv

Chrome on the phone and five libraries, 1,206 pictures.

| Column | Meaning |
|---|---|
| picture | number, in the order in which Chrome got them |
| kind | `plain code`, `changed code` or `artwork` |
| part, change | what was changed in a changed code |
| artwork, version | name and [version](#versions-of-the-artworks) of the picture, or `plain code` for the one shown for comparison |
| points_per_side | size of the grid |
| condition | clean, or which kind of simulated photo |
| chrome_on_phone, zxing_cpp, … | read or not |

### libraries_artworks.csv

20 pictures and 15 readers, 260 rows.

| Column | Meaning |
|---|---|
| artwork, version | name and [version](#versions-of-the-artworks) of the picture |
| condition | `clean file` or `simulated photo` |
| pixels_wide | width of the clean file |
| photo | number of the simulated photo, 1 to 8 |
| zxing_cpp, … | read or not. `opencv` and `opencv_aruco` are OpenCV's two readers |

### libraries_corner_markers.csv and libraries_inverted.csv

Simulated photos of plain codes: 36 corner marker shapes (1,296 rows), and 19 normal, inverted and partly inverted cases (1,368 rows). Each shape or case has 36 photos: 3 grids, 2 sizes, 3 angles and 2 different codes.

| Column | Meaning |
|---|---|
| corner_marker or case | what was drawn |
| points_per_side, pixels_per_point, turned_degrees, code | the conditions of the photo |
| picture | only for inverted codes: the photo `as it is`, or with `light and dark swapped first`, as some apps do |
| zxing_java, … | read or not |

`zxing_cpp_local` and `zxing_cpp_global` are two ways of turning the photo black and white. Apps can use both in turn. `zxing_java_also_inverted` is ZXing with its option for inverted codes.

Versions: ZXing 3.5.3, zxing-cpp 3.2, jsQR 1.4.0, zbar-wasm 0.11.0, zxing-js 0.21.3, html5-qrcode 2.3.9, qr-scanner 1.4.2, paulmillr/qr 0.7.3, rqrr 0.11, OpenCV 5.1.0 (with the WeChat reader).

### Versions of the artworks

- `as in the gallery`: the same picture as in the [gallery](../gallery). The files there were only scaled down afterwards.
- `still picture of the animation in the gallery`: a single picture that was made together with the animation. It isn't exactly one of its frames.
- `same design as in the gallery, other text lines`: the newspaper. The small lines in its columns are the points of the code, and they were calculated again later.
- `earlier version`: before the last changes. Where we tested several, they are numbered from the oldest to the newest. Words behind it say what was different.
- `smaller dots in the small markers`: otherwise as in the gallery.
