// Deterministic render: Playwright sets t = frame/fps, screenshots, pipes PNGs to ffmpeg.
// usage: node render.js [--workers 4] [--from 0] [--to 46]      → build/video.mp4 (silent) + build/cues.json
const { chromium } = require('playwright'); const { spawn } = require('child_process'); const fs = require('fs'), path = require('path');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? +process.argv[i + 1] : d; };
const BUILD = path.join(__dirname, 'build'); fs.mkdirSync(BUILD, { recursive: true });
const URL = 'file://' + path.join(__dirname, 'khalas_promo.html') + '?render=1';
(async () => {
  const browser = await chromium.launch();
  const probe = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await probe.goto(URL); await probe.waitForFunction(() => window.__ready);
  const { fps, duration, width, height } = await probe.evaluate(() => CONFIG.video);
  fs.writeFileSync(path.join(BUILD, 'cues.json'), JSON.stringify(await probe.evaluate(() => __cues()), null, 1));
  await probe.close();
  const f0 = Math.round(arg('from', 0) * fps), f1 = Math.round(arg('to', duration) * fps), N = f1 - f0, WK = arg('workers', 4);
  const per = Math.ceil(N / WK), t0 = Date.now(); let done = 0;
  const segs = await Promise.all(Array.from({ length: WK }, async (_, w) => {
    const a = f0 + w * per, b = Math.min(f1, a + per); if (a >= b) return null;
    const out = path.join(BUILD, `seg${w}.mp4`);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-bf', '2', '-g', String(fps * 2), '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const page = await browser.newPage({ viewport: { width, height } });
    await page.goto(URL); await page.waitForFunction(() => window.__ready);
    for (let f = a; f < b; f++) {
      await page.evaluate(t => renderAt(t), f / fps);
      const buf = await page.screenshot({ type: 'png' });
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (++done % 60 === 0) process.stdout.write(`\r${done}/${N} frames  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end(); await new Promise((r, j) => ff.on('close', c => c ? j(new Error('ffmpeg ' + c)) : r()));
    await page.close(); return out;
  }));
  await browser.close();
  const list = path.join(BUILD, 'segs.txt'); fs.writeFileSync(list, segs.filter(Boolean).map(s => `file '${s}'`).join('\n'));
  await new Promise((r, j) => spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', path.join(BUILD, 'video.mp4')], { stdio: 'inherit' }).on('close', c => c ? j(c) : r()));
  segs.filter(Boolean).forEach(s => fs.unlinkSync(s));
  console.log(`\nvideo: build/video.mp4  (${N} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s)`);
})();
