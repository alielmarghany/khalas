// Safe-area + clipping check. Samples the timeline at 10 fps; for every visible text run it verifies
//  (1) inside the safe area (60px sides, top 200px, bottom 340px), (2) not clipped by an overflow:hidden ancestor,
//  (3) every element with Arabic text has line-height >= 1.5.
// Decorative elements (data-deco) are skipped. Only issues that persist >= 0.4s are reported (ignores entrance motion).
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  await p.goto('file://' + path.join(__dirname, 'khalas_promo.html') + '?render=1'); await p.waitForFunction(() => window.__ready);
  const issues = {};
  const dur = await p.evaluate(() => CONFIG.video.duration);
  for (let t = 0; t <= dur; t = +(t + 0.1).toFixed(2)) {
    const found = await p.evaluate(t => {
      renderAt(t); const S = CONFIG.layout.safe, W = 1080, H = 1920, out = [];
      const eff = e => { let o = 1; for (let x = e; x && x.nodeType === 1; x = x.parentElement) { const cs = getComputedStyle(x); if (cs.display === 'none' || cs.visibility === 'hidden') return 0; o *= +cs.opacity; if (x.dataset && x.dataset.deco) return 0; } return o; };
      const tw = document.createTreeWalker(document.getElementById('stage'), NodeFilter.SHOW_TEXT);
      for (let n; (n = tw.nextNode());) {
        const s = n.textContent.trim(); if (!s || s === '.') continue;
        const e = n.parentElement; if (e.closest('.hl-meas')) continue;
        const o = eff(e); if (o < 0.6) continue;
        const r = document.createRange(); r.selectNodeContents(n); const rects = [...r.getClientRects()].filter(q => q.width > 0);
        const id = s.slice(0, 40);
        for (const q of rects) {
          if (q.left < S.side - 1 || q.right > W - S.side + 1 || q.top < S.top - 1 || q.bottom > H - S.bottom + 1) out.push(['SAFE', id, `[${q.left|0},${q.top|0} → ${q.right|0},${q.bottom|0}]`]);
          for (let a = e; a && a.id !== 'stage'; a = a.parentElement) { const cs = getComputedStyle(a); if (cs.overflow === 'hidden' || cs.overflowX === 'hidden' || cs.overflowY === 'hidden') { const ar = a.getBoundingClientRect();
              if (q.left < ar.left - 1 || q.right > ar.right + 1 || q.top < ar.top - 1 || q.bottom > ar.bottom + 1) { out.push(['CLIP', id, `${a.className}`]); break; } } }
        }
        if (/[؀-ۿ]/.test(s)) { const cs = getComputedStyle(e); const lh = parseFloat(cs.lineHeight) / parseFloat(cs.fontSize); if (!(lh >= 1.49)) out.push(['LINEHEIGHT', id, cs.lineHeight + ' / ' + cs.fontSize]); }
      }
      return out;
    }, t);
    for (const [k, id, info] of found) { const key = k + '|' + id; (issues[key] = issues[key] || { k, id, info, ts: [] }).ts.push(t); }
  }
  let bad = 0;
  for (const v of Object.values(issues)) {
    // longest consecutive run
    let best = 0, run = 1; for (let i = 1; i < v.ts.length; i++) { if (Math.abs(v.ts[i] - v.ts[i - 1] - 0.1) < 0.01) run++; else { best = Math.max(best, run); run = 1; } } best = Math.max(best, run);
    if (best < 4) continue; bad++;
    console.log(`${v.k.padEnd(10)} ${v.id.padEnd(42)} ${v.info}  t=${v.ts[0]}–${v.ts[v.ts.length - 1]}`);
  }
  console.log(bad ? `\n${bad} issue(s)` : 'OK: all text inside safe area, no clipping, Arabic line-height ≥ 1.5');
  await b.close(); process.exit(bad ? 1 : 0);
})();
