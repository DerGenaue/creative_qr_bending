# Creative QR Bending: How far can we push QR Codes creatively while still scanning?

Inspired by [this talk by Lyra Rebane at the 40C3](https://media.ccc.de/v/40c3-2813-youre-telling-me-a-qr-coded-this), I embarked on a little late-night vibe coding adventure with Claude to see how far I could push QR codes creatively. All of the codes here link to the website of an electric truck-charging startup I'm working at, so they all follow this theme, but I felt like there were such cool ideas and the workflow developed is worth sharing.

<!-- Demo image -->

## Why does this work

- **Most of a QR code is filler.** Your data, usually a web address, is short, and scanners never check the rest. So we choose the filler until the code looks like the picture. Your data stays exactly the same.
- **Scanners read only the middle of each point.** Whatever is drawn between the middles is free, so points can become sheep, waves or lines of text.
- **Only light and dark count.** Colours are up to you.
- **Much of the standard can be ignored.** The dotted lines and most of the small markers can be drawn over. The three corners have to stay, but they can be a moon, a wheel or a flower.
- **Codes can repair themselves, up to a point.** What counts is not how many points are wrong, but how many bytes are wrong in the weakest block.

The long version, with everything that makes codes fail: [How it works, and why codes fail](docs/scanning.md)

What each part of a QR code does, and how far you can bend it: [The elements of a QR code](docs/elements.md)

## Inspirations and related work

- [youre telling me a QR coded this?](https://media.ccc.de/v/40c3-2813-youre-telling-me-a-qr-coded-this) by lyra rebane: the talk that started this. There are [slides](https://lyra.horse/slides/#2026-congress-qr) and a [QR code workshop](https://lyra.horse/tools/qr/) to play with.
- [QArt Codes](https://research.swtch.com/qart) by Russ Cox: the idea of choosing the filler so that the code shows a picture.
- [DrawOnQR](https://www.noel-friedrich.de/hqr/drawonqr/) by Noel Friedrich: draw on a code and watch how much damage each block takes.

### QR Code Readers and libraries
- [Binary Eye](https://github.com/markusfisch/BinaryEye) and [QR Scanner (PFA)](https://github.com/SecUSo/privacy-friendly-qr-scanner): the most forgiving and the strictest app we tested with.
- [ZXing](https://github.com/zxing/zxing) and [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp): the scanner libraries whose source code taught us what a scanner really needs.

Licences and details are in [CREDITS.md](CREDITS.md).

## The workflow in our repo

1. **Find a concept.** Either play with the code openly, so that people think "that can't work", or hide it in a picture until nobody sees it. One sentence says what a stranger sees. The [design guide](docs/design-guide.md) covers ideas, tools and reviews.
2. **Solve the code.** The solver finds a working code that follows your picture.
3. **Draw over it.** The middle of each point has to stay light or dark, the rest is free. We combined code that draws vector shapes, shapes edited by hand, a diffusion model and a painting program. The design guide explains [when to use which](docs/design-guide.md#3-a-different-tool-for-each-part).
4. **Find the weak spots** and fix them.
5. **Choose how strict to be**, and check the code against it: strict, balanced or loose.
6. **Simulate the scanner apps**, then try real phones. The simulation is good at normal size and unreliable for small codes.

```sh
pip install .
python -m creative_qr_bending.zxing   # optional, needs Java: sets up the strict scanner

python examples/picture_to_code.py picture.png https://example.com code.png
python -m creative_qr_bending.check code.png --map map.png
python -m creative_qr_bending.phone code.png --why
python -m creative_qr_bending.readers code.png
```

`check` puts a code into one of three levels, and says what is missing for the next one:

- **strict:** robust for all five libraries we test. For print, signs, and anything that has to work for everybody.
- **balanced:** modern phones. The default.
- **loose:** showpiece. For pictures that are shown large.

Whatever the level, a real phone is the final test. [What the levels mean, and how we chose them](docs/scanning.md#strict-balanced-or-loose)

| | |
|---|---|
| [`examples/picture_to_code.py`](examples/picture_to_code.py) | turns any black and white picture into a code for your address |
| [`examples/newspaper.py`](examples/newspaper.py) | a complete piece, from the first line to the finished newspaper |
| [`creative_qr_bending/solve.py`](creative_qr_bending/solve.py) | the solver |
| [`creative_qr_bending/check.py`](creative_qr_bending/check.py) | counts wrong bytes per block, marks the weak spots and shows the level |
| [`creative_qr_bending/presets.py`](creative_qr_bending/presets.py) | the values behind strict, balanced and loose |
| [`creative_qr_bending/phone.py`](creative_qr_bending/phone.py) | imitates screen, camera and scanner apps |
| [`creative_qr_bending/readers.py`](creative_qr_bending/readers.py) | tries other QR libraries, as far as they are installed |
| [`data/`](data) | our results on a real phone |

The code is MIT licensed. The pictures, the logo and the name are [not](LICENSE-ARTWORK.md).

## The Gallery

<!-- To be filled -->
