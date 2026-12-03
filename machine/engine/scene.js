// khalas reel engine. The picture is a pure function of time: window.setTime(t).
// window.SPEC (project spec.json) and window.TL (timeline.json) are injected by render.js.
(function () {
  const S = window.SPEC, TL = window.TL;
  document.body.className = S.style === 'paper' ? 'paper' : 'cobalt';
  // Language: Arabic (right to left, default) or English (left to right)
  const EN = S.lang === 'en';
  const L = EN ? { ai: '✦ khalas AI', order: 'New order', total: 'Total', demo: 'Demo data', comment: 'Comment below', brand: 'khalas', logo: 'assets/logo-en.png' }
               : { ai: '✦ خلّص AI', order: 'أوردر جديد', total: 'الإجمالي', demo: 'بيانات تجريبية', comment: 'اكتب في الكومنتات', brand: 'خلّص', logo: 'assets/logo-ar.png' };
  document.documentElement.lang = EN ? 'en' : 'ar';
  document.documentElement.dir = EN ? 'ltr' : 'rtl';
  document.querySelector('#wm span').textContent = L.brand;
  document.querySelector('#wm img').src = L.logo;
  const scene = document.getElementById('scene');
  const cap = document.getElementById('cap');
  const prog = document.getElementById('prog');

  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const ease = x => 1 - Math.pow(1 - clamp(x), 3);
  const back = x => { x = clamp(x); const c = 1.6; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  // **word** -> highlighted
  const rich = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<span class="hl">$1</span>');
  const enter = (t, t0, d = 0.38, dy = 60) => {
    const p = ease((t - t0) / d);
    return `opacity:${p};transform:translateY(${(1 - p) * dy}px)`;
  };
  const pop = (t, t0, d = 0.32) => {
    const p = clamp((t - t0) / d);
    return `opacity:${clamp(p * 2)};transform:scale(${0.6 + 0.4 * back(p)})`;
  };

  const beats = S.beats.map((b, i) => ({ ...b, ...TL.beats[i] }));
  const isPhone = b => b.show && (b.show.type === 'chat' || b.show.type === 'order');

  function phoneHTML(t, i) {
    let a = i; while (a > 0 && isPhone(beats[a - 1])) a--;
    const items = [];
    for (let k = a; k <= i; k++) {
      const b = beats[k], s = b.show;
      // chat lines may hold several bubbles that appear across the beat
      if (s.type === 'chat') {
        const msgs = s.messages || [{ from: s.from, text: s.text }];
        msgs.forEach((m, j) => {
          const t0 = b.t0 + (b.t1 - b.t0) * (j / msgs.length) * 0.8;
          if (t < t0) return;
          const out = m.from !== 'customer'; // 'khalas' (labelled) or 'seller' (a plain reply)
          items.push(`<div class="b ${out ? 'out' : 'in'}" style="${pop(t, t0)}">${m.from === 'khalas' ? `<span class="who">${L.ai}</span>` : ''}${rich(m.text)}</div>`);
        });
      } else {
        const rows = (s.items || []).map(r => `<div class="row"><span>${esc(r[0])}</span><span>${esc(r[1])}</span></div>`).join('');
        items.push(`<div class="order" style="${pop(t, b.t0, 0.45)}">
          <div class="hd"><span>${esc(s.title || L.order)}</span><span class="id">${esc(s.id || '#KHL-1043')}</span></div>
          ${rows}<div class="tot"><span>${L.total}</span><span>${esc(s.total || '')}</span></div>
          ${s.tag ? `<span class="tag">${esc(s.tag)}</span>` : ''}</div>`);
      }
    }
    const nm = S.chat_name || 'عميلة';
    const st = S.chat_status || 'online · WhatsApp';
    const p = ease((t - beats[a].t0) / 0.45);
    return `<div class="phone" style="opacity:${p};transform:translateY(${(1 - p) * 120}px)">
      <div class="bar"><div class="av">${esc(nm.slice(0, 1))}</div><div><div class="nm">${esc(nm)}</div><div class="st">${esc(st)}</div></div></div>
      <div class="feed">${items.join('')}</div></div>
      <div class="demo" data-txt>${L.demo}</div>`;
  }

  function cardHTML(t, b) {
    const s = b.show || { type: 'title', text: b.say };
    const t0 = b.i === 0 ? b.t0 - 0.35 : b.t0, dur = Math.max(0.6, b.t1 - t0); // hook is already on screen at frame 0
    const zoom = 1 + 0.04 * clamp((t - t0) / dur);
    let inner = '';
    switch (s.type) {
      case 'stat':
        inner = `<div class="stat" style="${pop(t, t0, 0.45)}">${rich(s.big)}</div>
                 <div class="mid" style="${enter(t, t0 + 0.2)}">${rich(s.text)}</div>`;
        break;
      case 'list': {
        const n = s.items.length;
        inner = (s.title ? `<div class="mid" style="${enter(t, t0)}">${rich(s.title)}</div>` : '') +
          `<div class="list">${s.items.map((it, j) => {
            const tj = t0 + 0.15 + (dur * 0.75) * (j / n);
            return `<div class="li ${s.x ? 'x' : ''}" style="${enter(t, tj, 0.3, 40)}"><span class="dot">${s.x ? '✕' : '✓'}</span><span>${rich(it)}</span></div>`;
          }).join('')}</div>`;
        break;
      }
      case 'cta':
        inner = `<img class="logo" src="${L.logo}" style="${pop(t, t0)}">
                 <div class="mid" style="${enter(t, t0 + 0.1)}">${rich(s.text || L.comment)}</div>
                 ${s.keyword ? `<div class="cta-key" style="${pop(t, t0 + 0.3, 0.4)}">${esc(s.keyword)}</div>` : ''}
                 ${s.sub ? `<div class="small" style="${enter(t, t0 + 0.5)}">${rich(s.sub)}</div>` : ''}`;
        break;
      default: // title
        inner = `<div class="big" style="${enter(t, t0, 0.4, 80)}">${s.scrap ? `<span class="scrap ${s.alt ? 'alt' : ''}">${rich(s.text)}</span>` : rich(s.text)}</div>
                 ${s.sub ? `<div class="small" style="${enter(t, t0 + 0.25)}">${rich(s.sub)}</div>` : ''}`;
    }
    return `<div class="card" style="transform:scale(${zoom})">${inner}</div>`;
  }

  function captionHTML(t, bi) {
    if (S.captions === false) return '';
    const ws = TL.words.filter(w => w.beat === bi);
    if (!ws.length) return '';
    let cur = -1; ws.forEach((w, k) => { if (w.t0 <= t) cur = k; });
    if (cur < 0) cur = 0;
    const per = S.caption_words || 3;
    const c0 = Math.floor(cur / per) * per;
    return ws.slice(c0, c0 + per).map((w, k) =>
      `<span class="w ${c0 + k === cur && t >= w.t0 ? 'on' : ''}" data-txt>${esc(w.w)}</span>`).join('');
  }

  if (S.pinned) {  // visible from frame 0, so the claim works with the sound off
    document.body.classList.add('pinned');
    document.getElementById('pin').innerHTML = `<div class="box" data-txt>${rich(S.pinned)}</div>`;
  }

  window.setTime = function (t) {
    let bi = 0;
    beats.forEach((b, i) => { if (b.t0 <= t) bi = i; });
    const b = beats[bi];
    const phone = isPhone(b);
    document.body.classList.toggle('with-phone', phone);
    scene.innerHTML = phone ? phoneHTML(t, bi) : cardHTML(t, b);
    cap.innerHTML = captionHTML(t, bi);
    prog.style.width = (100 * clamp(t / TL.duration)) + '%';
  };
  window.setFrame = n => window.setTime(n / TL.fps);

  // Text boxes outside the safe area (Instagram UI covers the top and bottom).
  window.safeZoneIssues = function (top, bottom) {
    const out = [];
    document.querySelectorAll('#scene *, #cap .w, #pin .box').forEach(el => {
      if (!el.childElementCount && el.textContent.trim()) {
        const r = el.getBoundingClientRect();
        const ph = el.closest('.phone');
        if (ph) { const q = ph.getBoundingClientRect(); if (r.bottom <= q.top + 130 || r.top >= q.bottom) return; } // scrolled out of the phone: not visible
        if (r.height && (r.top < top || r.bottom > 1920 - bottom || r.left < 30 || r.right > 1050))
          out.push({ text: el.textContent.trim().slice(0, 40), top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), right: Math.round(r.right) });
      }
    });
    return out;
  };
  window.sceneReady = document.fonts.ready.then(() => Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; }))));
})();
