#!/usr/bin/env node
// Renders the scene frame-by-frame with Playwright/Chromium and pipes PNGs into ffmpeg.
// Usage:
//   node render.js                          -> ../out/khalas_reel_silent.mp4
//   node render.js --frames 3,30,90 --dir X -> PNG stills only (for previews)
const http = require('http');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { chromium } = require('playwright');

const SRC = __dirname;
const OUT = path.resolve(SRC, '..', 'out');
const TL = JSON.parse(fs.readFileSync(path.join(SRC, 'timeline.json'), 'utf8'));
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.woff2': 'font/woff2' };
function serve() {
  return new Promise(res => {
    const srv = http.createServer((req, rsp) => {
      const p = path.join(SRC, decodeURIComponent(req.url.split('?')[0]));
      if (!p.startsWith(SRC) || !fs.existsSync(p)) { rsp.writeHead(404); return rsp.end(); }
      rsp.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(rsp);
    }).listen(0, '127.0.0.1', () => res(srv));
  });
}

(async () => {
  const srv = await serve();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: TL.width, height: TL.height }, deviceScaleFactor: 1 });
  await page.addInitScript(tl => { window.TL = tl; }, TL);
  page.on('pageerror', e => { console.error('PAGE ERROR', e); process.exitCode = 1; });
  await page.goto(`http://127.0.0.1:${srv.address().port}/scene/index.html`);
  await page.evaluate(() => window.sceneReady);
  const fontOK = await page.evaluate(() => document.fonts.check('800 84px Cairo', 'خلاص'));
  if (!fontOK) throw new Error('Cairo font not loaded');

  const total = Math.round(TL.fps * TL.duration);
  const shot = async n => { await page.evaluate(n => window.setFrame(n), n); return page.screenshot({ type: 'png' }); };

  if (opt('--frames')) {
    const dir = path.resolve(opt('--dir', path.join(OUT, 'frames')));
    fs.mkdirSync(dir, { recursive: true });
    for (const n of opt('--frames').split(',').map(Number)) {
      fs.writeFileSync(path.join(dir, `f${String(n).padStart(3, '0')}.png`), await shot(n));
    }
  } else {
    fs.mkdirSync(OUT, { recursive: true });
    const outFile = opt('--out', path.join(OUT, 'khalas_reel_silent.mp4'));
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(TL.fps), '-c:v', 'png', '-i', '-',
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-r', String(TL.fps),
      '-movflags', '+faststart', outFile], { stdio: ['pipe', 'inherit', 'inherit'] });
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg ' + c))));
    for (let n = 0; n < total; n++) {
      const buf = await shot(n);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (n % 30 === 0) process.stdout.write(`frame ${n}/${total}\n`);
    }
    ff.stdin.end();
    await done;
    console.log('wrote', outFile);
  }
  await browser.close();
  srv.close();
})().catch(e => { console.error(e); process.exit(1); });
