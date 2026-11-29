// Scans every frame: any visible text glyph box inside the top 160px / bottom 420px, or clipped by the frame edge?
const path = require('path'), fs = require('fs'), http = require('http');
const { chromium } = require('playwright');
const SRC = __dirname, TL = JSON.parse(fs.readFileSync(path.join(SRC, 'timeline.json')));
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.woff2': 'font/woff2' };
(async () => {
  const srv = http.createServer((q, r) => { const p = path.join(SRC, decodeURIComponent(q.url)); if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': MIME[path.extname(p)] }); fs.createReadStream(p).pipe(r); }).listen(0);
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await pg.addInitScript(tl => { window.TL = tl; }, TL);
  await pg.goto(`http://127.0.0.1:${srv.address().port}/scene/index.html`); await pg.evaluate(() => window.sceneReady);
  const bad = [], total = TL.fps * TL.duration; let minY = 1e9, maxY = 0, minFont = 1e9;
  for (let n = 0; n < total; n++) {
    const r = await pg.evaluate(n => {
      setFrame(n);
      const out = [];
      const walker = document.createTreeWalker(document.getElementById('stage'), NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const t = walker.currentNode; if (!t.textContent.trim()) continue;
        let el = t.parentElement, op = 1, hidden = false;
        for (let e = el; e; e = e.parentElement) { const cs = getComputedStyle(e); op *= +cs.opacity; if (cs.display === 'none' || cs.visibility === 'hidden') hidden = true; }
        if (hidden || op < 0.15) continue;
        const rg = document.createRange(); rg.selectNodeContents(t);
        for (const q of rg.getClientRects()) if (q.width > 1) out.push({ txt: t.textContent.trim().slice(0, 24), top: q.top, bottom: q.bottom, left: q.left, right: q.right, fs: parseFloat(getComputedStyle(el).fontSize), op, id: el.closest('[id]').id });
      }
      return out;
    }, n);
    for (const q of r) {
      // phone chrome/blurred-out phone text under the dimmer is ignored only if heavily dimmed
      if (q.id === 'card' && n < Math.floor(TL.cardIn * TL.fps + 0.5) + 4) continue; // card is mid-flight entering from below
      if (q.top < 160 || q.bottom > 1500 || q.left < 0 || q.right > 1080) bad.push({ n, ...q });
      minY = Math.min(minY, q.top); maxY = Math.max(maxY, q.bottom); minFont = Math.min(minFont, q.fs);
    }
  }
  console.log(`text boxes span y=${minY.toFixed(0)}..${maxY.toFixed(0)} (safe 160..1500); smallest font ${minFont}px`);
  if (bad.length) { console.log(`SAFE-AREA VIOLATIONS: ${bad.length}`); const g={}; for (const q of bad){const k=q.id+' | '+q.txt; (g[k]=g[k]||[]).push(q.n);} for (const k in g) console.log(k, 'frames', g[k][0]+'-'+g[k][g[k].length-1], 'n='+g[k].length); process.exitCode = 2; } else console.log('safe areas: OK, no text clipped');
  await b.close(); srv.close();
})();
