#!/usr/bin/env node
// Renders a project frame by frame with Playwright and pipes PNGs into ffmpeg.
//   node render.js <project>                     -> <project>/out/silent.mp4
//   node render.js <project> --stills 0.5,3.2    -> <project>/out/stills/t0.5.png ...
//   node render.js <project> --safe              -> prints text outside the safe zone, exit 2 if any
const http = require('http');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { chromium } = require('playwright');

const ENGINE = __dirname;
const args = process.argv.slice(2);
const PROJ = path.resolve(args[0] || '.');
const opt = k => { const i = args.indexOf(k); return i >= 0 ? (args[i + 1] ?? true) : null; };
const SPEC = JSON.parse(fs.readFileSync(path.join(PROJ, 'spec.json'), 'utf8'));
const TL = JSON.parse(fs.readFileSync(path.join(PROJ, 'out', 'timeline.json'), 'utf8'));
const OUT = path.join(PROJ, 'out');
const SAFE_TOP = 250, SAFE_BOTTOM = 420;

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2' };
function serve() {
  return new Promise(res => {
    const srv = http.createServer((req, rsp) => {
      const p = path.join(ENGINE, decodeURIComponent(req.url.split('?')[0]));
      if (!p.startsWith(ENGINE) || !fs.existsSync(p)) { rsp.writeHead(404); return rsp.end(); }
      rsp.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(rsp);
    }).listen(0, '127.0.0.1', () => res(srv));
  });
}

(async () => {
  const srv = await serve();
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.addInitScript(([s, t]) => { window.SPEC = s; window.TL = t; }, [SPEC, TL]);
  page.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 1; });
  await page.goto(`http://127.0.0.1:${srv.address().port}/scene.html`);
  await page.evaluate(() => window.sceneReady);
  await page.evaluate(() => Promise.all([document.fonts.load('900 80px Cairo', 'خلّص'), document.fonts.load('900 80px Cairo', 'khalas')]));
  if (!await page.evaluate(() => document.fonts.check('900 80px Cairo', 'خلّص khalas'))) throw new Error('Cairo font did not load');
  const shot = async t => { await page.evaluate(t => window.setTime(t), t); return page.screenshot({ type: 'png' }); };

  if (opt('--safe')) {
    const times = [];
    TL.beats.forEach(b => { for (const f of [0.55, 0.95]) times.push(+(b.t0 + (b.t1 - b.t0) * f).toFixed(2)); });
    let bad = 0;
    for (const t of times) {
      await page.evaluate(t => window.setTime(t), t);
      const issues = await page.evaluate(([a, b]) => window.safeZoneIssues(a, b), [SAFE_TOP, SAFE_BOTTOM]);
      for (const i of issues) { bad++; console.log(`t=${t}s  "${i.text}"  box y ${i.top}-${i.bottom} x ${i.left}-${i.right}`); }
    }
    console.log(bad ? `SAFE ZONE: ${bad} problem(s)` : `SAFE ZONE: ok (${times.length} moments checked)`);
    if (bad) process.exitCode = 2;
  } else if (opt('--stills')) {
    if (args.includes('--cover')) await page.evaluate(() => document.body.classList.add('cover'));
    const dir = path.join(OUT, 'stills');
    fs.mkdirSync(dir, { recursive: true });
    for (const t of String(opt('--stills')).split(',').map(Number)) {
      fs.writeFileSync(path.join(dir, `t${t.toFixed(1)}.png`), await shot(t));
    }
  } else {
    const outFile = path.join(OUT, 'silent.mp4');
    const total = Math.round(TL.fps * TL.duration);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(TL.fps), '-c:v', 'png', '-i', '-',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(TL.fps), '-movflags', '+faststart', outFile],
      { stdio: ['pipe', 'inherit', 'inherit'] });
    const done = new Promise((res, rej) => ff.on('close', c => c === 0 ? res() : rej(new Error('ffmpeg exit ' + c))));
    for (let n = 0; n < total; n++) {
      const buf = await shot(n / TL.fps);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (n % 150 === 0) console.log(`  frame ${n}/${total}`);
    }
    ff.stdin.end();
    await done;
    console.log('  wrote', path.relative(process.cwd(), outFile));
  }
  await browser.close();
  srv.close();
})().catch(e => { console.error(e); process.exit(1); });
