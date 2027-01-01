# How it works, and why codes fail

What a scanner really needs from a QR code, how we use the freedom that leaves, and how to test the result. Two pages go with it: [the elements of a QR code](elements.md), with what you can do to each part, and the [design guide](design-guide.md) for the visual side.

**Words used here.** A *point* is one square of the code grid (often called a module). A *byte* is a group of 8 points. A *block* is a group of bytes that is repaired together. *Corner markers* are the three big ones, *small markers* the little ring-and-dot ones. A [drawing of all parts](elements.md) is on the elements page.

## 1. Choosing the code to fit the picture

What you put into a QR code is usually short, for example a web address. A large code holds far more than that, and the rest is filler that scanners never check. So the filler can be anything, and we choose it so that the points form our picture. Your data stays exactly the same.

The standard prescribes a fixed pattern for the filler, but scanners stop reading at the end mark, and none we tested checks what follows.

The idea comes from Russ Cox's [QArt codes](https://research.swtch.com/qart).

The points aren't independent, because the error correction is calculated from the content. But this calculation only uses XOR, so "I want this point dark" becomes a linear equation over 0 and 1. The solver takes your wishes, most important first, and fulfils as many as possible.

How many points you can choose freely, for 23 characters of data, such as a short web address:

| Grid | Level L | Level M | Level Q |
|---|---|---|---|
| 53 × 53 (version 9) | 59% | 45% | 30% |
| 69 × 69 (version 13) | 68% | 52% | 37% |
| 97 × 97 (version 20) | 71% | 55% | 39% |

Level L gives the most freedom, and M repairs about twice as many bytes. We used L for nearly everything.

**Choosing the grid:** as coarse as the picture allows. A fine grid draws better but is harder to scan in two ways: each point gets fewer camera pixels, and the grid is easier to miscount.

## 2. What a scanner does

1. Turns the camera image into pure black and white.
2. Looks for the three corner markers.
3. Works out how many points wide the code is.
4. Reads **one pixel in the middle of each point**.
5. Repairs wrong bytes, block by block.

All the libraries we read work roughly like this. We designed mainly for two of them: **ZXing** (Java, old and strict) and **zxing-cpp** (a descendant that has largely been rewritten and is much more forgiving).

## 3. What the camera does to your code

A scanner never sees your file. It sees a small, soft, tilted photo of it, and everything below happens before it reads the first point.

| What happens | What it does to the code | What helps |
|---|---|---|
| **Small or far away** | Few pixels are left for each point. ZXing needs about 3, better 4. zxing-cpp gets by with about 2. Thin lines and small dots disappear first. | a coarser grid, points that fill more of their square |
| **Out of focus** | Neighbouring points run into each other. Single points fade to grey, large areas survive. | single points at full size, larger connected shapes |
| **Movement** | The same, but in one direction. | the same |
| **Tilt and curved surfaces** | The grid is distorted, and points away from the corner markers shift the most. | the bottom-right small marker, a flat surface |
| **Bloom** | Bright parts glow into their surroundings. Light shapes grow, dark ones shrink. | slightly bigger dark details, slightly smaller light ones |
| **Lens flare, reflections** | A veil or a bright spot lies over part of the code and hides it. | repair capacity spread evenly over the blocks |
| **Uneven light, shadow** | The same colour is bright on one side and dark on the other. | strong contrast everywhere |
| **Exposure** | A dark picture on a bright screen gets washed out, and dark tones move towards grey. | few in-between tones |
| **Sharpening, noise, compression** | Edges get bright or dark fringes, and light areas get specks. | clear edges, no important fine texture |
| **Photographing a screen** | Its pixels show up as a pattern. On large light areas they can turn into black specks. | a few larger dark shapes instead of many tiny ones |

These add up. A code that survives each of them alone can fail when it is small, slightly blurred and tilted at the same time.

**Blur** is measured against the size of a point, so the same shaky hand hurts a fine grid more. In our tests with about 5 pixels per point, ZXing began to fail when the blur spread over a third of a point, and both ZXing and zxing-cpp failed at half a point. (Spread here is the sigma of a Gaussian blur.)

**Light always wins over dark.** Two things do this:

- **Blur.** The camera mixes real light, so a blurred edge moves into the dark side. In a simple calculation with a blur of a third of a point, a light line 1 point wide came out about 1.35 wide, and a dark line only 0.45. Overexposure makes it stronger.
- **Bloom.** A little light spreads much further, in the lens and in the screen glass. In photos from one phone with a clean lens, that was about 1.5% of the light, which is harmless. A smudged lens spreads far more: 18 to 27% in four photos from one front camera, though the soft focus that came with it broke far more points than the glow. In our simulation, nearly all our pictures could take eight times as much. Dark details that stand alone in a bright area go first, so draw them a little bigger than their point, and keep some repair reserve in every block.

The most fragile spot is a small dark detail surrounded by light. In the same calculation, a dark dot 1 point wide inside a light ring disappeared completely, while a dot 1.25 wide survived. That fits what we saw with [small markers](#7-other-libraries). So give dark details in bright areas a little extra, above all in pictures that are shown on a screen.

**Contrast** is about brightness only, not colour. For ZXing, dark should be at most about 40% as bright as light, after the camera has done all of the above.

To see the effect, shrink your picture to 3 pixels per point, blur it a little, and look at it. If you can hardly tell the points apart any more, a scanner will struggle too.

## 4. Why codes fail

### Too many wrong bytes in one block

This is the most common reason, and counting wrong points hides it.

Each block can repair a fixed number of bytes. In a 69 × 69 code at level L there are 4 blocks, and each repairs 13. One wrong point costs a whole byte, and so do eight wrong points in the same byte. If a single block goes over its limit, the entire code fails, however good the other three are.

One of our pictures, photographed with a phone and then scaled down:

| Photo size | Wrong bytes per block (limit 13) | Result |
|---|---|---|
| 100% | 9, 6, 12, 10 | reads |
| 70% | 12, 12, 12, 8 | reads |
| 60% | 9, 8, **14**, 11 | fails |
| 33% | **15**, 13, 13, 12 | fails |

So bundle the damage into few bytes and spread those bytes evenly over the blocks. Aim to use at most half of each block's limit, because the camera adds errors of its own.

### The grid is miscounted

ZXing estimates the number of points from the width of the corner markers. It tolerates an error of about 1.5 points across the whole code, so the finer the grid, the more exact the markers must be:

| Grid | Marker width may be off by |
|---|---|
| 53 × 53 | 3.3% |
| 69 × 69 | 2.4% |
| 97 × 97 | 1.7% |

ZXing reports this failure with the same error as "no corners found", which is misleading.

### A small marker is mistaken for a corner

If the dot in a small marker is wider than about 1 point, ZXing can take it for a corner marker. It then picks the wrong three and doesn't try another set. In our simulation, shrinking those dots took one picture from 0 to 16 of 16 reads at large size. You can hardly see the change.

## 5. When picture and code disagree

Try these in this order:

1. Solve the code again with the important parts of the picture fixed, if the drawing isn't final yet.
2. Shift an edge by a fraction of a point, so that it doesn't cut through a middle.
3. Add something that belongs there, such as a stone or a star.
4. Accept a wrong point, and let the code repair it.
5. Use a coarser grid.
6. Change the picture.

## 6. Why two apps with related libraries behave so differently

On the same screen, one phone read all five of our test codes quickly with **Binary Eye** (zxing-cpp). **QR Scanner (PFA)** (ZXing) was late on two of them and never read one. From the source and our simulations, the main reasons are:

- Binary Eye switches between two ways of deciding black and white with every frame. PFA uses only one.
- Binary Eye asks for the highest camera resolution. PFA works on a preview.
- PFA inverts every second frame, so half its frames can't read a normal code.
- zxing-cpp corrects a miscounted grid and tries many sets of corners. ZXing tries one.

PFA also looks for every type of barcode, which is why it sometimes finds a product code in a picture full of stripes.

So a failure in a strict app doesn't mean the code is broken. It does show you where the reserve is thin. We design for good behaviour in forgiving apps at every size, and in strict apps at normal size.

## 7. Other libraries

We ran 20 pictures through more open-source readers, as clean image files at five sizes: 15 artworks, five of them in two versions. A picture counts if it was read at one size or more.

| Reader | Pictures read | Used for |
|---|---|---|
| zxing-cpp | 20 | apps, many languages |
| WeChat reader (in OpenCV's "contrib" package, without its neural networks) | 20 | Python, C++ |
| zxing-js, html5-qrcode | 19 | websites |
| qr-scanner | 19 | websites |
| jsQR | 18 | websites |
| zbar | 9 | Python, Linux |
| paulmillr/qr | 4 | websites |
| OpenCV's built-in reader | 2 | Python, C++ |
| quirc | 2 | small devices |
| rqrr | 0 | Rust |

**The cheapest improvement:** make the dot in each small marker exactly 1 point wide. Ours were up to 1.25. With only this change, jsQR and zxing-js read all 20. zxing-cpp and zbar got slightly worse.

There is one exception. When the bottom-right small marker is a bright ring on a dark background, a dot of about 1.2 was better in our phone simulation. With 1.0, four of our pictures got clearly worse. The likely reason is ordinary [blur](#3-what-the-camera-does-to-your-code): the bright ring swells in the photo and closes the small dot. Once this marker is lost, the whole grid shifts. The effect was there without any bloom.

**Why OpenCV fails.** It relies on exactly the parts we redraw:

- **Size:** it counts the dotted line between the corner markers to find out how big the code is. If that is drawn over, it gets the size wrong.
- **Points:** it averages over each whole square instead of looking at the middle. It also judges dark only against the close surroundings, so large dark areas turn white.
- **Corners:** it looks for the sharp corners of square markers. On a round marker it lands about 1.5 points too far inside.

We checked this in a build of OpenCV where each of these steps can be corrected. With all three corrected, it read 18 of the 20. The last two, both versions of the raked sand, also needed their format information repaired.

If you must support OpenCV, keep the corners square, the dotted line intact and the points nearly full squares. The last one takes away most of the freedom, so we decided against it.

### Phones and popular apps

Most people scan with an app whose code is closed. This is what we could find out (December 2026). Only the four rows marked "our test" are our own, all on one Sony Xperia 1 VI.

| Scanner | What is known |
|---|---|
| **iPhone camera** | The engine isn't documented. It read inverted codes in [one published test](https://ohmycode.net/blog/16-inverted-qr-code). |
| **iPhone apps using Apple's Vision** | [Based on machine learning since iOS 16](https://developer.apple.com/videos/play/wwdc2022/10024/), and reads inverted codes since iOS 17. In a [simulation by a QR code seller](https://threedollarqrcode.com/research/), round corner markers read from nearly as far away as square ones, but a star in the centre from less than half the distance. |
| **Android apps using Google's ML Kit** | A small neural network and Google's own reader. [Google says](https://github.com/googlesamples/mlkit/issues/459) it needs a quiet zone. |
| **Android's quick settings scanner** (our test) | Part of Google Play services on that phone. Very tolerant: from a screen it read at once an inverted code, points only 0.35 wide, round corner markers with a centre 2 or 4 wide, and a code with no light border on a dark page. In a longer test with 105 codes, it only failed on extremes: contrast of 1.25:1, two colours of equal brightness, points a third of a width off centre, corner markers clearly too small or too big, flower-shaped ones, and both copies of the size information destroyed. Corner markers turned by 15° took 23 seconds. It zooms in by itself when it seems to see a code but can't read it; Google [describes this](https://developers.google.com/ml-kit/vision/barcode-scanning/android) for its ML Kit. So zooming without a result points to the reading, not to the finding. |
| **Google Lens** (our test) | Nearly as tolerant as the quick settings scanner. Among the same codes, it only failed on round corner markers with a centre 2 wide and on corner markers turned by 15°. In a longer test with 67 codes, it mostly failed on the same extremes as that scanner. It also missed a code with a gap in the corner marker ring facing the next marker, and one where a copy of the format information named another mask. Each of these was tried only once. |
| **Sony camera app** (our test) | Tolerant about points, strict about corners. From a screen it read at once an inverted code, points only 0.35 wide and round corner markers with a centre 4 wide. It didn't read a centre only 2 wide, a star in the centre, a ring of 12 dots, a hole in the centre, a gap in the ring, contrast of 2:1, a tilt of 45°, or a code with no light border on a dark page. Without the bottom-right small marker it was unreliable: sometimes slow, mostly nothing. It behaves like ZXing with inversion switched on: in a second test, ZXing in our phone simulation predicted 23 of 24 changes correctly, 11 of the 12 failures included. So ZXing is a good stand-in for it, though we don't know what is really inside. |
| **Chrome's built-in reader** (our test) | Web pages can use it on Android. It read inverted codes and, as clean pictures, also a star or a heart in the centre, a ring of 12 dots and a contrast of 2:1. It failed on points only 0.35 wide, round corner markers with a centre 2 or 4 wide, a hole in the centre, a gap facing the next marker, corner markers turned by 15°, a code with no light border on a dark page, and most of our artworks. So it doesn't tell you what the quick settings scanner can read. |
| **Huawei's Scan Kit** | Three neural networks, and a filter against screen patterns. |
| **Samsung camera, WhatsApp, Instagram, banking apps** | Nothing useful is public. |

Nobody seems to have published what an iPhone does without small markers or dotted lines. So if your picture draws over them, try it on a real one.

## 8. Testing

Test in this order, from cheap to reliable.

1. **Decode the file.** It must return exactly your data, character by character.
2. **Count wrong bytes per block:** `python -m creative_qr_bending.check code.png --map map.png`. The map shows which spots to fix. It also shows the [level](#strict-balanced-or-loose): how much the code can take.
3. **Try other libraries:** `python -m creative_qr_bending.readers code.png`. Readers that aren't installed are skipped, and it says what they need.
4. **Simulate a phone:** `python -m creative_qr_bending.phone code.png --why`. It imitates the screen, the camera and the scanner apps. The strict app needs Java; run `python -m creative_qr_bending.zxing` once to set it up.
5. **Use real phones.** Different apps, normal distance, the final size. If you print it, test the print.

### How far to trust the simulation

We compared it with one person's real phone, reading codes from one monitor. Its bloom is that of a clean lens (`--bloom` makes it stronger).

| Strict app (QR Scanner, PFA) | Codes | Predicted rate within a third of the real one | Rank correlation |
|---|---|---|---|
| Round used for tuning | 15 | 93% | 0.84 |
| Round it had never seen | 16 | 81% | 0.67 |

- **Good at:** telling fast from failing, at normal size.
- **Not reliable for:** codes shown small. It said one small code reads in half of the tries, and the phone didn't read it once in that app.
- **Binary Eye:** no independent check. The settings were chosen after we knew the result.
- **Android camera:** its code is closed, so ours is only a stand-in.
- **Not covered:** iPhones, other monitors, real print.
- **Ignore the seconds.** Real phones take longer.

The phone results are in [`data/`](../data). Each code was only tried a few times, and the same code sometimes gave very different results from one round to the next, or at another distance. Read single numbers with care.

### Strict, balanced or loose

How strictly should a code be judged? That depends on who scans it. There are three presets:

| | **strict**: robust for all readers | **balanced**: modern phones (default) | **loose**: showpiece |
|---|---|---|---|
| **Use it for** | print, signs, tickets, anything that has to work for everybody | websites, posters, slides, also shown smaller | a picture that is shown large, to people who take a moment |
| **Must be read by** | ZXing, zxing-cpp, zbar, quirc and OpenCV | ZXing and zxing-cpp | one of these two |
| **Width of the code** in the camera picture | 200 px | 300 px | 400 px |
| **Blur** (sigma, share of the code's width) | 0.3% | 0.2% | 0.15% |
| **Tilt, shadow, noise, glow** | strong | medium | light |
| **Scanner looks beside the middle** of each point | 0.25 points | 0.1 points | not checked |
| **Largest grid** | 53 × 53 | no limit | no limit |
| **Outer corners of the corner markers** | sharp | free | free |
| **Dotted lines** | kept | free | free |
| **Quiet zone** at the corner markers | 4 points, in the file | 1 point | 1 point |
| **Inverted** | no | yes | yes |

"All readers" means the five libraries in the table, not every scanner in the world.

```sh
python -m creative_qr_bending.check code.png                      # shows the level
python -m creative_qr_bending.check code.png --preset strict      # judges by this preset
python -m creative_qr_bending.check code.png --preset balanced --rule width=250 --rule quiet_zone=2
```

You see which presets the code passes, how small and how blurred it can get for each reader, and what is missing for the next stricter preset. All values are in [`presets.py`](../creative_qr_bending/presets.py).

- **Only a few rules are fixed.** They are the ones where the shape decides: quirc and OpenCV look for sharp corners, and OpenCV counts the dotted lines. Contrast, the size of the points and damage have no rule. The test pictures show whether they are good enough, and the check only names them to explain a failure.
- **Blur is a share of the whole code, not of a point.** So a fine grid has a harder time by itself.
- **A reader passes if it reads 5 of 24 simulated camera pictures.** A live scanner sees several pictures per second, and one good one is enough.
- **The quiet zone in balanced and loose** may come from a light page around the picture. Without any light border on a dark page, the code fails this check. On the phone, the quick settings scanner and Google Lens still read such codes (4 of 4 tries each), but Binary Eye, the Sony camera app and QR Scanner (PFA) never did (0 of 9 together).
- **Missing readers are never counted as passed.** They are listed as skipped, and the preset stays "unknown". quirc is the hardest to install, see [`readers.py`](../creative_qr_bending/readers.py). You can also leave it out: `--rule readers=ZXing,zxing-cpp,zbar,OpenCV`.
- **The bottom-right small marker** gets its own line. If ZXing misses it, the grid is off by up to several points in that corner, and that is worse than any blur.

**What is measured, and what is chosen.** All values in the table are chosen. These measurements guided us:

- **Strict:** plain black and white codes up to 53 × 53 have to pass. With a blur of 1%, no library read a plain 53 × 53 code in our test pictures, because that is half a point. At the chosen values, all five read it, quirc in only about 4 of 10 pictures.
- **Loose and balanced:** set so that they fit the [phone results](../data) of our artworks. Loose agrees with 18 of 20 pictures shown large, balanced with 7 of 8 shown small. These are the same results that we used to choose the values, so expect a bit less for yours.
- **A check with other codes:** 67 plain codes, each with one or a few changes, on the camera app of one Sony Xperia 1 VI. It read 32 of the 33 that pass balanced, and 41 of the 51 that pass loose. Balanced is careful: the phone also read 16 of the 34 that fail it.
- **Looking beside the middle:** in our simulated photos, ZXing typically missed the middle by 0.06 to 0.16 points. All our pictures below 0.1, except one, were slow or unreliable on the phone at some point.

**What the check doesn't see:** how long a real scan takes, the pixels of a screen, and why one phone fails where another reads. It cannot analyse mirrored codes. From an animation it only takes one frame.

**In all three presets, a real phone is the final test.**

### Things that sounded right and weren't

- **A white border around a dark picture** didn't help.
- **Making dark areas lighter** to show more detail made scanning worse.
- **Fewer wrong points** isn't the goal. Fewer wrong bytes in the weakest block is.
- **A sharp photo that decodes** proves little. A live app often works with a much smaller image. The opposite happens too: a live app needs only one good frame out of many.
