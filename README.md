# Creative QR Bending: How far can we push QR Codes creatively while still scanning?

Inspired by [this talk by Lyra Rebane at the 40C3](https://media.ccc.de/v/40c3-2813-youre-telling-me-a-qr-coded-this), I embarked on a little late-night vibe coding adventure with Claude to see how far I could push QR codes creatively. Most of the codes here link to the website of an electric truck-charging startup I'm part of, so that is a theme you will see throughout all images here.  
I still felt like there were such cool results and the workflow developed is worth sharing.

<p align="center">
  <img src="gallery/depotcharge_qr_they_didnt_hear_it_coming_sheep.png" width="600" alt="Seen from above at night: an electric truck lights up a flock of sheep on the road. The whole picture is a QR code."><br>
  <em>&quot;They didn't hear it coming&quot;<br>An electric truck pushes through a flock of sheep at night<br> Yes, this scans.</em>
</p>

<table align="center">
  <tr>
    <td align="center" valign="top"><img src="docs/images/sheep-dots.png" width="400" alt="The same picture with a light or dark dot in the middle of every point, and red dots where the picture differs from the code"><br><em>What the scanner looks at<br>(red: sacrificed)</em></td>
    <td align="center" valign="top"><img src="docs/images/sheep-code.png" width="400" alt="The same code as a classic black and white QR code"><br><em>The standard QR code underneath<br>Note how close it is to the final image</em></td>
  </tr>
</table>

### [At the bottom, you can find the gallery of many examples](#the-gallery)

## Why does this work

QR Codes are more flexible than people realize.
- **Large parts of these QR codes are filler.** The data, usually a web address, is short, and scanners never check the rest. By intentionally selecting a QR-size that is larger than necessary, and the smallest error correction level, we have a lot of filler. We can then choose the filler until the code looks like the picture we want to draw. And by clever tricks, we can also partly choose the content of the error-correction area.
- **Scanners read only the middle of each point.** Whatever is drawn around it is free, so points can become sheep, waves or lines of text.
- **Only light and dark count.** Colours are free to choose as long as the contrast still works.
- **Much of the standard can be ignored.** E.g. the shape of the corner-elements is surprisingly flexible. Almost no reader actually checks the alternating timing pattern on the left and the top, so those pixels are free to change. Even the extra alignment markers on larger codes barely matter, except for the bottom-right one.
- **Codes can repair themselves, up to a point.** We can intentionally sacrifice some points thanks to the error handling in the QR codes. We leave enough room for reading mistakes of the camera to still scan the code fast.

<p align="center">
  <img src="examples/newspaper.svg" width="400" alt="A newspaper with the title QR Bending and the headline: Man bends code, phone reads it anyway. The whole picture is a QR code."><br>
  <em>&quot;QR Bending&quot;<br>Leads here; the code that generated this is in <a href="examples">examples</a></em>
</p>

If you are interested in the details, you can read the docs:
- [Everything that makes codes fail](docs/scanning.md)
- [What each part of a QR code does, and how far you can bend it](docs/elements.md)
- [What you can bend for Apple's scanners](docs/apple.md) (measured on a Mac, spot-checked on one iPhone)

## Inspirations and related work

- [youre telling me a QR coded this?](https://media.ccc.de/v/40c3-2813-youre-telling-me-a-qr-coded-this) by lyra rebane: the talk that started this. There are [slides](https://lyra.horse/slides/#2026-congress-qr) and a [QR code workshop](https://lyra.horse/tools/qr/) to play with.
- [QArt Codes](https://research.swtch.com/qart) by Russ Cox: the idea of choosing the filler so that the code shows a picture.
- [DrawOnQR](https://www.noel-friedrich.de/hqr/drawonqr/) by Noel Friedrich: draw on a code and watch how much damage each block takes.
- You can also find a lot of stable diffusion based QR artwork on the internet, but that doesn't get close in my opinion ;)

### QR Code Readers and libraries
- [Binary Eye](https://github.com/markusfisch/BinaryEye) and [QR Scanner (PFA)](https://github.com/SecUSo/privacy-friendly-qr-scanner): the most forgiving and the strictest app we tested with.
- [ZXing](https://github.com/zxing/zxing) and [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp): the scanner libraries whose source code taught us what a scanner really needs.

Licences and details are in [CREDITS.md](CREDITS.md).

## The workflow for creating these

The following worked well for designing these codes:

1. **Find a concept.** Either play with the code openly, so that people think "that can't work", or hide it in a picture until nobody sees it. The [design guide](docs/design-guide.md) covers ideas, tools and AI reviews.
2. **Solve the code.** Generate a QR code that already is close to what the image should be.
3. **Draw over it.** The middle of each point has to stay light or dark, the rest is free. We combined code that draws vector shapes, shapes edited by hand, a diffusion model and a painting program.
4. **Simulate the scanner apps.** Using the big open-source libraries; with blur, bloom and exposure variations, to understand how robust the current drawing is to scan.
5. **Iterate.** Find the weak spots and fix them; re-do the code solving and improve the image step-by-step.


## What this repo provides

### Documentation, for humans and AI
- [docs/scanning.md](docs/scanning.md) to explain exactly how scanners work and what makes codes fail
- [docs/elements.md](docs/elements.md) showing the elements a QR code consists of and how much we can bend each according to our tests
- [docs/design-guide.md](docs/design-guide.md) a good guideline and workflow esp. for AI to get creative with this

### Tooling

The tools are vibe coded in Python (3.10 or newer) and follow the workflow above: solve, draw, check, simulate.

```sh
pip install .
python -m creative_qr_bending.zxing   # optional, needs a Java JDK: sets up the strict ZXing scanner
```

SVG files and the newspaper example also need the [Cairo](https://www.cairographics.org/) library.

**1. Turn a picture into a code.** Simple, bold black and white pictures work best. The result is a good start to draw over.

```sh
python examples/picture_to_code.py picture.png https://example.com code.png
```

A higher `--version` gives more and smaller points: finer detail, but harder to scan.

**2. Check your drawing.** This counts the wrong bytes in each block. The map shows which spots to fix.

```sh
python -m creative_qr_bending.check code.png --map map.png
```

It also tells you which of these levels the code reaches, and what is missing for the next one:

| Level | Good for |
|---|---|
| **strict** | something that must work even on the worst scanners |
| **balanced** (default) | modern phones, still works for most people, but the rules are bent a little further |
| **loose** | showpieces, where scannability can suffer a little for the show |

The codes in this gallery sit between balanced and loose.  
[What the levels mean, and how we chose them](docs/scanning.md#strict-balanced-or-loose)

**3. Simulate the scanner apps.** This imitates screen, camera and app. `--why` shows where it fails. Most of it needs the ZXing setup from above.

```sh
python -m creative_qr_bending.phone code.png --why
```

**4. Try other QR libraries.** Those that aren't installed are skipped.

```sh
python -m creative_qr_bending.readers code.png
```

The simulation is good at normal size and unreliable for small codes, so a real phone is always recommended as a final test. [Our own phone results](data) are included.

**To build your own artwork in Python,** start with these:

- [`examples/newspaper.py`](examples/newspaper.py): a complete piece, from the first line to the finished newspaper. Its code leads to this repo.
- [`creative_qr_bending/solve.py`](creative_qr_bending/solve.py): the solver. You say which points should be dark or light and how important each one is, and it finds a working code.
- [`creative_qr_bending/presets.py`](creative_qr_bending/presets.py): the current values behind strict, balanced and loose (to be tuned)


### [Data](data)

Some data collected on different apps, what they scan well and where they fail.

[scanner_test/](scanner_test/) is a web page that finds out in a few minutes which changes to a QR code your own scanner app can cope with.

### License 
Everything here is [MIT licensed](LICENSE), except the Depotcharge logo and name, and the pictures that show the logo. [Details](LICENSE-ARTWORK.md)

## The Gallery

Some examples that show the breadth of how QR codes can hide or be stylized.
Basically all ideas were generated by Claude.
Some of the final versions came out very quickly, others required many iterations to realize the refinement I wanted.  
On the animated ones: Yes, every frame scans!

<table align="center">
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_first_snow_at_the_shared_depot.png" width="400" alt="First snow at the shared depot"><br><em>First snow at the shared depot</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_ocean_dusk.png" width="400" alt="Ocean, dusk"><br><em>Ocean, dusk</em></td>
  </tr>
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_windscreen_wiper.gif" width="400" alt="Windscreen wiper"><br><em>Windscreen wiper</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_europe_at_night.png" width="400" alt="Europe at night"><br><em>Europe at night</em></td>
  </tr>
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_moonlit_pass_mountains.png" width="400" alt="Moonlit pass"><br><em>Moonlit pass</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_liquid.png" width="400" alt="Liquid"><br><em>Liquid</em></td>
  </tr>
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_magnet_iron_filings_static.png" width="400" alt="Magnet, static"><br><em>Magnet, static</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_magnet_iron_filings_thick_lines.gif" width="400" alt="Magnet, animated"><br><em>Magnet, animated</em></td>
  </tr>
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_night_shift_truck.png" width="400" alt="Night shift"><br><em>Night shift</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_raked_sand.png" width="400" alt="Raked sand"><br><em>Raked sand</em></td>
  </tr>
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_nothing_but_the_bolt.png" width="400" alt="Nothing but the bolt"><br><em>Nothing but the bolt</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_circuit.png" width="400" alt="Circuit"><br><em>Circuit</em></td>
  </tr>
  <tr>
    <td align="center"><img src="gallery/depotcharge_qr_newspaper.png" width="400" alt="Newspaper"><br><em>Newspaper</em></td>
    <td align="center"><img src="gallery/depotcharge_qr_ripple_water.png" width="400" alt="Ripple"><br><em>Ripple</em></td>
  </tr>
</table>
