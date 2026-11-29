/* Khalas reel — deterministic scene. Everything is a pure function of the frame index.
   window.setFrame(n) renders frame n; window.sceneReady resolves once fonts + measurements are done.
   Timing comes from timeline.json (injected as window.TL by render.js; fetched when previewed over http). */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const prog = (x, a, b) => clamp((x - a) / (b - a));
  const eOutCubic = t => 1 - Math.pow(1 - t, 3);
  const eInCubic = t => t * t * t;
  const eInOutCubic = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  const eOutBack = (t, s = 1.9) => 1 + (s + 1) * Math.pow(t - 1, 3) + s * Math.pow(t - 1, 2);
  const eOutExpo = t => t >= 1 ? 1 : 1 - Math.pow(2, -10 * t);
  // damped spring 0 -> 1 with overshoot; t in seconds
  const spring = (t, k = 7, w = 13) => t <= 0 ? 0 : 1 - Math.exp(-k * t) * Math.cos(w * t);

  let TL, FPS, F;
  const S = {}; // cached measurements

  function buildWords() {
    const box = $('#words');
    const W = TL.words;
    box.innerHTML = '';
    W.forEach((w, i) => {
      const span = document.createElement('span');
      span.className = 'w';
      span.dataset.i = i;
      const next = W[i + 1];
      const core = document.createElement('span');
      core.textContent = w.t;
      if (w.hl !== undefined) { core.className = 'hl'; core.dataset.hl = w.hl;
        // continue underline across spaces inside a multi-word phrase
        if (next && next.hl === w.hl && !w.p) core.textContent = w.t + ' ';
      }
      span.appendChild(core);
      const joined = w.hl !== undefined && next && next.hl === w.hl && !w.p;
      const tail = (w.p || '') + (next && !joined ? ' ' : '');
      if (tail) span.appendChild(document.createTextNode(tail));
      box.appendChild(span);
    });
  }

  function buildFx() {
    const fx = $('#fx');
    S.chips = TL.chips.map((txt, i) => {
      const c = document.createElement('div'); c.className = 'chip'; c.textContent = txt; fx.appendChild(c);
      const pts = [];
      for (let k = 0; k < 9; k++) { const p = document.createElement('div'); p.className = 'pt'; fx.appendChild(p); pts.push(p); }
      return { el: c, pts };
    });
  }

  function rectUnion(els) {
    let l = 1e9, t = 1e9, r = -1e9, b = -1e9;
    els.forEach(e => { const q = e.getBoundingClientRect(); l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom); });
    return { x: (l + r) / 2, y: (t + b) / 2, w: r - l, h: b - t };
  }

  function measure() {
    // 1) push-in origin: bubble center, phone untransformed, all words visible
    render(F(TL.scanStart) - 1);
    const ph = $('#phone').getBoundingClientRect(), mb = $('#msg').getBoundingClientRect();
    S.origin = `${mb.left + mb.width / 2 - ph.left}px 400px`;  // keeps the phone top clear of the hook while zooming
    // 2) chip start positions at the last pushed-in frame
    render(F(TL.whoosh) - 1);
    S.chipStart = TL.chips.map((_, i) => rectUnion($$(`#words .hl[data-hl="${i}"]`)));
    S.chipSize = S.chips.map(c => { const q = c.el.getBoundingClientRect(); return { w: q.width, h: q.height }; });
    const sl = $('#slot').getBoundingClientRect();
    S.slot = { x: 465 + 75, y: 655 + 75 };
  }

  function render(n) {
    const t = n / FPS;
    const at = s => (n - F(s)) / FPS;   // seconds since the frame-quantized event
    const loopP = eInOutCubic(prog(n, F(TL.loopBack), TL.fps * TL.duration - 1));
    const lpA = prog(loopP, 0, 0.5), lpB = prog(loopP, 0.5, 1);   // A: end screen out, B: opening frame back in

    /* ---- glow ---- */
    const blueIn = eInOutCubic(prog(t, 3.35, 3.85)) * (1 - lpB);
    const breathe = 1 + 0.035 * Math.sin(t * 2.4);
    $('#glowG').style.opacity = (1 - blueIn).toFixed(3);
    $('#glowG').style.transform = `scale(${breathe})`;
    $('#glowB').style.opacity = blueIn.toFixed(3);
    $('#glowB').style.transform = `scale(${breathe * (1 + 0.04 * eOutCubic(prog(t, 6, 6.6)))})`;

    /* ---- hook ---- */
    const hook = $('#hook');
    const slam = eOutCubic(prog(n, 0, 7));
    const shakeD = Math.max(0, 1 - n / 10);
    const sx = Math.sin(n * 2.7) * 14 * shakeD, sy = Math.cos(n * 3.3) * 8 * shakeD;
    const hookOut = eInCubic(prog(t, 3.15, 3.45));
    let hs = lerp(1.15, 1, slam) * (1 + 0.012 * Math.sin(t * 3.1));
    let hOp = 1 - hookOut, hy = -18 * hookOut;
    if (n >= F(TL.loopBack)) { hOp = lpB; hs = lerp(1.04, 1.12, lpB); hy = 0; }
    hook.style.opacity = hOp.toFixed(3);
    hook.style.transform = `translate(${sx}px, ${sy + hy}px) scale(${hs})`;

    /* ---- phone & chat ---- */
    const reset = n >= F(TL.loopBack) && loopP >= 0.5;   // swap to initial chat state while hidden under the dimmer
    const typingOn = n < F(TL.notif) || reset;
    const typing = $('#typing');
    typing.style.display = typingOn ? 'flex' : 'none';
    $$('#typing i').forEach((d, i) => { d.style.transform = `translateY(${-8 * Math.max(0, Math.sin(t * 11 - i * 0.9))}px)`; d.style.opacity = 0.55 + 0.45 * Math.max(0, Math.sin(t * 11 - i * 0.9)); });
    $('#sub').textContent = (n < F(TL.typeStart + TL.words.length * TL.wordStep) || reset) ? 'بتكتب…' : 'متصلة الآن';

    const msg = $('#msg');
    const popT = at(TL.notif);
    msg.style.display = (popT >= 0 && !reset) ? 'block' : 'none';
    let mScale = popT >= 0 ? lerp(0.55, 1, spring(popT, 9, 16)) : 0;
    let mOp = clamp(popT / 0.06);
    // dissolve at whoosh
    const dis = eOutCubic(prog(t, TL.whoosh, TL.whoosh + 0.13));
    mScale *= 1 - 0.12 * dis; mOp *= 1 - dis;
    msg.style.transform = `scale(${mScale})`;
    msg.style.opacity = mOp.toFixed(3);
    msg.style.filter = dis > 0 ? `blur(${10 * dis}px)` : 'none';

    $$('#words .w').forEach((w, i) => {
      w.classList.toggle('on', n >= F(TL.typeStart + i * TL.wordStep));
    });
    $$('#words .hl').forEach(h => {
      const d = at(TL.highlights[+h.dataset.hl]);
      const u = d >= 0 ? eOutCubic(clamp(d / 0.16)) : 0;
      const fl = d >= 0 ? Math.exp(-d * 7) : 0;
      h.style.backgroundSize = `${(u * 100).toFixed(1)}% 7px`;
      h.style.color = fl > 0.02 ? `rgb(255, ${Math.round(lerp(237, 214, fl))}, ${Math.round(lerp(239, 90, fl))})` : '';
      h.style.textShadow = fl > 0.02 ? `0 0 ${24 * fl}px rgba(255,201,51,${0.9 * fl})` : 'none';
    });
    // scan line
    const sp = prog(t, TL.scanStart, TL.scanEnd);
    const scan = $('#scan');
    scan.style.opacity = (sp > 0 && sp < 1) ? Math.min(1, Math.sin(Math.PI * sp) * 2.2).toFixed(3) : 0;
    scan.style.top = `${(eInOutCubic(sp) * 100).toFixed(2)}%`;

    // phone camera: push-in 2.0-3.2, sink 3.2-3.6, return on loop
    const phone = $('#phone');
    const push = 1 + TL.pushIn * eInOutCubic(prog(t, TL.scanStart, TL.scanEnd));
    const sink = eInOutCubic(prog(t, TL.whoosh + 0.06, TL.cardIn + 0.1)) * (1 - lpB);
    const drift = sink * 6 * Math.sin(t * 1.7);
    phone.style.transformOrigin = S.origin || '50% 70%';
    const pScale = lerp(push, 0.94, sink) * (n >= F(TL.loopBack) ? 1 : 1) ;
    phone.style.transform = `translateY(${160 * sink + drift}px) scale(${n >= F(TL.loopBack) ? lerp(0.94, 1, lpB) : pScale})`;
    phone.style.opacity = (1 - 0.72 * sink).toFixed(3);
    phone.style.filter = sink > 0.01 ? `blur(${(7 * sink).toFixed(2)}px)` : 'none';

    /* ---- slot + chips ---- */
    const slot = $('#slot');
    const slT = at(TL.whoosh);
    const slIn = slT >= 0 ? spring(slT, 9, 17) : 0;
    const slOut = eInCubic(prog(t, TL.cardIn - 0.05, TL.cardIn + 0.12));
    const pulse = 1 + 0.12 * Math.exp(-Math.pow((t - 3.5) / 0.05, 2));
    slot.style.opacity = (clamp(slT / 0.08) * (1 - slOut)).toFixed(3);
    slot.style.transform = `scale(${(slIn * pulse * (1 - 0.6 * slOut)).toFixed(4)}) rotate(${(1 - slIn) * -20}deg)`;

    if (S.chips && S.chipStart) S.chips.forEach((c, i) => {
      const st = S.chipStart[i], sz = S.chipSize[i];
      const t0 = TL.whoosh + 0.02 + i * 0.025, dur = 0.30;
      const raw = (t - t0) / dur;
      const vis = raw >= -0.08 && raw <= 1.0 && st;
      c.el.style.display = vis ? 'block' : 'none';
      c.pts.forEach(p => p.style.display = vis ? 'block' : 'none');
      if (!vis) return;
      const P0 = st, P2 = S.slot;
      const C = { x: lerp(P0.x, P2.x, 0.2) + (i - 2) * 170, y: Math.min(P0.y, P2.y) - 140 - i * 20 };
      const bez = u => ({ x: (1 - u) * (1 - u) * P0.x + 2 * (1 - u) * u * C.x + u * u * P2.x, y: (1 - u) * (1 - u) * P0.y + 2 * (1 - u) * u * C.y + u * u * P2.y });
      const u = eOutCubic(clamp(raw));
      const pos = bez(u);
      const sc = lerp(1, 0.25, eInCubic(clamp(raw))) * (raw < 0 ? 1 + raw * 3 : 1);
      c.el.style.opacity = (raw < 0 ? 1 + raw / 0.08 : 1 - eInCubic(prog(raw, 0.7, 1))).toFixed(3);
      c.el.style.transform = `translate(${pos.x - sz.w / 2}px, ${pos.y - sz.h / 2}px) scale(${sc}) rotate(${(i - 2) * 6 * (1 - u)}deg)`;
      c.pts.forEach((p, k) => {
        const uu = eOutCubic(clamp(raw - (k + 1) * 0.045));
        const q = bez(uu);
        const r = Math.max(3, 16 - k * 1.5);
        p.style.width = p.style.height = `${r}px`;
        p.style.background = k % 2 ? '#FFC933' : '#9AA9FF';
        p.style.boxShadow = `0 0 ${r}px ${k % 2 ? 'rgba(255,201,51,.8)' : 'rgba(74,98,255,.9)'}`;
        p.style.opacity = (raw > (k + 1) * 0.045 ? (1 - k / 9) * (1 - prog(raw, 0.85, 1)) : 0).toFixed(3);
        p.style.transform = `translate(${q.x - r / 2 + Math.sin(k * 7 + i) * 6}px, ${q.y - r / 2 + Math.cos(k * 5 + i) * 6}px)`;
      });
    });

    /* ---- card ---- */
    const card = $('#card');
    const cT = at(TL.cardIn);
    const stT = at(TL.stamp);
    let cy = 1300, cOp = 0, cSc = 1;
    if (cT >= 0) {
      cy = 1300 * Math.exp(-7.5 * cT) * Math.cos(9.5 * cT);
      cOp = clamp(cT / 0.08);
      cSc = lerp(0.92, 1, eOutCubic(clamp(cT / 0.4)));
    }
    // gentle float once filled
    const fl = prog(t, 4.9, 5.4);
    cy += fl * 7 * Math.sin((t - 4.9) * 3.2);
    // stamp pulse + shake
    if (stT >= 0) {
      cSc *= 1 + 0.04 * Math.sin(Math.PI * clamp(stT / 0.3));
      const sh = Math.exp(-stT * 18);
      cy += Math.sin(stT * 90) * 10 * sh;
    }
    const dimC = eInOutCubic(prog(t, TL.dim, TL.dim + 0.3));
    cOp *= (1 - lpA) * (1 - 0.8 * dimC);
    card.style.opacity = cOp.toFixed(3);
    card.style.transform = `translateY(${cy.toFixed(2)}px) scale(${cSc.toFixed(4)})`;
    card.style.borderColor = `rgba(110,132,255,${(0.6 + 0.3 * Math.sin(t * 3)).toFixed(3)})`;
    const sw = prog(t, 5.15, 5.75);
    $('#card .sweep').style.left = `${lerp(1100, -400, eInOutCubic(sw))}px`;
    $('#card .sweep').style.opacity = sw > 0 && sw < 1 ? 1 : 0;
    $('#swHand').setAttribute('transform', `rotate(${(t * 220) % 360} 12 13.5)`);

    $$('#card .row').forEach((row, i) => {
      const d = at(TL.fields[i]);
      const sk = row.querySelector('.sk'), tx = row.querySelector('.tx'), tk = row.querySelector('.tick'), pth = row.querySelector('.tick path');
      const on = d >= 0;
      const tp = on ? eOutCubic(clamp(d / 0.2)) : 0;
      sk.style.opacity = on ? (1 - clamp(d / 0.1)).toFixed(3) : 1;
      sk.style.backgroundPosition = `${(100 - ((t * 140 + i * 30) % 300))}% 0`;
      tx.style.opacity = tp.toFixed(3);
      tx.style.transform = `translateX(${(-26 * (1 - tp)).toFixed(2)}px)`;
      tx.style.filter = tp < 1 ? `blur(${(8 * (1 - tp)).toFixed(2)}px)` : 'none';
      tk.style.transform = `scale(${on ? spring(d, 10, 20).toFixed(4) : 0})`;
      pth.style.strokeDashoffset = (24 * (1 - eOutCubic(clamp((d - 0.04) / 0.16)))).toFixed(2);
      row.style.background = on ? `rgba(35,64,255,${(0.25 * Math.exp(-d * 6)).toFixed(3)})` : 'transparent';
    });

    /* ---- stamp + flash ---- */
    const stamp = $('#stamp');
    if (stT >= 0) {
      const s = lerp(2.4, 1, eOutBack(clamp(stT / 0.2), 2.4));
      stamp.style.opacity = (clamp(stT / 0.06) * (1 - lpA) * (1 - 0.8 * dimC)).toFixed(3);
      stamp.style.transform = `translateY(${cy.toFixed(1)}px) rotate(${lerp(-30, -10, clamp(stT / 0.2))}deg) scale(${s.toFixed(4)})`;
    } else stamp.style.opacity = 0;
    $('#flash').style.opacity = stT >= 0 ? (0.08 * Math.exp(-stT * 14)).toFixed(4) : 0;

    /* ---- dim + end ---- */
    const dimP = eInOutCubic(prog(t, TL.dim, TL.dim + 0.3));
    $('#dimmer').style.opacity = (0.84 * dimP * (1 - lpB)).toFixed(3);
    const e1 = $('#end .e1'), e2 = $('#end .e2'), lg = $('#end .logo'), e3 = $('#end .e3');
    const a1 = at(TL.end1), a2 = at(TL.end2), a3 = at(TL.logo);
    const endFade = 1 - lpA;
    e1.style.opacity = (a1 >= 0 ? clamp(a1 / 0.08) * endFade : 0).toFixed(3);
    e1.style.transform = `scale(${a1 >= 0 ? lerp(1.3, 1, eOutBack(clamp(a1 / 0.28), 1.6)) * (1 + 0.012 * Math.sin(t * 2.6)) : 1.3})`;
    e2.style.opacity = (a2 >= 0 ? eOutCubic(clamp(a2 / 0.3)) * endFade : 0).toFixed(3);
    e2.style.transform = `translateY(${a2 >= 0 ? 40 * (1 - eOutCubic(clamp(a2 / 0.35))) : 40}px)`;
    lg.style.opacity = (a3 >= 0 ? clamp(a3 / 0.1) * endFade : 0).toFixed(3);
    lg.style.transform = `scale(${a3 >= 0 ? spring(a3, 8, 14) : 0}) translateY(${-6 * Math.sin(t * 3)}px)`;
    const a4 = a3 - 0.1;
    e3.style.opacity = (a4 >= 0 ? eOutCubic(clamp(a4 / 0.3)) * endFade : 0).toFixed(3);
    e3.style.transform = `translateY(${a4 >= 0 ? 30 * (1 - eOutCubic(clamp(a4 / 0.35))) : 30}px)`;
  }

  async function init() {
    TL = window.TL || await (await fetch('../timeline.json')).json();
    FPS = TL.fps;
    F = s => Math.floor(s * FPS + 0.5);
    buildWords();
    buildFx();
    await document.fonts.load('800 84px Cairo', 'خلاص');
    await document.fonts.load('400 44px Cairo', 'abc');
    await document.fonts.ready;
    await Promise.all($$('img').map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; })));
    measure();
    render(0);
    window.setFrame = n => { render(n); };
    return true;
  }
  window.sceneReady = init();
})();
