# How Apple's QR scanners work, and where they give up

A research report for everyone who bends QR codes until they hardly look like QR codes.
It names the question, the test that answered it, and the result.

**Words used here.** A *point* is one square of the code grid. All sizes are in points unless stated otherwise.
*Corner markers* are the three big ones, *small markers* the little ring-and-dot ones.
Grey levels go from 0 (black) to 255 (white).

## In short

1. **Apple has two scanners, not five.** Vision revisions 1, 2 and Core Image behave like one, revisions 3 and 4 like another. The new one is the default, and the one iPhone we tried behaves like it.
2. **The old one reads like ZXing:** only the very middle of each point. Art bothers it much less, with one exception among our 15 artworks.
3. **The new one has to be convinced first.** It fails on codes whose points are all correct, just because they don't look enough like a QR code. A few random black and white specks *between* the points can be enough to make it read.
4. **When the new one reads, it reads well:** a soft average around the middle of each point, compared with the area about 5 to 8 points around it.
5. **Empty areas, tiny dots, thin dashes and mid-grey grounds** are what the new one handles worse than the old one. Blur, tilt, size and corner markers have almost the same limits in both.

## How we tested

- **Scanners:** Apple's Vision (`VNDetectBarcodesRequest`, revisions 1 to 4) and Core Image (`CIDetector`), on GitHub's Macs (mostly macOS 26.7.3, some runs on macOS 15.8.3). Baseline: zxing-cpp 3.2.3, on the same kinds of pictures.
- **Amount:** about 100,000 pictures, each answered with "read" or "not read".
- **Pictures:** plain codes where one property is changed at a time, and 15 finished artworks as hard cases. All were files, no camera was involved.
- **Several views:** each picture is shown several times, slightly resized and shifted by less than a pixel, because near a limit tiny changes decide.
- **Checks:** pictures with known answers run along, and crashes count as "no answer", never as "not read".

Three tricks did most of the work:

| Trick | What it tells |
|---|---|
| **Halving** | Ask in the middle between "reads" and "fails", again and again. A limit takes about 7 questions. |
| **A code between two codes** | A few points decide which of two valid texts is read. So the scanner tells us whether it saw a single point as dark or light. |
| **Error correction as a counter** | A block can repair a known number of wrong bytes, for example 13. We fill it with wrong bytes on purpose until it fails. What is missing to 13 was misread by the scanner. |

## Results

### 1. How many scanners are there?

**Test:** the same pictures for all five versions, compared answer by answer. An answer is different if only one of them reads the code, or if they read different texts.

| | Plain codes: different answers | Artworks: different answers |
|---|---|---|
| Revision 3 and 4 | 0 of 3,446 | 0 of 4,446 |
| Revision 1 and Core Image | 0 of 3,187 | 0 of 4,446 |
| Revision 1 and 2 | 3 of 3,187 | 0 of 4,446 |
| **Old and new** | 284 of 1,231 | **2,044 of 4,446** |

In 120 of the 284 plain codes, only one of the two read anything: 51 times the old one, 69 times the new one.
With the artworks it is one-sided: 1,912 times only the old one read, 132 times only the new one.

This confirms what the [measurements on another Mac](../docs/apple.md) had shown before, on 9,802 pictures.
There, an iPhone 16 Pro Max agreed with the new scanner on 25 of 26 codes, and with the old one on 16.

**From here on: "old" and "new".**

### 2. How is a single point read?

**Test:** a narrow bright strip moves across a point. How much darker does the point have to become to make up for it? That is the weight of that place.

| Distance from the middle | New | Old, ZXing |
|---|---|---|
| middle | 100% | everything |
| ¼ point | about 90% | nothing |
| ½ point (the edge) | about 60% | nothing |
| ¾ point | about 30% | nothing |
| 1 point | almost nothing | nothing |

- **So the new one blurs, or shrinks, and then reads the middle.** Neighbours bleed in a little.
- **The width depends on the size in a strange way:** it is as above at 4, 8 and 16 pixels per point, but only about half as wide at 12 and 20. That looks like the picture is resized first. The exact rule is open.

### 3. What is a point compared with?

**Test:** everything within a certain distance becomes 40 grey levels brighter. How much does the border between dark and light move?

| Brighter within | New, 6 px per point | New, 9 px | New, 14 px | Old, 9 px | ZXing, 9 px |
|---|---|---|---|---|---|
| 1.5 points | 7 | 9 | 8 | 18 | 17 |
| 2.5 points | 17 | 14 | 11 | 37 | 36 |
| 4.5 points | 38 | 29 | 20 | all | all |
| 6.5 points | all | 39 | 32 | all | all |
| 8.5 points | all | all | all | all | all |

- **The new one compares with the average of the area,** about 5 points in each direction for small pictures and up to 8 for large ones, the same on all sides.
- **Only nearby contrast counts,** not the darkest and lightest place of the picture.
- **Calm areas are no problem for this step:** the point in the middle of a one-tone square of up to 35 × 35 points was read correctly by both.

As a rough formula: the soft average of the point against the average of the 13 × 13 points around it.

### 4. How many errors are repaired?

**Test:** whole bytes are turned over, more and more.
**Result:** both scanners use all repair bytes: 10 of 10 and 13 of 13 per block. A grey, undecidable byte counts as a wrong one.

### 5. How far can each property go?

**Test:** plain codes, one property at a time, halving.
The two numbers are the last value that read safely and the first that failed. One number: the last value that read safely, beyond it the answers were mixed. "Free" means that even the extreme we tried was read.

| | Old | New | ZXing |
|---|---|---|---|
| **Width of dark dots** | free | **0.68 / 0.58** | free |
| **Width of light dots** | free | 0.31 / 0.20 | 0.20 |
| **Dark points as bars, height** | free | 0.31 / 0.15 | free |
| **Dark points as slanted dashes, thickness** | free | 0.23 / 0.15 | free |
| **Small points on mid-grey, width** | free | 0.47 / 0.42 | free |
| **One-tone square, share of the code's width** | free | **66% / 70%** | free |
| Light line inside dark points, width | free | 0.28 / 0.30 | 0.21 / 0.24 |
| Contrast, grey levels | 22 / 6 | 22 / 6 | 22 / 6 |
| Blur, standard deviation | 0.38 / 0.68 | 0.38 / 0.68 | 0.45 / 0.60 |
| Tilt | 57° / 61° | 57° / 61° | 61° |
| Pixels per point | 1.7 / 1.2 | 1.7 / 1.2 | 1.7 / 1.2 |
| Dirt in the strip around corner markers | 13% / 19% | 13% / 19% | 6% / 19% |
| Ring of the corner markers, thickness | 0.58 / 0.36 | 0.47 / 0.36 | 0.52 / 0.47 |
| Centre of the corner markers, width | 2.4 / 2.3 | 2.4 / 2.1 | 2.0 / 1.9 |

**Free for all three:** rotation, position on the page, extra corner markers or a second code nearby, a busy page, rounded and merged points. On otherwise plain codes, also missing dotted lines and small markers.

Fine grain is free for both Apple scanners, for ZXing up to a strength of 90 grey levels.

**These are rough limits,** measured on one code of 69 × 69 points. Another code moved some of them, most of all the dirt around the corner markers (31% / 44% instead of 13% / 19%).
**Contrast needs care:** here both stop at the same value, but in the [measurements with simulated photos](../docs/apple.md) the new one coped with low contrast much better.

**Large codes are stricter.** On 97 × 97 points, the new one wants dark dots of 0.8 or more.
**Limits add up.** Several properties that are each close to their limit can fail together.

### 6. Why does the new one refuse codes that are correct?

Nine of our 15 artworks are not read by the new scanner in any straight view of the file, while the old one and ZXing read them. Three of the nine do get read when turned slightly or with more white page around them. We looked for the reason in four steps.

**a) Is it the reading? No.**
*Test:* one artwork replaces its own plain code piece by piece, while the error counter runs.
At most 7 of 13 bytes per block were misread, even with the whole picture in. Still, the code was often not read at all, sometimes from one piece to the next. Extra wrong bytes could even make it readable again.
So misread points are not the reason, at least for this artwork.

**b) Is it the markers? Partly.**
*Test:* clean black and white parts are pasted onto the untouched artworks. Views read, of 12:

| Pasted on | Dense, small shapes | Shape on a white ground | Flowing lines | Ocean with a large sky |
|---|---|---|---|---|
| nothing | 0 | 0 | 0 | 0 |
| corner markers with a light border | 0 | 0 | 0 | 0 |
| **small markers** | 5 | **11** | **12** | 0 |
| all markers, lines and a white page | **12** | 11 | 12 | 0 |

- **Clean small markers helped six of the nine artworks,** and did next to nothing for three. On a plain code nobody misses them. In a picture, they can decide.
- **Clean corner markers alone never helped.** Together with clean small markers, they helped one artwork a little.
- **The dark outer ring of the small markers matters most.** Alone, it helped three of four artworks. The light ring or the dot alone helped none.
- **Clean dotted lines alone** helped two artworks (7 and 8 of 12 views).

**c) Is it empty areas? Yes, for some.**
*Test:* the ocean's code as plain black and white squares, without any error and without any art. About a quarter of it is empty sky.
The new one never read it. With 2 random bytes per block in the sky, which are even *errors*, it read every time.
It isn't a general cure: a second code, even emptier, wasn't read with any number of random bytes.

**d) Does it have to look like a QR code? Yes.**
*Test:* black and white squares, 0.7 points wide, exactly where four points meet. They cover no middle and carry no information, but from afar it looks like a QR code.

| Specks between the points | Artworks read (of the 9) |
|---|---|
| none | 0 |
| **0.7 wide, random, everywhere** | **9, in all 288 views** |
| 0.7 wide, in the picture's own colours | 7 always, 2 sometimes |
| 0.7 wide, half as many | 7 always |
| 0.7 wide, regular chessboard | 5 always, 2 sometimes |
| 0.45 wide | depends on the picture |
| 0.9 wide | 3 always: they begin to cover the points |

- **Random works better than regular.** Two artworks were read with random specks every time and with a chessboard never.
- **A few places can be enough:** 1 to 4 of 64 parts of the picture for five artworks, and 7, 20, 21 and 32 for the others. These sets read in 17 or 18 of 18 views on two other Macs. Smaller sets exist, but they fail as soon as the view changes a little.
- **It looks like a score** that many specks add to, but that is a guess. Specks can also hurt, and their place matters.

**e) Can a decoy help? Not beside the code, but inside it.**
*Test:* a small QR code with real markers but random data, which can't be read itself, in many places. And words such as "QR CODE" or "SCAN ME". Each on the nine artworks, 6 views on two Macs.

| Decoy | Artworks read in at least 5 of 6 views |
|---|---|
| Small fake code beside the picture, in several sizes and places | none that wasn't read on a white page anyway |
| The picture in the middle of a larger fake code | 1 |
| "QR CODE" beside the picture | 0 to 1 |
| "QR CODE" in the white border or in an empty area | 0 to 1, "BANANA" about the same |
| **Faint fake code over the whole picture,** 21 points across, 10% opaque | **3** |
| **Faint noise over the whole picture,** 45 points across, 10% opaque | **5** |
| Faint chessboard, 21 or 45 points across | 2 and 1 |
| Faint stripes | 0 |
| **Tiny fake codes on the small markers,** 4 points wide | **5** |
| Noise of 5 points width in the same places | 4 |

- **Surroundings don't count, and words aren't understood.** Each code is judged by its own area.
- **It doesn't have to be a QR code.** Noise does the same, if it is fine enough. What helps is irregular texture.
- **It can be very faint:** for two artworks with a lot of white, 6% was enough, and ZXing still read them. With 10%, ZXing lost some.
- **The pattern does it, not the darkness.** Evenly darkening the code by 5 to 60%, or pulling it towards mid-grey by 10 to 70%, helped only one of nine artworks, and not reliably. Darkening noise of 8 to 15% helped up to four.
- **Greying only the empty areas** by 40% helped two artworks every time. It leaves irregular light edges around the details, so it adds a pattern as well.
- **A veil that only lightens** helped none.
- **ZXing minds an edge between a grey code and a white border,** not the grey: with the page greyed as well, it read all nine.
- **Three artworks hardly reacted to any decoy.** All three read with specks between the points.
- Not tested with simulated phone views yet.

**Our reading of it:** the new scanner first judges whether this is a QR code and where, probably with a neural network, and is stricter there than in reading. Apple says itself that barcode detection has been [based on machine learning](https://developer.apple.com/videos/play/wwdc2022/10024/) since iOS 16. Whether it rejects the code or only fails to place the grid precisely, we can't tell from outside.

### 7. Does it hold for a phone in the hand?

**Test:** simulated hand-held views: turned, tilted, slightly out of focus, half of them with motion blur. Views read by the new scanner, of 40:

| | Untouched | Few patches of specks | Specks everywhere |
|---|---|---|---|
| Dense, small shapes | 4 | 17 | **19** |
| Flowing lines | 19 | **34** | 25 |
| Fine field lines | 1 | 4 | **24** |
| Newspaper page | 0 | 16 | **25** |
| Map with lights | 0 | 3 | **18** |
| Shape on a white ground | 0 | 0 | **15** |
| Ocean with a large sky | 0 | 1 | **14** |
| Night scene | 0 | 0 | **8** |
| Snow with tracks | **34** | 21 | 9 |

- **Patches that suffice for a perfect view are often too few for a hand:** for five of nine artworks they almost never worked. A margin is needed.
- **Specks can also hurt:** the snow picture was fine in the hand and got much worse with them. So test before and after.
- **They cost something elsewhere too:** the old scanner and ZXing read blurred views with specks less often than without.

## What this means for your code

1. **Test with the new scanner.** That ZXing or Apple's old one read a code doesn't mean that the new one does.
2. **Keep the small markers clean,** above all their dark outer ring. For what corner markers allow, see [the list of shapes](../docs/apple.md).
3. **Don't leave large areas empty.** Scattered dark points there helped one of two codes, and error correction pays for them.
4. **Keep dark points at 0.8 wide or more,** and let them touch the middle of the point. Or tint the whole point a little.
5. **Break up large light areas,** for example with faint, irregular noise about as fine as 1 to 2 points.
6. **Irregular, hard-edged squares about 0.7 points wide help,** and they may lie between the points. If a picture isn't read, add them first where the picture is busy and near the edge.
7. **Leave a margin.** What barely works in a perfect view often fails in the hand.

## What we don't know

- **The camera.** Specks have only been tested on files and simulated views, not with an iPhone.
- **What exactly the new scanner looks for.** We know what helps, but have no formula that predicts it. Our simple rule for reading describes single points, but can't tell whether a picture is accepted.
- **How the picture is resized before reading** (see 2).
- **Older systems.** The comparison of all versions ran on macOS 26 only.
- **How general section 6 is.** It rests on nine artworks. The same with made-up codes, step by step, is still to be done.

## Where to find it

Everything is in [`apple_test/`](../apple_test), and runs on GitHub's Macs with [this workflow](../.github/workflows/apple-limits.yml).

| Section | Files |
|---|---|
| 1 | `general.py`, `gallery.py` |
| 2, 3 | `rule.py`, `general.py` |
| 4, 5 | `decoder.py`, `freedoms.py` |
| 6 | `sticker.py`, `rule.py`, `lose.py`, `paste.py`, `small.py`, `sky.py`, `decoy.py`, `subtle.py`, `places.py`, `singles.py` |
| 7 | `patches.py`, `shaky.py` |
