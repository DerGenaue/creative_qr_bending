# The elements of a QR code, and how to bend them

What each part of a QR code is for, what scanners really measure there, and what that means when you play with its shape. For how scanning works as a whole, see [How it works, and why codes fail](scanning.md). For the visual side, see the [design guide](design-guide.md).

A *point* is one square of the code grid, and all sizes are in points. The QR standard (ISO/IEC 18004) calls it a *module*. Where its names differ from ours, they are in brackets in the headings, so you can look them up.

![The parts of a QR code in colours](images/elements.png)

The numbers below come from simulated photos of plain codes, with one change at a time. In a real picture, small losses add up.

## Corner markers (finder patterns)

**What they are for:** finding the code, and measuring how big a point is.

**Why round ones work.** Most scanners don't look for a square. They lay lines through the marker and compare lengths: dark 1, light 1, dark 3, light 1, dark 1. Every line through the centre of a circle has these proportions, and across and down, a circle is just as wide as the square.

![Lines through a square and a round corner marker](images/corner-markers.png)

There are two kinds of lines. The *search lines* follow the photo, so they cross the marker at another angle when the phone turns. The *measuring line* follows the code, from one corner marker to the next. So the proportions have to be right in every direction, but the width of 7 only counts across and down.

The libraries differ in what they do next:

| Library | How it gets size and position |
|---|---|
| **ZXing** | Full width along the measuring line. Tolerates 1.5 points of error over the whole code. |
| **zxing-cpp** | Also follows the edge of the centre and the inner edge of the ring all the way round. If the outline isn't clearly round, it looks for four corners to fine-tune the grid. |
| **jsQR** | Full width along the measuring line, exactly where the ring faces the next marker. |
| **WeChat** | Mostly the inside. The outer ring hardly matters. |
| **zbar** | Fits straight lines to the sides of the ring. On a circle, these follow the photo and not the code, so it only reads round markers when they are nearly upright. |
| **quirc, OpenCV** | Look for the four corners of the square. A circle has none, so they fail. |

![What each library measures](images/corner-measurements.png)

**Which shapes work.** **Yes** means nearly as well as a square, *partly* means only at some angles or sizes, and – means hardly or not at all. Each was tested upright and turned by 20° and 45°. The standard square comes first, then the shapes from best to worst across all five libraries.

| | Shape | ZXing | zxing-cpp | jsQR | WeChat | zbar |
|---|---|---|---|---|---|---|
| <img src="images/shapes/square.png" width="40" alt=""> | Square | **yes** | **yes** | **yes** | **yes** | **yes** |
| <img src="images/shapes/soft-square.png" width="40" alt=""> | Square with soft corners | **yes** | **yes** | **yes** | **yes** | *partly* |
| <img src="images/shapes/leaf.png" width="40" alt=""> | Leaf | **yes** | **yes** | **yes** | **yes** | *partly* |
| <img src="images/shapes/circle.png" width="40" alt=""> | Circle | **yes** | **yes** | **yes** | **yes** | *partly* |
| <img src="images/shapes/octagon.png" width="40" alt=""> | Octagon | **yes** | **yes** | **yes** | **yes** | *partly* |
| <img src="images/shapes/mixed.png" width="40" alt=""> | Square ring, round centre | **yes** | **yes** | *partly* | **yes** | **yes** |
| <img src="images/shapes/dots-16.png" width="40" alt=""> | Ring of 16 dots | **yes** | **yes** | **yes** | **yes** | *partly* |
| <img src="images/shapes/hexagon-wide.png" width="40" alt=""> | Hexagon, stretched to full width | **yes** | *partly* | **yes** | **yes** | – |
| <img src="images/shapes/flower-8.png" width="40" alt=""> | Flower, 8 petals | *partly* | *partly* | **yes** | *partly* | – |
| <img src="images/shapes/heart.png" width="40" alt=""> | Heart in the centre | *partly* | *partly* | *partly* | **yes** | *partly* |
| <img src="images/shapes/diamond.png" width="40" alt=""> | Diamond | *partly* | **yes** | **yes** | *partly* | – |
| <img src="images/shapes/gap-side.png" width="40" alt=""> | Gap towards the next marker | – | *partly* | – | **yes** | – |
| <img src="images/shapes/hexagon.png" width="40" alt=""> | Regular hexagon, 6.06 wide | – | – | – | **yes** | – |
| <img src="images/shapes/flower-6.png" width="40" alt=""> | Flower, 6 petals | – | *partly* | – | *partly* | – |
| <img src="images/shapes/turned.png" width="40" alt=""> | Turned square | – | – | – | *partly* | – |
| <img src="images/shapes/hole.png" width="40" alt=""> | Light hole in the centre, 1 point | – | – | – | – | *partly* |
| <img src="images/shapes/star.png" width="40" alt=""> | Star, 5 points | – | – | – | – | – |

**So you can** choose any outline, as long as you

- draw the same outline three times, 7, 5 and 3 wide
- let it reach the full 7 across and down. Thin tips don't count, because blur eats them.
- keep the centre solid
- keep the ring closed. Dots are fine if they touch or nearly touch.
- make it clearly round or clearly square. Shapes in between confuse zxing-cpp.

**But don't** make it bolder or thinner. On a 97 × 97 code, 0.1 points in width already matter.

## The strip around the corner markers (separators)

![The strip around a corner marker, empty and filled](images/element-strip.png)

**What it is for:** it ends the ring. Without it, the ring runs into the picture and its length is wrong.

**So you can** do very little here. **But don't** put anything dark in it. This one-point strip is as sensitive as the marker itself: half dark, it stopped ZXing and zxing-cpp almost every time.

## Quiet zone

![Quiet zones of 4 and 2 points, a picture between the markers, and dark touching a marker](images/element-quiet-zone.png)

**What it is for:** the same, on the outside.

**So you can** shrink it from the standard 4 points to 2. Between the corner markers, the picture may even run off the edge. **But don't** let anything dark touch a corner marker.

## Small markers (alignment patterns)

![Which small markers matter, and what can be done with them](images/element-small-markers.png)

**What they are for:** correcting tilt and bent surfaces.

**What is measured:** ZXing and jsQR only use the bottom-right one. They look for light, dark, light through its dot. zxing-cpp uses all of them, but copes without.

**So you can** leave out all the others, or make them round. **But don't**

- remove or fill the bottom-right one. jsQR then fails completely and ZXing most of the time.
- make the dot wider than 1. It can then be mistaken for a corner marker. [Section 7](scanning.md#7-other-libraries) has one exception.
- fill the others with something dark and solid. For zbar, that is worse than leaving them out.

## Dotted lines (timing patterns)

![The dotted lines, mixed up and drawn as solid lines](images/element-dotted-lines.png)

**What they are for:** counting the points.

**What is measured:** nothing in ZXing, zxing-cpp, jsQR and zbar, and nothing that matters in WeChat and quirc.

**So you can** draw anything over them. Only OpenCV and a few others need them.

## Format information

![The two copies of the format information, one drawn over, one inverted](images/element-format.png)

**What it is for:** 15 points that say which mask and which repair level (*error correction level*) the code uses. There are two copies.

**What is measured:** the scanner compares both copies with the 32 valid values and takes the nearest.

**So you can** destroy one copy, or have 2 wrong points in each. **But don't** damage a copy so that it looks like *another valid value*, for example by inverting it. Scanners then trust the wrong one.

## Size information (version information)

![The two copies of the size information, one drawn over, one with wrong points](images/element-size.png)

**What it is for:** 18 points that state the size of the grid, from 45 × 45 points on. The standard calls the sizes *versions*, from 1 (21 × 21) to 40 (177 × 177). There are two copies.

**So you can** destroy one copy. **But don't** have more than 3 wrong points in both.

## The always-dark point

![The always-dark point](images/element-dark-point.png)

It sits beside the bottom-left corner marker, and is often called the *dark module*. The standard gives it no name, only the rule that it is always dark. No library we checked uses it, so it is yours.

## Your data, filler, repair bytes (data, pad and error correction codewords)

![One byte, eight wrong points in one byte, and scattered wrong points](images/element-data.png)

**What it is for:** your data comes first. That can be a web address, a text, contact details or a Wi-Fi login. Then comes an end mark, and after that filler, which no scanner looks at. Repair bytes are calculated from all of it.

**What is measured:** wrong *bytes per block*. One wrong point in a byte costs as much as eight. If one block is over its limit, the whole code fails.

**So you can** choose the filler freely, and break some bytes completely. Even the bytes of your data may be damaged, because they get repaired like all the others. **But don't** scatter single wrong points, and leave some repair capacity for the camera. See [section 4](scanning.md#4-why-codes-fail).

## The mask (data mask pattern)

![Data, mask and result](images/element-mask-use.png)

**What it is for:** one of 8 fixed patterns laid over the data, meant to break up large plain areas.

![The eight masks](images/element-mask.png)

**So you can** use whichever suits your picture. No scanner checks whether it was a good choice. **But don't** forget to state its number in the format information.

## The whole code, inverted (reflectance reversal)

**What it is:** light points on a dark background, with everything swapped, including the quiet zone. The standard allows it.

![Normal, inverted and half inverted codes](images/inverted.png)

**What scanners do:** after a normal try fails, some try again with light and dark swapped.

| | Reads inverted codes |
|---|---|
| **Yes** | zxing-cpp, WeChat, Android's quick settings scanner and Chrome's built-in reader (one phone, our test), iPhone camera (in one published test) |
| **Yes, with losses** | jsQR |
| **Every second frame** | zxing-js on video, Android apps that use ZXing's "mixed" scan mode |
| **Only if the app switches it on** | ZXing, zbar, qr-scanner on camera |
| **No** | html5-qrcode, quirc, OpenCV. App developers also report it for Google's ML Kit, but the two Google readers above did read them |

**So you can** make a real night picture out of small light points. Light grows in the photo, so on a bright screen they get bigger, while small dark points on light disappear.

**But don't**

- invert only a part of the code. If the markers, half of the code or a large area inside is swapped, no scanner reads it.
- leave out the dark border on a light page. Without it, WeChat was the only library in our test that could read the code. One point is enough in our tests, more is safer.
- forget that bloom makes light corner markers *wider*. In our simulated screen photos, markers drawn 6.6 wide instead of 7 read much better in ZXing and jsQR. Take that as a starting value.
- use it where people scan with all kinds of apps.

**Often better:** a normal code that looks dark. Every free point may be dark, so whole areas can be nearly black with a few lights in them. Only the corner markers need their light strip.

## The points (modules)

![What is read in each point, and shapes that work or fail](images/element-points.png)

**What they are for:** each one carries a single bit.

**What is measured:** one pixel in the exact middle. Only OpenCV averages over the whole square.

**So you can** use any shape that covers the middle. 0.6 wide is enough, or 0.8 if the code will be shown small. You can also shift points by up to 0.2 if they are at least 0.8 wide. **But don't** shift them by 0.4, or make them small *and* shifted.

**Scanners miss the middle a little, too.** In our simulated photos, ZXing typically read 0.06 to 0.16 points beside it, and up to about 0.3 for the worst points. The fewer camera pixels a point gets, the bigger the miss. This adds to your own shift: a dot 0.8 wide, shifted by 0.2, leaves about 0.2 for the scanner. `check.py` measures what is left for the whole code. If ZXing doesn't find the bottom-right small marker, it is a different story: then the grid can be off by several points in that corner.
