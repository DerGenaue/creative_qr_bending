# The scanner test page

This page finds out which changes to a QR code a scanner app can cope with: round corner markers, missing small markers, tiny points, inverted codes and so on. It shows one test code at a time. You point a phone at it and say whether the phone read it. From your answers, the page chooses the next code, so that each one tells it as much as possible.

Most of our phone results for plain test codes in [data/](../data/README.md) come from it. The words for the parts of a code are explained in [the elements of a QR code](../docs/elements.md).

## How to run a test

1. Download this folder and open `index.html` in a browser on a computer. It needs no internet, no account and no installation.
2. Fill in the phone model and the app, including its version if you know it. Turn the screen brightness up.
3. Point the phone at the code. If a link appears, compare its first three characters with the yellow box. Don't open the link, it leads nowhere.
4. Press **Reads at once** (R), **Takes a while** (W) or **Does not read** (N). The next code comes by itself.
5. Press **Stop and see results** whenever you like, then **Download results (CSV)**.

About five minutes answer most of the main questions. Our own tests had 52 to 105 codes per app and took 4 to 9 minutes each.

Your answers stay in your browser, and nothing is sent anywhere. You can close the page and continue later. Clearing the browser's data deletes them, so download the CSV file first.

Some codes are plain, to check that the set-up still works. Others are damaged so badly that no scanner can read them, to check the answers.

## What the result means

- **It holds for one person, one phone, one app and one screen.** Another phone or an update of the app can behave differently.
- **It is not a success rate.** The page prefers codes whose result is hard to predict, often near the limit of the app. So don't compare the share of read codes between apps, only single changes.
- **Most changes are tried only once or twice.** One miss can also be a shaky hand or a reflection.
- **The codes are perfect apart from their changes.** A picture has many small weaknesses at once, and they add up.
- **"Behaves most like ZXing"** is only a likeness. It doesn't prove that the app uses that library.

## Adding your results to data/

The CSV file has the same columns and wording as `data/phone_live_codes.csv`. They are described in [data/README.md](../data/README.md).

- There is no column for the phone, and our table covers only one. So please add your file next to ours under its own name, for example `data/phone_live_codes_iphone_15.csv`, and don't mix the two.
- Say in your pull request which phone, system version, app versions and screen you used. **Copy a summary as text** gives you most of that.
- "Not sure" answers are left out of the file, and their number in `order` is skipped. Answers you took back are left out too.
- The file contains no time of day and nothing about your browser. It does contain the name you typed for the app, and the file name contains the phone model and the date.

## Where the first guesses come from

`priors.js` says how seven open-source libraries coped with each change: zxing-cpp, ZXing, jsQR, zbar, WeChat, OpenCV and quirc. We measured that with simulated photos, three tries of four photos for each code.

The page uses these numbers to choose the next code and to name the most similar library. They don't count as answers: what the page says an app can read comes only from your answers.

## The files

| File | What it does |
|---|---|
| `index.html`, `app.js` | the page |
| `codes.js` | makes the QR codes and their changes |
| `engine.js` | chooses the next code and draws the conclusions |
| `priors.js` | the first guesses |
| `csv.js` | writes the CSV file |
