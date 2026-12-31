// Runs the JavaScript QR readers for readers.py. Input: frames of [int32 width, int32 height, RGB bytes] (little endian).
// Output: first a line with the readers that are installed, then one JSON line per frame {reader: text or null}.
// Call: node readers.mjs <folder that contains node_modules> <reader,reader,...>
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
const [, , folder, wanted] = process.argv;
const need = createRequire(join(folder, 'x.js'));
const packed = (name, path) => join(folder, 'node_modules', name, path);

function zxing(Z) {
  // the same steps as BrowserQRCodeReader and html5-qrcode: grey, local threshold, normal effort
  return (rgba, w, h) => {
    const grey = new Uint8ClampedArray(w * h);
    for (let i = 0; i < grey.length; i++) grey[i] = (306 * rgba[4 * i] + 601 * rgba[4 * i + 1] + 117 * rgba[4 * i + 2]) >> 10;
    const hints = new Map([[Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.QR_CODE]]]);
    const reader = new Z.MultiFormatReader();
    return reader.decode(new Z.BinaryBitmap(new Z.HybridBinarizer(new Z.RGBLuminanceSource(grey, w, h))), hints).getText();
  };
}

const make = {
  jsqr: () => {
    const m = need('jsqr'), read = m.default ?? m;
    return (rgba, w, h) => read(rgba, w, h)?.data ?? null; // default: tries inverted too
  },
  'zxing-js': () => zxing(need('@zxing/library')),
  'html5-qrcode': () => zxing(need(packed('html5-qrcode', 'third_party/zxing-js.umd.js'))),
  'qr-scanner': async () => {
    // the package only ships its reader as a browser worker; run that worker's own code here
    let source;
    const box = { URL: { createObjectURL: (b) => b.text }, Blob: class { constructor(p) { this.text = p[0]; } }, Worker: class { constructor(t) { source = t; } } };
    const file = readFileSync(packed('qr-scanner', 'qr-scanner-worker.min.js'), 'utf8').replace('export const createWorker=', 'const createWorker=');
    new Function('URL', 'Blob', 'Worker', file.replace(/\/\/# source.*$/s, '') + '\n;createWorker()')(box.URL, box.Blob, box.Worker);
    let answer;
    const self = { postMessage: (m) => { answer = m.data; }, close() {} };
    new Function('self', source)(self);
    return (rgba, w, h) => { self.onmessage({ data: { id: 1, type: 'decode', data: { data: rgba, width: w, height: h } } }); return answer; };
  },
  'zbar-wasm': async () => {
    const z = await import(pathToFileURL(packed('@undecaf/zbar-wasm', 'dist/main.mjs')));
    return async (rgba, w, h) => (await z.scanRGBABuffer(rgba.buffer, w, h)).filter((s) => s.typeName === 'ZBAR_QRCODE').map((s) => s.decode())[0] ?? null;
  },
  'paulmillr-qr': async () => {
    const m = await import(pathToFileURL(packed('qr', 'decode.js')));
    return (rgba, w, h) => m.default({ data: rgba, width: w, height: h });
  },
};

const ready = {}, missing = {};
for (const name of wanted.split(',')) {
  try { ready[name] = await make[name](); } catch (e) { missing[name] = String(e.message ?? e).split('\n')[0]; }
}
process.stdout.write(JSON.stringify({ ready: Object.keys(ready), missing }) + '\n');

let waiting = Buffer.alloc(0);
for await (const chunk of process.stdin) {
  waiting = Buffer.concat([waiting, chunk]);
  while (waiting.length >= 8) {
    const w = waiting.readInt32LE(0), h = waiting.readInt32LE(4), size = 8 + 3 * w * h;
    if (waiting.length < size) break;
    const rgb = waiting.subarray(8, size), result = {};
    for (const name in ready) {
      const rgba = new Uint8ClampedArray(4 * w * h);
      for (let i = 0; i < w * h; i++) { rgba[4 * i] = rgb[3 * i]; rgba[4 * i + 1] = rgb[3 * i + 1]; rgba[4 * i + 2] = rgb[3 * i + 2]; rgba[4 * i + 3] = 255; }
      try { result[name] = (await ready[name](rgba, w, h)) || null; } catch { result[name] = null; } // "not found" is an exception in several of them
    }
    waiting = waiting.subarray(size);
    process.stdout.write(JSON.stringify(result) + '\n');
  }
}
