# Credits

Nothing below is copied into this repository. We learned from it, use it as a library, or tested with it.

## Ideas

- **QArt Codes** by Russ Cox: choosing the free bits of a QR code so that it shows a picture. [Article](https://research.swtch.com/qart), [code](https://github.com/rsc/qr/tree/master/qart) (BSD 3-clause). Our solver is written from scratch and puts the free data after the end mark, so the address stays clean.
- **youre telling me a QR coded this?**, a talk by lyra rebane ([lyra.horse](https://lyra.horse)) at 40C3, December 2026: what else can be bent in a QR code. [Recording](https://media.ccc.de/v/40c3-2813-youre-telling-me-a-qr-coded-this).
- **[DrawOnQR](https://www.noel-friedrich.de/hqr/drawonqr/)** by Noel Friedrich: shows how much damage each block takes while you draw on a code.

## Readers

- [ZXing](https://github.com/zxing/zxing) (Apache License 2.0): downloaded from Maven Central by `python -m creative_qr_bending.zxing`, not included here. `creative_qr_bending/java/Bench.java` is our own program that calls it.
- [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) (Apache License 2.0): installed as a Python package.
- [Binary Eye](https://github.com/markusfisch/BinaryEye) by Markus Fisch (MIT): the most forgiving app we tested. The simulation uses its reader settings, not its code.
- [QR Scanner (PFA)](https://github.com/SecUSo/privacy-friendly-qr-scanner) by the SecUSo research group (GPL-3.0): the strictest app we tested. The simulation imitates its behaviour; no code of it is used or included.
- [zxing-js](https://github.com/zxing-js/library), [jsQR](https://github.com/cozmo/jsQR), [zbar-wasm](https://github.com/undecaf/zbar-wasm), [html5-qrcode](https://github.com/mebjas/html5-qrcode), [qr-scanner](https://github.com/nimiq/qr-scanner), [qr](https://github.com/paulmillr/qr) [zbar](https://github.com/mchehab/zbar) through [pyzbar](https://github.com/NaturalHistoryMuseum/pyzbar), [quirc](https://github.com/dlbeer/quirc) and OpenCV's WeChat reader: optional, `creative_qr_bending/readers.py` uses them if you have installed them.

## Picture tools

Used for some of our pictures. Neither the tools nor scripts for them are included here.

- [MyPaint](https://www.mypaint.app): the painting program we controlled by script.
- [SDXL-Lightning](https://huggingface.co/ByteDance/SDXL-Lightning) by ByteDance, and for early tests DreamShaper 8 with the QR Monster ControlNet by Monster Labs, run with [Diffusers](https://github.com/huggingface/diffusers). The models have their own licences.

## Libraries and fonts

- [NumPy](https://numpy.org) (BSD 3-clause), [Pillow](https://python-pillow.github.io) (MIT-CMU), [OpenCV](https://opencv.org) (Apache License 2.0), [CairoSVG](https://cairosvg.org) (LGPL-3.0), [pytest](https://pytest.org) (MIT)
- The title of the newspaper example is set in [Bevan](https://github.com/googlefonts/BevanFont) and then bent, its headlines in Liberation Serif Bold ([Liberation Fonts](https://github.com/liberationfonts)). Both fonts are under the SIL Open Font License 1.1. `examples/assets/` holds the outlines of these three lines, not the fonts.

QR Code is a registered trademark of DENSO WAVE INCORPORATED.
