// usage: node shot.js out_dir t1 t2 ...   — screenshots of the page at given times (for checking)
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const [out, ...ts] = process.argv.slice(2); require('fs').mkdirSync(out, { recursive: true });
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.log('console:', m.text()); }); p.on('pageerror', e => console.log('pageerror:', e.message));
  await p.goto('file://' + path.join(__dirname, 'khalas_promo.html') + '?render=1');
  await p.waitForFunction(() => window.__ready, null, { timeout: 20000 });
  for (const t of ts) { await p.evaluate(t => renderAt(t), +t); await p.screenshot({ path: `${out}/t${(+t).toFixed(2)}.png` }); }
  await b.close();
})();
