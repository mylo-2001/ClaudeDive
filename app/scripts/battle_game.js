/* The window of /battle. The rules run in Python; this page shows what they say and sends back which keys are down.
   It is given numbers and short names only, and every name is written as text, never as code. */
'use strict';
const G = (() => {
  const {TAU, mix, clamp, out, oval, INK} = Art, {R} = Fx, sin = Math.sin, abs = Math.abs, $ = id => document.getElementById(id);
  const cv = $('c'), g = cv.getContext('2d'), W = 1000, H = 500, FLOOR = 425;
  const LEFT = 1, RIGHT = 2, JUMP = 4, DASH = 8, HIT = 16, SPECIAL = 32;
  const A = [
    {f: '01-tide-pool', dark: '#102E37', hot: '#ff9d72', rim: '#ffe9b8', wet: ['#fff0e2', '#ffc2a2', '#79c9c6'], ray: '255,226,170', from: 0, amb: 'mote', root: 0}, {f: '02-deep-sea', dark: '#061B38', hot: '#53e0c4', rim: '#a7f3e4', wet: ['#d9fff4', '#39baae', '#2b86c8'], ray: '120,235,230', from: 1, amb: 'bubble', root: -3},
    {f: '03-rooftop', dark: '#0B0D23', hot: '#ff7f9c', rim: '#ff9fc0', wet: ['#e6e0ff', '#a79cf0', '#de6282'], ray: '255,140,170', from: 0, amb: 'rain', root: -5}, {f: '04-ice-cave', dark: '#11466C', hot: '#ffe08a', rim: '#ffffff', wet: ['#ffffff', '#c9f1ff', '#81dcea'], ray: '255,250,220', from: 1, amb: 'snow', root: 2},
    {f: '05-coral-temple', dark: '#234D40', hot: '#ff9a7c', rim: '#fff2c4', wet: ['#ffffff', '#d6f4dd', '#83b596'], ray: '255,246,200', from: 1, amb: 'petal', root: 4}, {f: '06-creator', dark: '#101516', hot: '#ffc84a', rim: '#ffdb8f', wet: ['#fff6d2', '#ffdb8f', '#59f2ff'], ray: '255,206,110', from: 0, amb: 'gold', root: -2}];
  let T = {}, me = {parts: {body: 0, color: 0, eyes: 0, hat: 0, weapon: 0, aura: 0, move: 0}, name: '', level: 1, into: 0, need: 100, king: false}, need = {}, calm = false;
  let screen = 'menu', arena = A[0], S = 1, ox = 0, oy = 0, dpr = 1;
  let now = 0, last = 0, trauma = 0, until = 0, slow = 1, slowTo = 0, flash = 0;
  // the fight
  let m = null; // {mode, fighters, side, a, b (last two states), at, phase, since, round, tug}
  const V = [0, 1].map(() => ({})), cam = {x: 500, z: 1};
  const rest = i => Object.assign(V[i], {x: i ? 820 : 180, y: 0, face: i ? -1 : 1, step: 0, run: 0, sx: 1, sy: 1, hurt: 0, flash: 0, atk: -1, spec: -1, kx: 0, lean: 0, ghosts: [], off: 0, ground: true, drops: 0});
  rest(0); rest(1);

  // ---- pictures
  const image = a => { if (a.pic) return a.pic; a.pic = ['back', 'middle', 'front'].map(n => { const i = new Image(); i.src = `../art/battle/${a.f}-${n}.webp`; return i; }); return a.pic; };
  const scene = i => { arena = A[i] || A[0]; image(arena); dust = []; document.documentElement.style.setProperty('--dark', arena.dark); document.documentElement.style.setProperty('--hot', arena.hot); };
  function size() { const w = innerWidth, h = innerHeight; dpr = Math.min(2, devicePixelRatio || 1, 1720 / w); /* more dots than that cost smoothness and show nothing */ cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); S = Math.min(w / W, h / H) * dpr; ox = (cv.width - W * S) / 2; oy = (cv.height - H * S) / 2; }
  addEventListener('resize', size); size();

  // ---- what floats in the air of each place
  let dust = [];
  function air(front) {
    const n = {rain: 70, snow: 46, bubble: 26, mote: 26, petal: 20, gold: 34}[arena.amb], t = now;
    while (dust.length < n) dust.push({x: R(1100) - 50, y: R(520), k: R(.4, 1), s: R(TAU)});
    g.save();
    dust.forEach((d, i) => {
      if ((d.k > .72) !== front) return; const k = d.k;
      if (arena.amb === 'rain') { const y = (d.y + t * 900 * k) % 540 - 20, x = d.x - (y * .16); g.strokeStyle = `rgba(190,190,255,${.34 * k})`; g.lineWidth = 1.6 * k; g.beginPath(); g.moveTo(x, y); g.lineTo(x + 4.5, y - 30 * k); g.stroke(); if (y > 415 && y < 432) { g.beginPath(); g.ellipse(x, 430 + d.s * 8, 7 * k, 2 * k, 0, 0, TAU); g.stroke(); } return; }
      if (arena.amb === 'bubble') { const y = 520 - (d.y + t * 34 * k) % 560, x = d.x + sin(t * 1.4 + d.s) * 12, r = 2 + 6 * k * abs(sin(d.s)); oval(g, x, y, r); g.strokeStyle = `rgba(170,250,240,${.55 * k})`; g.lineWidth = 1.4; g.stroke(); return; }
      if (arena.amb === 'snow') { const y = (d.y + t * 48 * k) % 540 - 20, x = d.x + sin(t * .9 + d.s) * 26; oval(g, x, y, 3.2 * k); g.fillStyle = `rgba(255,255,255,${.85 * k})`; g.fill(); return; }
      if (arena.amb === 'petal') { const y = (d.y + t * 36 * k) % 540 - 20, x = (d.x + t * 22) % 1060 - 30; g.save(); g.translate(x, y); g.rotate(t * k + d.s); oval(g, 0, 0, 6 * k, 3 * k * abs(sin(t * 2 + d.s)) + .8); g.fillStyle = `rgba(232,110,84,${.75 * k})`; g.fill(); g.restore(); return; }
      const y = 480 - (d.y + t * 13 * k) % 500, x = d.x + sin(t * .5 + d.s) * 34, r = (arena.amb === 'gold' ? 7 : 5.5) * k, al = .55 + .45 * sin(t * 2.4 + d.s * 3); g.globalCompositeOperation = 'lighter'; const w = g.createRadialGradient(x, y, 0, x, y, r); w.addColorStop(0, `rgba(255,248,210,${al})`); w.addColorStop(1, `rgba(${arena.ray},0)`); g.fillStyle = w; g.fillRect(x - r, y - r, r * 2, r * 2); g.globalCompositeOperation = 'source-over';
    });
    g.restore();
  }
  function rays() { g.save(); g.globalCompositeOperation = 'lighter'; const x0 = arena.from ? 960 : 40; for (let i = 0; i < 5; i++) { const s = sin(now * .22 + i * 1.7) * 34, al = .05 + .045 * sin(now * .5 + i * 2.2), d = arena.from ? -1 : 1; const w = g.createLinearGradient(x0, 0, x0 + d * 380, 430); w.addColorStop(0, `rgba(${arena.ray},${al * 2})`); w.addColorStop(1, `rgba(${arena.ray},0)`); g.fillStyle = w; g.beginPath(); g.moveTo(x0 + d * (i * 34 - 60), -20); g.lineTo(x0 + d * (i * 34 - 34), -20); g.lineTo(x0 + d * (170 + i * 118) + s, 430); g.lineTo(x0 + d * (70 + i * 112) + s, 430); g.fill(); } g.restore(); }
  function shine() { g.save(); g.beginPath(); g.rect(-60, FLOOR + 3, 1120, 80); g.clip(); g.globalCompositeOperation = 'lighter'; g.lineWidth = 2.2; for (let r = 0; r < 4; r++) { g.beginPath(); const y = FLOOR + 13 + r * 17; for (let x = -40; x <= 1040; x += 26) g.lineTo(x, y + sin(x * .021 + now * (1.1 + r * .24) + r * 2) * 4 + sin(x * .053 - now * 1.6) * 2); g.strokeStyle = `rgba(${arena.ray},${.17 - r * .03})`; g.stroke(); } g.restore(); }

  // ---- the view
  function view(f = 1, more = 1) { const z = cam.z * more, side = 500 - 500 / z, x = 500 + clamp((cam.x - 500) * f, -side, side); g.translate(500, FLOOR); g.scale(z, z); g.translate(-x, -FLOOR); }
  function layer(i, f, more) { const p = image(arena)[i]; if (!p.complete || !p.naturalWidth) return; g.save(); view(f, more); g.drawImage(p, 0, 0, W, H); g.restore(); }
  function fighter(v, f, extra, flip) {
    const plus = {t: now, run: v.run, step: v.step, air: !v.ground, vy: v.vy, dash: v.dash, atk: v.atk, spec: v.spec, hurt: v.hurt, flash: v.flash * (calm ? .4 : 1), sx: v.sx, sy: v.sy, lean: v.lean, seed: v === V[1] ? 1.7 : 0, look: 1, win: v.win, lose: v.lose};
    g.save(); g.translate(v.x + v.kx, FLOOR - v.y); g.scale(v.face * 1.1, 1.1); if (flip) g.scale(1, -1); Art.draw(g, f.parts, Object.assign(plus, extra), {rim: arena.rim, right: !!arena.from !== v.face < 0, plain: flip}); g.restore();
  }
  function world(pair) {
    g.save(); view();
    g.save(); g.beginPath(); g.rect(-100, FLOOR, 1200, 90); g.clip(); g.globalAlpha = .2; pair.forEach(([v, f]) => { g.save(); g.translate(0, 2 * v.y + 2); fighter(v, f, {}, true); g.restore(); }); g.restore();
    shine();
    for (const [v] of pair) { oval(g, v.x + v.kx, FLOOR + 3, Math.max(14, 42 - v.y * .2), Math.max(3, 9 - v.y * .04)); g.fillStyle = `rgba(5,10,22,${clamp(.46 - v.y * .0026, .12, .5)})`; g.fill(); }
    if (m && m.b) for (const [x, y] of m.b.drops) { const yy = mix(y + 6, y, clamp((now - m.at) * 30)), k = clamp((300 - yy) / 300); oval(g, x, FLOOR + 3, 34 - 16 * k, 8 - 3 * k); g.strokeStyle = '#fff'; g.globalAlpha = .4 + .5 * k; g.lineWidth = 3; g.stroke(); g.globalAlpha = 1; bigDrop(x, FLOOR - yy, 15 + sin(now * 9) * 1.1); }
    for (const [v, f] of pair) { v.ghosts = v.ghosts.filter(q => now - q.t < .2); const c = Art.color(f.parts.color); for (const q of v.ghosts) { g.save(); g.globalAlpha = .34 * (1 - (now - q.t) / .2); g.translate(q.x, FLOOR - q.y - 52); g.scale(v.face * 1.16, .84); oval(g, 0, 0, 40, 48); g.fillStyle = c[2]; g.fill(); g.restore(); } }
    for (const [v, f] of [...pair].sort((a, b) => a[0].win ? 1 : b[0].win ? -1 : (a[0].atk >= 0 || a[0].spec >= 0) - (b[0].atk >= 0 || b[0].spec >= 0))) { fighter(v, f); smear(v, f); }
    g.save(); g.translate(0, FLOOR); Fx.draw(g); g.restore(); g.restore();
  }
  function smear(v, f) { const at = v.atk; if (at < 0 || at > .42) return; const c = Art.color(f.parts.color), q = clamp(at / .26), k = 1 - clamp((at - .16) / .26); g.save(); g.translate(v.x + v.kx, FLOOR - v.y - 44); g.scale(v.face, 1); g.globalAlpha = k; const a0 = -2.25, a1 = mix(-1.9, .75, out(q)); for (const [r, w, col] of [[82, 30, c[4]], [86, 17, '#fff']]) { g.beginPath(); for (let i = 0; i <= 14; i++) { const u = i / 14, a = mix(a0, a1, u); g.lineTo(8 + Math.cos(a) * (r + w * .5 * u), Math.sin(a) * (r + w * .5 * u)); } for (let i = 14; i >= 0; i--) { const u = i / 14, a = mix(a0, a1, u); g.lineTo(8 + Math.cos(a) * (r - w * .75 * u), Math.sin(a) * (r - w * .75 * u)); } g.closePath(); g.fillStyle = col; g.fill(); } g.restore(); }
  function bigDrop(x, y, r) { g.save(); g.translate(x, y); g.shadowColor = '#bdf4ff'; g.shadowBlur = 18; g.beginPath(); g.moveTo(0, -r * 1.9); g.bezierCurveTo(r * .2, -r * 1.1, r, -r * .5, r, r * .15); g.arc(0, r * .15, r, 0, Math.PI); g.bezierCurveTo(-r, -r * .5, -r * .2, -r * 1.1, 0, -r * 1.9); g.closePath(); g.lineWidth = 4.5; g.strokeStyle = INK; g.lineJoin = 'round'; g.stroke(); g.shadowBlur = 0; const w = g.createLinearGradient(-r, -r, r, r); w.addColorStop(0, '#e9fdff'); w.addColorStop(.5, '#6fd6fb'); w.addColorStop(1, '#2384d8'); g.fillStyle = w; g.fill(); oval(g, -r * .35, -r * .1, r * .2, r * .38, .4); g.fillStyle = 'rgba(255,255,255,.9)'; g.fill(); g.restore(); }

  // ---- letters
  function words(text, x, y, px, q, o = {}) { // each letter falls in with a bounce; q is seconds since it came
    g.save(); g.translate(x, y); g.rotate(o.turn ?? -.05); g.font = `italic 900 ${px}px "Segoe UI Black","Segoe UI",sans-serif`; g.lineJoin = 'round'; g.textAlign = 'left'; g.textBaseline = 'alphabetic';
    const wide = g.measureText(text).width, fit = Math.min(1, 900 / wide); g.scale(fit, fit); let at = -wide / 2; const all = [...text];
    const left = o.until === undefined ? 9 : o.until - q;
    const one = (paint) => { let u = at; all.forEach((ch, i) => { const w = g.measureText(ch).width, k = calm ? 1 : clamp((q - i * .028) / .24), e = k <= 0 ? 0 : 1 + 2.1 * (k - 1) ** 3 + 1.1 * (k - 1) ** 2, go = left < .22 ? clamp(left / .22) : 1; if (k > 0) { g.save(); g.translate(u + w / 2 + (1 - go) * 420, -px * .34 * 0 - (1 - e) * 120); g.scale(mix(2.2, 1, k), mix(2.2, 1, k)); g.globalAlpha = clamp(k * 3) * go; paint(ch, -w / 2); g.restore(); } u += w; }); };
    one((c, u) => { g.strokeStyle = INK; g.lineWidth = px * .24; g.strokeText(c, u, px * .06); g.strokeText(c, u, 0); });
    const w = g.createLinearGradient(0, -px * .75, 0, px * .05); w.addColorStop(0, '#fff'); w.addColorStop(1, o.color || arena.hot); one((c, u) => { g.fillStyle = w; g.fillText(c, u, 0); }); g.restore();
  }
  const text = (s, x, y, px, o = {}) => { g.font = `${o.italic ? 'italic ' : ''}${o.w || 900} ${px}px "Segoe UI Black","Segoe UI",sans-serif`; g.textAlign = o.al || 'center'; g.textBaseline = 'alphabetic'; g.lineJoin = 'round'; if (o.ink !== 0) { g.strokeStyle = INK; g.lineWidth = o.ink || px * .26; g.strokeText(s, x, y, o.max); } g.fillStyle = o.color || '#fff'; g.fillText(s, x, y, o.max); };

  // ---- the line on top: two waters that push each other
  function hud() {
    const s = m.b, [a, b] = s.players, ca = Art.color(m.fighters[0].parts.color), cb = Art.color(m.fighters[1].parts.color);
    const goal = .5 + clamp((a.score - b.score) * .026, -.4, .4); m.tug = mix(m.tug, goal, .07); m.wave = mix(m.wave || 0, 0, .04);
    const x = 116, w = 768, y = 24, h = 24, cut = x + w * m.tug, drop = out(clamp((now - m.shown) / .5)); g.save(); g.translate(0, (drop - 1) * 90);
    g.beginPath(); g.roundRect(x, y, w, h, 12); g.fillStyle = INK; g.strokeStyle = INK; g.lineWidth = 9; g.stroke(); g.fill(); g.save(); g.clip();
    g.fillStyle = cb[0]; g.fillRect(x, y, w, h); g.fillStyle = cb[1]; g.fillRect(x, y + h * .62, w, h); g.fillStyle = ca[0];
    const edge = (d) => { g.beginPath(); g.moveTo(x - 2, y - 2); for (let i = 0; i <= 8; i++) { const q = i / 8; g.lineTo(cut + d + sin(now * 7 + q * 5) * (4 + m.wave * 15) + sin(now * 11 + q * 9) * 3, y - 2 + q * (h + 4)); } g.lineTo(x - 2, y + h + 2); g.closePath(); }; edge(7); g.fillStyle = '#fff'; g.fill(); edge(0); g.fillStyle = ca[0]; g.fill(); g.save(); g.clip(); g.fillStyle = ca[1]; g.fillRect(x, y + h * .62, w, h); g.restore();
    g.fillStyle = 'rgba(255,255,255,.34)'; g.beginPath(); g.roundRect(x + 8, y + 4, w - 16, 5, 3); g.fill(); g.restore();
    [[a, m.fighters[0], 66, 1, 'left', ca], [b, m.fighters[1], 934, -1, 'right', cb]].forEach(([p, f, px, d, al, c], i) => {
      const hurt = V[i].hurt; g.save(); g.translate(px + (calm ? 0 : sin(now * 60) * 4 * hurt), 46); g.beginPath(); g.arc(0, 0, 39, 0, TAU); g.fillStyle = arena.dark; g.strokeStyle = INK; g.lineWidth = 11; g.stroke(); g.fill(); g.strokeStyle = p.charge === 3 ? '#fff' : c[2]; g.lineWidth = 4.5; g.stroke(); g.save(); g.beginPath(); g.arc(0, 0, 37, 0, TAU); g.clip(); g.scale(d * .74, .74); g.translate(-3, 72); Art.draw(g, Object.assign({}, f.parts, {weapon: 0}), {t: now, hurt, seed: i}, {plain: true}); g.restore(); g.restore();
      g.save(); g.translate(px + d * 60, 88); const big = 1 + .5 * clamp(1 - (now - (V[i].gain || -9)) / .25); g.scale(big, big); text(String(p.score), 0, 0, 38, {al, italic: 1, color: '#fff'}); g.restore();
      text(f.name, px + d * (al === 'left' ? 118 : 118), 80, 17, {al, w: 800, max: 190, ink: 5});
      for (let k = 0; k < 3; k++) { const on = k < p.charge, u = px + d * (126 + k * 23), v = 97; if (on) bigDrop(u, v + 3, 7.2 + (p.charge === 3 ? sin(now * 10 + k) * 1.4 : 0)); else { oval(g, u, v + 2, 6); g.fillStyle = 'rgba(11,20,32,.62)'; g.fill(); g.strokeStyle = 'rgba(255,255,255,.35)'; g.lineWidth = 1.6; g.stroke(); } }
      if (p.charge === 3 && m.phase === 'play' && (m.mode === 'duo' || i === m.side)) { const key = m.mode === 'duo' && i ? '/' : 'K'; g.globalAlpha = .7 + .3 * sin(now * 8); text(T.special.replace('{0}', key), px + d * 200, 105, 15, {al, color: arena.hot, ink: 5}); g.globalAlpha = 1; }
    });
    const left = Math.ceil((900 - s.tick % 900) / 30), hot = left <= 5 && m.phase === 'play', beat = hot ? 1 + .22 * (1 - (900 - s.tick % 900) / 30 % 1) : 1; g.save(); g.translate(500, 42); g.beginPath(); g.arc(0, 0, 33, 0, TAU); g.fillStyle = INK; g.fill(); g.beginPath(); g.arc(0, 0, 28, -Math.PI / 2, -Math.PI / 2 + TAU * (1 - s.tick % 900 / 900)); g.strokeStyle = hot ? '#ff5964' : arena.hot; g.lineWidth = 5; g.stroke(); g.scale(beat, beat); text(String(left), 0, 11, 30, {color: hot ? '#ff8b8b' : '#fff', ink: 0}); g.restore();
    s.wins.forEach((n, i) => { for (let k = 0; k < 2; k++) { const u = 500 + (i ? 1 : -1) * (54 + k * 25), won = k < n; oval(g, u, 67, 8.5); g.fillStyle = won ? '#ffd257' : 'rgba(11,20,32,.7)'; g.strokeStyle = INK; g.lineWidth = 4; g.stroke(); g.fill(); if (won) { g.beginPath(); for (let q = 0; q < 10; q++) { const r = q % 2 ? 2.7 : 6, an = q / 10 * TAU - Math.PI / 2; g.lineTo(u + Math.cos(an) * r, 67 + sin(an) * r); } g.closePath(); g.fillStyle = '#7a4a06'; g.fill(); } } });
    g.restore();
  }

  // ---- before the fight: the two of them, one half each
  function versus(q) {
    const inn = out(clamp(q / .45)), go = clamp((q - 2.35) / .35) ** 2, tilt = 70;
    m.fighters.forEach((f, i) => {
      const c = Art.color(f.parts.color), d = i ? 1 : -1, slide = d * ((1 - inn) * 620 + go * 660); g.save(); g.translate(slide, 0); g.beginPath();
      if (i) { g.moveTo(500 + tilt, -10); g.lineTo(1700, -10); g.lineTo(1700, 510); g.lineTo(500 - tilt, 510); } else { g.moveTo(-700, -10); g.lineTo(500 + tilt, -10); g.lineTo(500 - tilt, 510); g.lineTo(-700, 510); } g.closePath(); g.fillStyle = c[1]; g.fill(); g.save(); g.clip();
      g.fillStyle = c[0]; for (let k = -2; k < 12; k++) { const u = k * 130 + (now * 60 * -d) % 130; g.beginPath(); g.moveTo(u, -10); g.lineTo(u + 62, -10); g.lineTo(u - 78, 510); g.lineTo(u - 140, 510); g.fill(); }
      const w = g.createLinearGradient(0, 130, 0, 500); w.addColorStop(0, 'rgba(8,14,26,0)'); w.addColorStop(1, 'rgba(8,14,26,.72)'); g.fillStyle = w; g.fillRect(-700, 0, 2400, 510);
      g.save(); g.translate(i ? 762 : 238, 392 + (1 - inn) * 50); g.scale(-d * 2.75, 2.75); Art.draw(g, f.parts, {t: now, seed: i, atk: q > 1.15 && q < 1.6 ? clamp((q - 1.15) / .45) : -1}, {rim: '#ffffff', right: !!i}); g.restore();
      text(f.name, i ? 775 : 225, 452, 40, {italic: 1, max: 380}); text(`${T.level} ${f.level}`, i ? 775 : 225, 480, 18, {w: 800, ink: 5, color: c[3]}); g.restore(); g.beginPath(); g.moveTo(500 + tilt, -10); g.lineTo(500 - tilt, 510); g.strokeStyle = '#fff'; g.lineWidth = 10; g.stroke(); g.restore(); });
    if (q > .4 && go < .6) { const k = clamp((q - .4) / .2); g.save(); g.translate(500, 250); g.scale(mix(4.4, 1, out(k)), mix(4.4, 1, out(k))); g.globalAlpha = k * (1 - go); g.rotate(-.1); text('VS', 0, 38, 118, {italic: 1, color: '#ffe06a'}); g.restore(); if (m.record && q > .8) { g.save(); g.globalAlpha = clamp((q - .8) / .25) * (1 - go); text(m.record[0] + m.record[1] ? T.record.replace('{0}', m.record[0]).replace('{1}', m.record[1]) : T.first, 500, 338, 30, {italic: 1, max: 420}); g.restore(); } }
  }
  function wipe(q) { if (q <= 0 || q >= 1) return; const x = mix(-420, 1420, q); g.save(); for (const [d, c] of [[60, arena.wet[1]], [0, arena.wet[2]], [-70, arena.dark]]) { g.beginPath(); g.moveTo(-500, -20); for (let y = -20; y <= 520; y += 20) g.lineTo(q < .5 ? x + d + sin(y * .022 + now * 7) * 34 : 1500, y); g.lineTo(-500, 520); if (q >= .5) { g.lineTo(-500, 520); for (let y = 520; y >= -20; y -= 20) g.lineTo(mix(-560, 1500, (q - .5) * 2) - d + sin(y * .022 + now * 7) * 34, y); g.closePath(); g.beginPath(); g.moveTo(1500, -20); g.lineTo(1500, 520); for (let y = 520; y >= -20; y -= 20) g.lineTo(mix(-560, 1500, (q - .5) * 2) - d + sin(y * .022 + now * 7) * 34, y); } g.closePath(); g.fillStyle = c; g.fill(); } g.restore(); }

  // ---- what happened
  const shake = n => { trauma = Math.min(1, trauma + (calm ? n * .25 : n)); }, stopFor = s => { until = Math.max(until, performance.now() / 1000 + (calm ? s * .5 : s)); };
  function event([kind, i, x, y, v]) {
    const f = m.fighters[i], c = f && Art.color(f.parts.color), p = V[i], o = V[1 - i], S_ = Fx.sound;
    if (kind === 'hit') { const big = v >= 5, d = p.face, hx = x - d * 14; Fx.hit(hx, -y - 54, c, big, d); Fx.pop(x, -y - 116, `+${v}`, big ? '#ffe06a' : '#fff', big ? 62 : 36); o.hurt = 1; o.flash = 1; o.kx = d * (big ? 62 : 24); o.sx = big ? .72 : .84; o.sy = big ? 1.22 : 1.12; p.gain = now; m.wave = 1; shake(big ? .85 : .36); stopFor(big ? .13 : .055); big ? S_.big() : S_.hit(); if (big && !calm) flash = .5; }
    if (kind === 'block') { Fx.add({kind: 'ring', x, y: -y - 52, r: 20, to: 88, flat: 1, life: .32, color: '#fff', w: 9}); Fx.pop(x, -y - 116, T.block, '#bfefff', 27); shake(.14); S_.block(); }
    if (kind === 'jump') { Fx.splash(x, 0, arena.wet, 7, .55); p.sx = .8; p.sy = 1.24; S_.jump(); }
    if (kind === 'dash') { Fx.splash(x, 0, arena.wet, 9, .7, -v); p.lean = v * p.face; S_.dash(); }
    if (kind === 'drop') S_.drop();
    if (kind === 'charge') { Fx.splash(x, -y, ['#e9fdff', '#6fd6fb', '#fff'], 9, .7); Fx.add({kind: 'ring', x, y: -y, r: 8, to: 58, flat: 1, life: .35, color: '#c8f6ff', w: 6}); p.flash = .5; S_.take(v); if (v === 3) for (let k = 0; k < 14; k++) Fx.add({kind: 'spark', x: x + R(-30, 30), y: -y - R(10, 90), vx: R(-60, 60), vy: -R(120, 360), r: 4, life: .5, color: c[4]}); }
    if (kind === 'special') { Fx.special(f.parts.move, x, y, v, c); p.spec = 0; shake(.3); S_.special(); cam.kick = 1; }
  }
  function state(raw) {
    const s = {tick: raw.s[0], winner: raw.s[1], wins: raw.s[2], drops: raw.s[3], players: raw.s[4].map(p => ({x: p[0], face: p[1], y: p[2], vy: p[3], dash: p[4], cooldown: p[5], recovery: p[6], charge: p[7], drops: p[8], score: p[9]}))};
    if (!m) return; const was = m.b;
    if (was && (s.wins[0] + s.wins[1] > was.wins[0] + was.wins[1])) { m.next = s; m.phase = 'between'; m.since = now; m.took = s.wins[0] > was.wins[0] ? 0 : 1; const w = V[m.took], l = V[1 - m.took]; w.win = l.lose = 1; for (const p of V) { p.run = p.dash = 0; } slow = .22; slowTo = performance.now() / 1000 + .85; shake(.8); Fx.sound.slam(); hold(0, 0); if (s.winner !== -1) { m.phase = 'over'; Fx.song(false); } m.seen = 0; return; }
    if (m.phase !== 'play' && s.tick > (m.b ? m.b.tick : 0) && s.tick % 900 < 60 && m.phase !== 'over') { m.phase = 'play'; m.since = now; m.fight = now; for (const p of V) p.win = p.lose = 0; Fx.sound.go(); shake(.4); keys(); }
    m.a = was && s.tick - was.tick < 5 ? was : s; m.b = s; m.at = now;
    s.players.forEach((p, i) => { const v = V[i], q = was && was.players[i]; if (q && p.recovery > q.recovery + 3 && !(p.recovery > 18)) { v.atk = 0; Fx.sound.swing(); } });
    raw.e.forEach(event);
  }

  // ---- one picture
  function motion(dt) {
    if (!m || !m.b) return; const k = clamp((now - m.at) * 30);
    m.b.players.forEach((b, i) => {
      const a = m.a.players[i], v = V[i], far = abs(b.x - a.x) > 60, x = far ? b.x : mix(a.x, b.x, k), y = mix(a.y, b.y, k), moved = m.phase === 'play' ? b.x - a.x : 0;
      if (m.phase === 'over' || m.phase === 'between' && !m.next2) { v.y = mix(v.y, 0, 1 - Math.exp(-dt * 9)); v.ground = v.y < 2; }
      else { v.x = x; v.y = y; const up = y > 1.5; if (v.ground === false && !up) { Fx.splash(x, 0, arena.wet, 9, .62); v.sx = 1.26; v.sy = .78; Fx.sound.land(); } v.ground = !up; v.vy = b.vy; v.dash = b.dash; if (m.phase === 'play' || !far) v.face = b.face; }
      if (v.dash && (!v.gt || now - v.gt > .022)) { v.gt = now; v.ghosts.push({x: v.x, y: v.y, t: now}); }
      const e = r => 1 - Math.exp(-dt * r); v.run = mix(v.run, clamp(abs(moved) / 6), e(16)); v.step += dt * (6 + 13 * v.run) * (v.run > .05 ? 1 : 0) * Math.sign(moved * v.face || 1); v.lean = mix(v.lean, v.dash ? 1.25 : clamp(moved * v.face / 7, -1, 1) * .55, e(14));
      v.sx = mix(v.sx, v.dash ? 1.2 : 1 - clamp(abs(v.vy) / 20) * .1 * !v.ground, e(12)); v.sy = mix(v.sy, v.dash ? .86 : 1 + clamp(abs(v.vy) / 20) * .13 * !v.ground, e(12));
      v.hurt = Math.max(0, v.hurt - dt * 3.1); v.flash = Math.max(0, v.flash - dt * 9); v.kx = mix(v.kx, v.lose ? (v.x < V[1 - i].x ? -1 : 1) * 52 : 0, e(v.lose ? 4 : 7)); if (v.atk >= 0 && (v.atk += dt / .36) >= 1) v.atk = -1; if (v.spec >= 0 && (v.spec += dt / .62) >= 1) v.spec = -1;
      if (v.run > .7 && v.ground && !v.dash && Math.random() < dt * 9) Fx.splash(v.x - v.face * 12, 0, arena.wet, 2, .32);
    });
  }
  function camera(dt) {
    let x = 500, z = 1; const show = m && (m.phase === 'over' || m.phase === 'between' && now - m.since < 2.6);
    if (show) { const w = V[m.took].x; z = 1.5; x = m.panel ? w + (w < 500 ? 150 : -150) : w; } else if (m && m.b) { const d = abs(V[0].x - V[1].x); x = (V[0].x + V[1].x) / 2; z = clamp(930 / (d + 430), 1, 1.42) + (cam.kick || 0) * .1; } else if (screen === 'edit') { x = 500; z = 1.12; } else z = 1.06, x = 500 + sin(now * .12) * 60;
    cam.kick = Math.max(0, (cam.kick || 0) - dt * 2.4); if (calm && !show) z = Math.min(z, 1.12); const e = 1 - Math.exp(-dt * (show ? 5 : 4.2)); cam.x = mix(cam.x, x, e); cam.z = mix(cam.z, z, e);
  }
  const mine = {x: 270, y: 0, face: 1, step: 0, run: 0, sx: 1, sy: 1, hurt: 0, flash: 0, atk: -1, spec: -1, kx: 0, lean: 0, ghosts: [], ground: true};
  function frame(ms) {
    requestAnimationFrame(frame); const real = ms / 1000, rdt = Math.min(.05, real - (last || real)); last = real; pads();
    if (real > slowTo) slow = 1; const stopped = performance.now() / 1000 < until, dt = stopped ? 0 : rdt * slow; if (!stopped) now += rdt; // the clock of the words never slows
    trauma = Math.max(0, trauma - rdt * 1.7); flash = Math.max(0, flash - rdt * 3.4); motion(dt); camera(rdt); Fx.step(dt); if (!document.hidden) Fx.band(m && m.b && m.b.tick % 900 > 600);
    g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = arena.dark; g.fillRect(0, 0, cv.width, cv.height); g.setTransform(S, 0, 0, S, ox, oy); g.save(); g.beginPath(); g.rect(0, 0, W, H); if (m) g.clip(); else { const k = Math.max(cv.width / W, cv.height / H) / S; g.translate(500, 250); g.scale(k, k); g.translate(-500, -250); }
    const sh = trauma * trauma; g.save(); if (sh) { g.translate(500 + sin(real * 51) * 15 * sh, 250 + sin(real * 69) * 10 * sh); g.rotate(sin(real * 37) * .02 * sh); g.scale(1 + .035 * sh, 1 + .035 * sh); g.translate(-500, -250); }
    layer(0, .45, 1.02); rays(); air(false); layer(1, 1, 1);
    if (m && m.b) world(V.map((v, i) => [v, m.fighters[i]])); 
    layer(2, 1, 1.05); air(true); g.restore();
    const w = g.createRadialGradient(500, 260, 250, 500, 260, 640); w.addColorStop(0, 'rgba(0,0,0,0)'); w.addColorStop(1, 'rgba(0,0,0,.42)'); g.fillStyle = w; g.fillRect(-300, -300, 1600, 1100);
    if (flash > 0) { g.fillStyle = `rgba(255,255,255,${flash})`; g.fillRect(-300, -300, 1600, 1100); }
    g.restore();
    if (!m && (screen === 'menu' || screen === 'edit')) { for (const k of ['hurt', 'flash']) mine[k] = Math.max(0, mine[k] - rdt * 3); if (mine.atk >= 0 && (mine.atk += rdt / .42) >= 1) mine.atk = -1; if (mine.spec >= 0 && (mine.spec += rdt / .7) >= 1) mine.spec = -1; mine.sx = mix(mine.sx, 1, .16); mine.sy = mix(mine.sy, 1, .16); const wide = cv.width / dpr, tall = cv.height / dpr, k = Math.min(wide * .30 / 105, tall * .5 / 132); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.translate(wide * (screen === 'edit' ? .205 : .26), tall * (screen === 'edit' ? .765 : .74)); g.scale(k, k); oval(g, 0, 2, 50, 9); g.fillStyle = 'rgba(5,10,22,.45)'; g.fill(); mine.x = mine.y = 0; g.translate(0, -FLOOR); fighter(mine, {parts: me.parts}); g.translate(0, FLOOR); g.save(); g.scale(.5, .5); Fx.draw(g); g.restore(); }
    if (m) { g.setTransform(S, 0, 0, S, ox, oy); g.save(); g.beginPath(); g.rect(0, 0, W, H); g.clip(); over(); g.restore(); }
  }
  function over() {
    const q = now - m.since; if (m.b && m.phase !== 'intro') hud();
    if (m.phase === 'intro') { if (q < 2.75) versus(q); warm(q); if (q > 2.7 && !m.shown) { m.shown = now; Fx.song(true, arena.root); } if (q > 2.85) words(`${T.round} 1`, 500, 262, 92, q - 2.85, {until: 1.75}); [3.15, 3.75, 4.35].forEach((t, i) => { if (q > t && (m.beep || 0) <= i) { m.beep = i + 1; Fx.sound.tick(); } }); if (m.shown) hud(); }
    if (m.phase === 'play' && now - m.fight < .95) words(T.fight, 500, 272, 128, now - m.fight, {until: .95, color: '#ffe06a'});
    if (m.phase === 'play' && m.mode !== 'lan' && m.b.tick < 300 && !m.told) { g.globalAlpha = clamp((300 - m.b.tick) / 40); hint(); g.globalAlpha = 1; }
    if (m.phase === 'between') { const n = m.next.wins[0] + m.next.wins[1]; if (q < 2.4) words(`${m.fighters[m.took].name}!`, 500, 232, 82, q - .35, {until: 2.05, color: '#ffe06a'}); if (q > 2.1) { wipe((q - 2.1) / 1.0); if (q > 2.6 && !m.seen) { m.seen = 1; m.next2 = 1; m.a = m.b = m.next; m.at = now; Fx.clear(); m.next.players.forEach((p, i) => { rest(i); V[i].win = V[i].lose = 0; V[i].x = p.x; V[i].face = p.face; }); cam.x = 500; cam.z = 1; } } if (q > 3) words(n === 2 ? T.last : `${T.round} ${n + 1}`, 500, 262, 92, q - 3, {until: 1.3}); if (q > 4.35) m.next2 = 0; }
    if (m.phase === 'over') { const won = m.mode === 'duo' ? true : m.took === m.side; if (q > .35) words(m.mode === 'duo' ? `${m.fighters[m.took].name}!` : won ? T.won : T.lost, m.panel ? 500 + (V[m.took].x < 500 ? -205 : 205) : 500, m.panel ? 150 : 176, m.panel ? 74 : 108, q - .35, {color: won ? '#ffe06a' : '#a9c6e6'}); if (q > .9 && !m.party) { m.party = 1; if (won) { Fx.confetti(['#ffe06a', '#ff7fa8', '#6fe0d2', '#fff', arena.hot]); Fx.sound.win(); } else Fx.sound.lose(); } if (won && m.party < 4 && q > m.party * 1.5) { m.party++; Fx.confetti(['#ffe06a', '#ff7fa8', '#6fe0d2', '#fff']); } if (q > 2 && !m.panel && m.result) { m.panel = 1; result(); } }
    if (m.wait) words(T.wait, 500, 270, 60, now - m.wait);
  }
  // The graphics card needs a moment for everything it draws for the first time. So all of it is drawn once behind the picture of the two, where nobody sees it.
  function warm(q) {
    const n = Math.floor((q - .55) / .3); if (n < 0 || n <= (m.warm ?? -1)) return; m.warm = n;
    if (n < 5) m.fighters.forEach((f, i) => { const v = V[i], c = Art.color(f.parts.color); if (n % 2 === i) { Fx.special(f.parts.move, v.x, 0, v.face, c); v.spec = 0; } else v.atk = 0; Fx.hit(v.x, -54, c, n > 1, v.face); Fx.splash(v.x, 0, arena.wet, 12, 1); Fx.pop(v.x, -110, n > 1 ? '+5' : T.block, '#ffe06a', n > 1 ? 62 : 27); Fx.add({kind: 'paper', x: 500, y: -200, r: 6, life: .5, color: '#fff'}); v.flash = 1; v.hurt = n > 2 ? 1 : 0; v.win = n === 4; v.ghosts.push({x: v.x, y: 0, t: now}); });
    if (n === 5) { Fx.clear(); for (const v of V) { v.atk = v.spec = -1; v.flash = v.hurt = v.win = 0; v.ghosts = []; } }
  }
  function hint() { const h = m.mode === 'duo' ? [[250, T.keys1], [750, T.keys2]] : [[500, T.keys1]]; for (const [x, s] of h) text(s, x, 474, 15.5, {w: 800, max: m.mode === 'duo' ? 470 : 900, ink: 6}); }

  // ---- keys and controllers
  const ONE = {KeyA: LEFT, KeyD: RIGHT, KeyW: JUMP, Space: JUMP, ShiftLeft: DASH, KeyL: DASH, KeyF: HIT, KeyJ: HIT, KeyE: SPECIAL, KeyK: SPECIAL}, TWO = {ArrowLeft: LEFT, ArrowRight: RIGHT, ArrowUp: JUMP, ArrowDown: DASH, Period: HIT, Numpad1: HIT, Slash: SPECIAL, Numpad2: SPECIAL, ShiftRight: DASH, Numpad3: DASH, Numpad0: DASH};
  // for one person the arrows move too
  const down = new Set(), pad = [0, 0]; let sent = [-1, -1];
  const hold = (a, b) => { if (sent[0] !== a || sent[1] !== b) { sent = [a, b]; tell({k: 'in', a, b}); } };
  function keys() { if (!m || m.phase !== 'play' || screen !== 'fight') return hold(0, 0); let a = pad[0], b = pad[1]; for (const c of down) { a |= ONE[c] || 0; b |= TWO[c] || 0; } if (m.mode !== 'duo') { a |= b; b = 0; } hold(a, b); }
  addEventListener('keydown', e => {
    Fx.wake(); if (e.ctrlKey || e.metaKey || e.altKey && e.code !== 'AltLeft') { if (e.code === 'KeyR' || e.code === 'KeyW') e.preventDefault(); return; } const typing = e.target.id === 'name';
    if (e.code === 'F5') return e.preventDefault(); if (e.code === 'Escape') { e.preventDefault(); return back(); } if (typing) { if (e.code === 'Enter') $('done').click(); return; }
    if (e.code === 'KeyM' && !e.repeat) { muted = !muted; Fx.mute(muted); toast(muted ? T.mute : T.loud); }
    if (screen === 'fight') { if (e.code in ONE || e.code in TWO) { e.preventDefault(); if (!e.repeat) { down.add(e.code); keys(); } } return; }
    if (['ArrowDown', 'ArrowUp', 'ArrowLeft', 'ArrowRight'].includes(e.code)) { const all = [...document.querySelectorAll('.s.on button:not([disabled]),.s.on input')].filter(x => x.offsetParent), i = all.indexOf(document.activeElement); if (!all.length) return; e.preventDefault(); all[(i + (/Down|Right/.test(e.code) ? 1 : -1) + all.length) % all.length].focus(); }
  });
  addEventListener('keyup', e => { if (down.delete(e.code)) keys(); }); addEventListener('blur', () => { down.clear(); keys(); }); addEventListener('contextmenu', e => e.preventDefault()); addEventListener('pointerdown', () => Fx.wake());
  let muted = false, padWas = 0;
  function pads() { const all = navigator.getGamepads ? [...navigator.getGamepads()].filter(Boolean) : []; let any = false; for (let i = 0; i < 2; i++) { const p = all[i]; let v = 0; if (p) { const b = n => p.buttons[n] && p.buttons[n].pressed, x = p.axes[0] || 0; v = (b(14) || x < -.4 ? LEFT : 0) | (b(15) || x > .4 ? RIGHT : 0) | (b(0) || b(12) ? JUMP : 0) | (b(1) || b(5) || b(7) ? DASH : 0) | (b(2) ? HIT : 0) | (b(3) ? SPECIAL : 0); if (!i && screen !== 'fight') { const press = b(0) ? 1 : 0; if (press && !padWas) document.activeElement?.click?.(); padWas = press; } } if (pad[i] !== v) { pad[i] = v; any = true; } } if (any) keys(); }

  addEventListener('dragover', e => { e.preventDefault(); e.dataTransfer.dropEffect = 'none'; }); addEventListener('drop', e => e.preventDefault()); // a file that falls here opens nothing

  // ---- screens
  const tell = o => { if (window.cd) window.cd(JSON.stringify(o)); };
  let old = null, tm = 0;
  function show(id) { screen = id; for (const s of document.querySelectorAll('.s')) s.classList.toggle('on', s.id === id); const first = $(id) && $(id).querySelector('button:not([disabled])'); if (first && id !== 'edit') first.focus({preventScroll: true}); down.clear(); }
  function toast(s) { $('toast').textContent = s; $('toast').classList.add('on'); clearTimeout(tm); tm = setTimeout(() => $('toast').classList.remove('on'), 3600); }
  function meNow() { $('mename').textContent = me.name; $('melv').textContent = `${T.level} ${me.level}`; $('mexp').style.width = (me.need ? me.into / me.need * 100 : 100) + '%'; }
  function menu() { m = null; Fx.clear(); Fx.song(false); scene(me.king ? 5 : (me.level - 1) % 5); meNow(); $('lv').hidden = true; show('menu'); }
  function back() { if (screen === 'fight') { if (m && m.phase === 'over') return; tell({k: 'pause', on: true}); show('stop'); } else if (screen === 'stop') { tell({k: 'pause', on: false}); show('fight'); keys(); } else if (screen === 'edit') $('done').click(); else if (screen === 'lan') $('lanback').click(); else if (screen === 'code') $('other').click(); else if (screen === 'end') $('leave').click(); else if (screen === 'menu' && !$('lv').hidden) { $('lv').hidden = true; $('bot').focus(); } }

  // the editor
  const PARTS = ['body', 'color', 'eyes', 'hat', 'weapon', 'aura', 'move']; let tab = 'body';
  const may = (part, n) => n === 31 ? me.king : need[part][n] <= me.level;
  function thumb(part, n) {
    const c = document.createElement('canvas'), q = c.getContext('2d'); c.width = c.height = 200; const p = Object.assign({}, me.parts, {[part]: n}); if (part !== 'aura') p.aura = 0; if (part !== 'weapon') p.weapon = 0; if (part === 'eyes') p.hat = 0;
    if (part === 'move') { q.translate(n === 0 ? 2 : 6, 168); q.scale(.56, .56); Fx.drawSpecial(q, {n, x: 0, y0: 0, f: 1, c: Art.color(p.color), t: {0: .32, 1: .36, 4: .46, 6: .42, 31: .6}[n] || .5, seed: 3}); return c; }
    const k = part === 'eyes' ? 2.5 : part === 'hat' ? 1.5 : 1.36; q.translate(part === 'weapon' ? 82 : 98, part === 'eyes' ? 250 : part === 'hat' ? 196 : 178); q.scale(k, k); Art.draw(q, p, {t: 1.25}, {plain: part !== 'aura', rim: '#fff'}); return c;
  }
  function tiles() {
    $('tabs').replaceChildren(...PARTS.map(p => { const b = document.createElement('button'); b.textContent = T['p_' + p]; b.role = 'tab'; b.setAttribute('aria-selected', p === tab); b.onclick = () => { tab = p; Fx.sound.ui(); tiles(); $('tabs').children[PARTS.indexOf(p)].focus(); }; return b; }));
    const all = need[tab].map((_, i) => i); if (me.king) all.unshift(31);
    $('tiles').replaceChildren(...all.map(n => { const b = document.createElement('button'), ok = may(tab, n); b.className = 'tile'; b.append(thumb(tab, n)); b.setAttribute('aria-pressed', me.parts[tab] === n); b.setAttribute('aria-disabled', !ok); b.setAttribute('aria-label', `${T['p_' + tab]} ${n === 31 ? '★' : n + 1}`); if (!ok || n === 31) { const e = document.createElement('em'); e.textContent = ok ? T.only : `${T.level} ${need[tab][n]}`; b.append(e); }
      b.onclick = () => { if (!ok) { Fx.sound.no(); return toast(T.locked.replace('{0}', need[tab][n])); } me.parts[tab] = n; for (const x of $('tiles').children) x.setAttribute('aria-pressed', x === b); Fx.sound.ui(); mine.sx = 1.25; mine.sy = .8; Fx.splash(0, 0, arena.wet, 12, 1.1); if (tab === 'weapon') mine.atk = 0; if (tab === 'move') { mine.spec = 0; Fx.special(n, 40, 0, 1, Art.color(me.parts.color)); Fx.sound.special(); } }; return b; }));
  }
  $('mine').onclick = () => { old = me.name; tab = 'body'; $('name').value = me.name; tiles(); show('edit'); $('tabs').children[0].focus(); };
  $('dice').onclick = () => { for (const p of PARTS) { const can = need[p].map((_, i) => i).filter(i => may(p, i)); me.parts[p] = Fx.pick(can); } mine.sx = 1.3; mine.sy = .75; Fx.splash(0, 0, arena.wet, 18, 1.3); Fx.sound.ui(); tiles(); };
  $('done').onclick = () => { const n = $('name').value.replace(/\s+/g, ' ').trim(); if (!/^[\p{L}\p{N} _-]{1,16}$/u.test(n) || !/\p{L}/u.test(n)) { Fx.sound.no(); toast(T.badname); return $('name').focus(); } me.name = n; tell({k: 'save', name: n, parts: me.parts}); menu(); };
  $('bot').onclick = () => { Fx.sound.ui(); $('lv').hidden = !$('lv').hidden; if (!$('lv').hidden) $('lv').firstChild.focus(); };
  $('duo').onclick = () => tell({k: 'duo'}); $('wifi').onclick = () => { people([]); show('lan'); tell({k: 'lan', on: true}); }; $('lanback').onclick = () => { tell({k: 'lan', on: false}); menu(); }; $('open').onchange = e => tell({k: 'open', on: e.target.checked});
  const answer = yes => { tell({k: 'confirm', yes}); for (const b of ['same', 'other']) $(b).disabled = yes; if (yes) $('codep').textContent = T.waiting; else show('lan'); }; $('same').onclick = () => answer(true); $('other').onclick = () => answer(false);
  $('goon').onclick = back; $('quit').onclick = () => { tell({k: 'leave'}); menu(); }; $('leave').onclick = () => { tell({k: 'leave'}); menu(); }; $('again').onclick = () => { if (!m) return; if (m.mode === 'lan') { if (m.left) { tell({k: 'leave'}); m = null; people([]); show('lan'); tell({k: 'lan', on: true}); return; } $('again').disabled = true; $('again').textContent = T.asked; } tell({k: 'again'}); };
  let friends = [], asked = '', from = '';
  function people(all) { friends = all; from = all.some(p => p.id === from) ? from : ''; $('lanp').textContent = all.length ? T.found : T.look; $('friends').replaceChildren(...all.slice(0, 6).map(p => { const b = document.createElement('button'), n = document.createElement('b'), s = document.createElement('span'); b.className = 'go'; n.textContent = p.name; s.textContent = p.id === from ? T.accept : p.id === asked ? T.asked : `${T.level} ${p.level} · ${T.challenge}`; b.append(n, s); b.onclick = () => { Fx.sound.ui(); if (p.id === from) return tell({k: 'accept', id: p.id}); asked = p.id; tell({k: 'invite', id: p.id}); people(friends); }; return b; })); }
  function result() { const r = m.result; $('end').classList.toggle('left', V[m.took].x >= 500); show('end'); $('gain').textContent = r.gain ? T.gain.replace('{0}', r.gain).replace('{1}', r.after.level) : T.nogain; $('endxp').style.width = (r.before.need ? r.before.into / r.before.need * 100 : 100) + '%'; setTimeout(() => { $('endxp').style.width = r.after.level > r.before.level ? '100%' : (r.after.need ? r.after.into / r.after.need * 100 : 100) + '%'; if (r.after.level > r.before.level) setTimeout(() => { const b = $('endxp'); b.style.transition = 'none'; b.style.width = '0'; b.offsetWidth; b.style.transition = ''; b.style.width = (r.after.need ? r.after.into / r.after.need * 100 : 100) + '%'; }, 1250); }, 250); $('gifth').textContent = r.gifts.length ? T.gifts : ''; $('gifts').replaceChildren(...r.gifts.slice(0, 5).map(([p, n], i) => { const d = document.createElement('div'); d.className = 'tile'; d.style.animationDelay = .9 + i * .15 + 's'; d.append(thumb(p, n)); return d; })); if (r.gifts.length) setTimeout(() => Fx.sound.unlock(), 900); $('versus').textContent = r.record ? T.record.replace('{0}', r.record[0]).replace('{1}', r.record[1]) : ''; ask(); }
  function ask() { const b = $('again'); b.disabled = false; b.textContent = m.mode !== 'lan' ? T.again : m.left ? T.wifi : m.wants ? T.yes : T.friends; }

  const hear = {
    start(x) { T = x.texts; need = x.need; calm = x.calm; me = x.me; document.documentElement.lang = x.lang; document.body.classList.toggle('calm', calm); for (const [id, a, b] of [['bot', T.bot, T.bot2], ['duo', T.duo, T.duo2], ['wifi', T.wifi, T.wifi2], ['mine', T.mine, T.mine2]]) { $(id).children[0].textContent = a; $(id).children[1].textContent = b; } $('lv').replaceChildren(...[T.easy, T.medium, T.hard].map((s, i) => { const b = document.createElement('button'), n = document.createElement('b'); b.className = 'go'; n.textContent = s; b.append(n); b.onclick = () => tell({k: 'bot', level: i + 1}); return b; }));
      for (const [id, s] of [['dice', T.dice], ['done', T.done], ['lanh', T.wifi], ['lanback', T.back], ['opent', T.open], ['codeh', T.code], ['same', T.same], ['other', T.other], ['leave', T.menu], ['stoph', T.pause], ['goon', T.goon], ['quit', T.quit], ['keys', T.keys1]]) $(id).textContent = s; $('name').setAttribute('aria-label', T.name); $('open').checked = x.open; A.forEach(image); menu(); if (x.go === 'lan') { people([]); show('lan'); } if (x.go === 'mine') $('mine').click(); },
    me(x) { me = x.me; }, people(x) { people(x.all); }, invited(x) { from = x.id; people(friends); Fx.sound.take(2); if (screen !== 'lan') toast(T.invited.replace('{0}', x.name)); }, refused() { asked = ''; toast(T.refused); if (screen === 'code') show('lan'); people(friends); },
    code(x) { $('four').textContent = x.code; $('codep').textContent = T.codep; $('same').disabled = $('other').disabled = false; show('code'); },
    ready(x) { scene(x.arena); Fx.clear(); Fx.wake(); rest(0); rest(1); for (const v of V) v.win = v.lose = v.gain = 0; cam.x = 500; cam.z = 1; sent = [-1, -1]; asked = from = ''; m = {mode: x.mode, record: x.record, fighters: x.fighters, side: x.side, a: null, b: null, at: now, phase: 'intro', since: now, tug: .5, shown: 0, took: 0}; show('fight'); document.activeElement?.blur?.(); Fx.sound.slam(); },
    scores(x) { $('scores').textContent = x.all.length ? T.scores + ': ' + x.all.map(([n, a, b]) => `${n} ${a}–${b}`).join(' · ') : ''; }, wants() { if (m) { m.wants = 1; Fx.sound.take(2); if (screen === 'end' && !$('again').disabled) ask(); toast(T.wants); } }, left() { if (m) { m.left = 1; if (screen === 'end') ask(); toast(T.left); } },
    state, paused() { if (m) m.wait = now; }, back() { if (m) m.wait = 0; }, over(x) { if (m) { m.result = x; me = x.me; } }, gone() { m = null; Fx.song(false); toast(T.gone); people([]); show('lan'); }, trouble(x) { toast(x.text); if (screen === 'code') show('lan'); }};
  requestAnimationFrame(frame);
  return {on: x => { const f = hear[x.k]; if (f) f(x); }, peek: () => ({screen, phase: m && m.phase, tick: m && m.b && m.b.tick, score: m && m.b && m.b.players.map(p => p.score), bits: Fx.count()})};
})();
