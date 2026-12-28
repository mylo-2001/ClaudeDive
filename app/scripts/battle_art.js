/* The fighters of /battle: own creatures of the sea, drawn from parts. Feet stand on 0,0; up is negative; they look to the right.
   Only numbers choose the parts, so nothing that another computer sends is ever drawn as it came. */
'use strict';
const Art = (() => {
  const INK = '#0e1626', TAU = Math.PI * 2, sin = Math.sin, cos = Math.cos, max = Math.max, min = Math.min, abs = Math.abs;
  const mix = (a, b, t) => a + (b - a) * t, clamp = (v, a = 0, b = 1) => max(a, min(b, v)), out = t => 1 - (1 - t) ** 3;
  // base, shade, light, belly, accent
  const COLORS = [
    ['#f0785a', '#c04a3e', '#ffb294', '#ffe2cf', '#ffd166'], ['#22a7a1', '#12706f', '#6fe0d2', '#d8fbf1', '#ff8f6b'], ['#f6bd3b', '#c9811d', '#ffe48b', '#fff6d6', '#3a7bd5'],
    ['#8b6ce0', '#593fa8', '#c0a8ff', '#ece4ff', '#ffcf5c'], ['#7cc24a', '#46832c', '#bdec86', '#f2ffd9', '#e2558b'], ['#4d9df0', '#2563b4', '#9fd0ff', '#e6f4ff', '#ffb03a'],
    ['#f17fae', '#bb4a80', '#ffbdd6', '#fff0f6', '#5ad1c8'], ['#f3efe4', '#bfb6a4', '#ffffff', '#fffdf6', '#e4573d'], ['#33456f', '#1a2544', '#6f88c4', '#c6d3f2', '#5ff0d0'],
    ['#d8343f', '#8c1730', '#ff8377', '#ffe0d2', '#ffe066'], ['#8fe3cf', '#4fa596', '#d4fff2', '#ffffff', '#ff7ba8'], ['#4b2d8f', '#241056', '#b06bff', '#ffd9fb', '#4df3ff']];
  const GOLD = ['#ffc83d', '#b06a10', '#fff3b0', '#fff8dc', '#59f2ff'];
  const color = (n, t = 0) => n === 31 ? GOLD : COLORS[n] || COLORS[0];

  const P = {
    drop: new Path2D('M4,-108 C8,-88 39,-72 39,-43 C39,-19 21,-8 0,-8 C-21,-8 -39,-19 -39,-43 C-39,-72 -6,-84 4,-108Z'),
    octo: new Path2D('M-39,-50 C-42,-90 -22,-104 0,-104 C22,-104 42,-90 39,-50 C38,-34 31,-23 22,-19 L-22,-19 C-31,-23 -38,-34 -39,-50Z'),
    puff: new Path2D('M0,-87 C25,-87 42,-68 42,-46 C42,-22 24,-8 0,-8 C-24,-8 -42,-22 -42,-46 C-42,-68 -25,-87 0,-87Z'),
    shark: new Path2D('M-29,-12 C-43,-40 -36,-86 6,-107 C26,-98 43,-76 40,-46 C38,-21 25,-8 0,-8 C-13,-8 -23,-8 -29,-12Z'),
    axo: new Path2D('M-43,-58 C-43,-84 -23,-95 0,-95 C23,-95 43,-84 43,-58 C43,-43 31,-37 27,-31 C29,-16 18,-8 0,-8 C-18,-8 -29,-16 -27,-31 C-31,-37 -43,-43 -43,-58Z'),
    turtle: new Path2D('M-27,-14 C-34,-34 -27,-52 -14,-58 C-24,-70 -16,-99 8,-99 C32,-99 40,-74 28,-60 C34,-44 34,-26 26,-14 C16,-7 -16,-7 -27,-14Z'),
    jelly: new Path2D('M-42,-44 C-46,-90 -22,-106 0,-106 C22,-106 46,-90 42,-44 C34,-35 28,-48 20,-40 C13,-33 7,-46 0,-40 C-7,-33 -13,-46 -20,-40 C-28,-33 -34,-35 -42,-44Z'),
    diver: new Path2D('M-24,-12 C-31,-26 -29,-38 -24,-46 C-38,-52 -41,-66 -40,-74 C-38,-94 -20,-104 0,-104 C20,-104 38,-94 40,-74 C41,-66 38,-52 24,-46 C29,-38 31,-26 24,-12 C14,-7 -14,-7 -24,-12Z'),
    king: new Path2D('M-30,-12 C-43,-34 -38,-60 -30,-74 C-26,-96 -6,-107 10,-104 C24,-102 42,-92 47,-76 C48,-66 41,-59 36,-56 C42,-36 36,-14 22,-9 C8,-6 -18,-7 -30,-12Z')};
  // where the face, the hat and the arms sit
  const BODY = [
    {p: P.drop, face: [9, -50, 1], hat: [3, -88, .82], arm: -33}, {p: P.octo, face: [7, -58, 1.05], hat: [0, -98, 1], arm: -31, legs: 'tent'}, {p: P.puff, face: [11, -52, 1.08], hat: [0, -83, 1], arm: -32},
    {p: P.shark, face: [13, -60, .95], hat: [6, -98, .78], arm: -33}, {p: P.axo, face: [8, -62, 1.12], hat: [0, -90, 1], arm: -32}, {p: P.turtle, face: [13, -76, .84], hat: [8, -94, .8], arm: -37},
    {p: P.jelly, face: [7, -66, 1.05], hat: [0, -101, 1], arm: -40, legs: 'none'}, {p: P.diver, face: [6, -73, .86], hat: [0, -101, .95], arm: -36}];
  const KING = {p: P.king, face: [18, -76, 1], hat: [0, -98, .95], arm: -42};
  const body = n => n === 31 ? KING : BODY[n] || BODY[0];

  const line = (g, w, fill, ink = 5) => { g.lineCap = g.lineJoin = 'round'; if (ink) { g.strokeStyle = INK; g.lineWidth = w + ink; g.stroke(); } g.strokeStyle = fill; g.lineWidth = w; g.stroke(); };
  const shape = (g, fill, ink = 4.5) => { g.lineJoin = 'round'; if (ink) { g.strokeStyle = INK; g.lineWidth = ink; g.stroke(); } g.fillStyle = fill; g.fill(); };
  const oval = (g, x, y, a, b = a, r = 0) => { g.beginPath(); g.ellipse(x, y, a, b, r, 0, TAU); };
  const poly = (g, ...q) => { g.beginPath(); g.moveTo(q[0], q[1]); for (let i = 2; i < q.length; i += 2) g.lineTo(q[i], q[i + 1]); g.closePath(); };

  // ---- what is behind the body
  function behind(g, n, c, p) {
    const t = p.t;
    if (n === 2) for (let i = 0; i < 13; i++) { const a = Math.PI * .86 + i / 12 * Math.PI * 1.28, r = 40, l = 13 + 3 * sin(t * 3 + i) + 12 * (p.hurt || 0) + 9 * (p.dash ? 1 : 0); poly(g, cos(a - .13) * r, -47 + sin(a - .13) * r, cos(a) * (r + l), -47 + sin(a) * (r + l), cos(a + .13) * r, -47 + sin(a + .13) * r); shape(g, c[4]); }
    if (n === 3) { const w = sin(t * 5) * 6; g.beginPath(); g.moveTo(-24, -26); g.quadraticCurveTo(-46, -26, -62 , -50 + w); g.quadraticCurveTo(-55, -28 + w * .5, -66, -8 + w); g.quadraticCurveTo(-42, -8, -22, -14); shape(g, c[1]); poly(g, -26, -82, -56, -92 + w * .4, -36, -52); shape(g, c[1]); }
    if (n === 4) for (const s of [-1, 1]) for (let i = 0; i < 3; i++) { const a = (s < 0 ? Math.PI : 0) + s * (-.75 + i * .5) + sin(t * 2.6 + i + s) * .09, x = s * 36, y = -66 + i * 6, l = 31 - abs(i - 1) * 4; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + cos(a) * l * .6, y + sin(a) * l * .6 - 5, x + cos(a) * l, y + sin(a) * l); line(g, 8, c[4], 5); for (let k = 1; k < 4; k++) { const q = k / 4; oval(g, x + cos(a) * l * q, y + sin(a) * l * q - 4, 4.4 - q, 5.6 - q); g.fillStyle = c[2]; g.fill(); } }
    if (n === 5) { oval(g, -15, -42, 37, 37, -.12); shape(g, c[4], 6); g.save(); oval(g, -15, -42, 36, 36, -.12); g.clip(); g.fillStyle = 'rgba(0,0,0,.2)'; oval(g, -7, -31, 37, 34); g.fill(); g.strokeStyle = 'rgba(14,22,38,.55)'; g.lineWidth = 3; for (let i = 0; i < 6; i++) { const a = i / 6 * TAU + .3; g.beginPath(); g.moveTo(-23 + cos(a) * 13, -44 + sin(a) * 13); g.lineTo(-23 + cos(a) * 44, -44 + sin(a) * 44); g.moveTo(-23 + cos(a) * 13, -44 + sin(a) * 13); g.lineTo(-23 + cos(a + TAU / 6) * 13, -44 + sin(a + TAU / 6) * 13); g.stroke(); } oval(g, -29, -62, 13, 6, -.6); g.fillStyle = 'rgba(255,255,255,.38)'; g.fill(); g.restore(); }
    if (n === 6) { g.globalAlpha *= .85; for (let i = 0; i < 6; i++) { const x = -29 + i * 11.6; g.beginPath(); g.moveTo(x, -42); for (let k = 1; k <= 6; k++) g.lineTo(x + sin(t * 3.4 + i * .8 + k * .75) * k * 1.5 - (p.lean || 0) * k * 5, -42 + k * (5.4 + i % 2)); line(g, i % 2 ? 3.4 : 5.4, i % 2 ? c[4] : c[2], 3.4); } g.globalAlpha /= .85; }
    if (n === 7) { g.beginPath(); g.roundRect(-45, -54, 21, 40, 7); shape(g, c[4]); g.fillStyle = 'rgba(255,255,255,.35)'; g.fillRect(-41, -49, 4, 28); }
    if (n === 31) { // two sails of light, and a long tail
      for (const [k, d] of [[1, 0], [.8, .5]]) { const f = sin(t * 2.4 + d) * .13 + (p.air ? -.32 : 0) + (p.win ? -.25 : 0); g.save(); g.translate(-16, -62); g.rotate(f - d * .45); g.scale(k, k); const w = g.createLinearGradient(0, 0, -72, -46); w.addColorStop(0, '#ff9d2e'); w.addColorStop(.55, '#ffdf6e'); w.addColorStop(1, '#6ff6ff'); g.beginPath(); g.moveTo(4, 8); g.quadraticCurveTo(-22, -52, -78, -64); g.quadraticCurveTo(-66, -46, -72, -30); g.quadraticCurveTo(-54, -26, -56, -8); g.quadraticCurveTo(-36, -8, -32, 10); g.quadraticCurveTo(-14, 4, 4, 8); shape(g, w); g.strokeStyle = 'rgba(120,60,0,.5)'; g.lineWidth = 2.2; for (const [x, y] of [[-72, -30], [-56, -8], [-66, -56]]) { g.beginPath(); g.moveTo(0, 4); g.quadraticCurveTo(x * .5, y * .8 - 6, x, y); g.stroke(); } g.restore(); }
      g.beginPath(); g.moveTo(-18, -18); for (let k = 1; k <= 7; k++) g.lineTo(-18 - k * 8.5, -18 - sin(k * .62) * 13 + sin(t * 3 - k * .7) * k * 1.3 + k * 1.6); line(g, 14, c[0], 5.5); const e = 7, tx = -18 - e * 8.5, ty = -18 - sin(e * .62) * 13 + sin(t * 3 - e * .7) * e * 1.3 + e * 1.6; poly(g, tx + 6, ty, tx - 10, ty - 17, tx - 6, ty - 2, tx - 22, ty + 3, tx - 4, ty + 9); shape(g, c[4]); }
  }

  function feet(g, n, c, p) {
    const how = body(n).legs, t = p.t, ph = p.step || 0;
    if (how === 'none') return;
    if (how === 'tent') { for (let i = 0; i < 5; i++) { const s = i - 2, x = s * 14, w = sin(ph + i * 1.7) * 9 * p.run + sin(t * 2.4 + i) * 2.4, up = p.air ? 9 : max(0, sin(ph + i * 1.7 + 1.5)) * 8 * p.run; g.beginPath(); g.moveTo(x * .8, -26); g.bezierCurveTo(x * 1.05, -14, x * 1.3 + w, -14, x * 1.45 + w + s * 2, -5 - up); line(g, 12.5, i % 2 ? c[0] : c[1], 5); } return; }
    for (const s of [-1, 1]) { const a = ph + (s > 0 ? Math.PI : 0), x = s * 14 + sin(a) * 13 * p.run - (p.lean || 0) * 6, y = p.air ? -9 + s * 3 : -max(0, cos(a)) * 11 * p.run; oval(g, x + 4, y - 5.5, 14, 8, p.air ? .5 : -cos(a) * .3 * p.run); shape(g, n === 7 ? c[4] : c[1], 5); }
  }

  function arm(g, c, x, y, hx, hy, w = 11) { g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo((x + hx) / 2 + 3, max(y, hy) + 9, hx, hy); line(g, w, c[0], 5); oval(g, hx, hy, w * .72); shape(g, c[2], 4); }

  // ---- the face
  function face(g, n, eyes, c, p) {
    const [x, y, k] = body(n).face, t = p.t, hurt = p.hurt > .15, happy = p.win, sad = p.lose;
    const shut = !hurt && (t + (p.seed || 0)) % 3.7 < .12, look = (p.look || 0) * 2.2;
    g.save(); g.translate(x, y); g.scale(k, k);
    if (n === 7) { oval(g, 0, 0, 34, 27); shape(g, c[4], 5); oval(g, 0, 0, 28, 21.5); g.fillStyle = '#17324d'; g.fill(); oval(g, -12, -11, 9, 3.4, -.5); g.fillStyle = 'rgba(255,255,255,.55)'; g.fill(); }
    const L = -11, R = 13, ink = n === 7 ? '#b9f4ff' : INK, white = n === 7 ? 'rgba(0,0,0,0)' : '#fff';
    const both = f => { for (const e of [L, R]) f(e, e === L ? -1 : 1); };
    g.strokeStyle = ink; g.lineWidth = 3.6; g.lineCap = g.lineJoin = 'round';
    if (hurt) both((e, s) => { g.beginPath(); g.moveTo(e - 5 * -s, -5); g.lineTo(e + 4 * -s, 0); g.lineTo(e - 5 * -s, 5); g.stroke(); });
    else if (happy && eyes !== 4) both(e => { g.beginPath(); g.arc(e, 2.4, 6, Math.PI * 1.1, Math.PI * 1.9); g.stroke(); });
    else if (eyes === 4) { g.beginPath(); g.roundRect(-23, -8.5, 47, 15, 7); shape(g, INK, 3); g.save(); g.clip(); const w = g.createLinearGradient(-23, -8, 24, 8); w.addColorStop(0, c[4]); w.addColorStop(1, c[2]); g.globalAlpha = .85; g.fillStyle = w; g.fillRect(-20, -6, 41, 10); g.globalAlpha = .7; g.fillStyle = '#fff'; const q = -30 + t * 26 % 90; poly(g, q, 8, q + 9, -10, q + 14, -10, q + 5, 8); g.fill(); g.restore(); }
    else if (eyes === 6) { oval(g, 2, -1, 14.5, shut ? 2 : 14.5); shape(g, '#fff', 4.5); if (!shut) { oval(g, 5 + look, -1, 7.4); g.fillStyle = c[4]; g.fill(); oval(g, 6 + look, -1, 4); g.fillStyle = INK; g.fill(); oval(g, 3.5 + look, -4.5, 2.4); g.fillStyle = '#fff'; g.fill(); } }
    else if (shut) both(e => { g.beginPath(); g.moveTo(e - 5.5, 1); g.lineTo(e + 5.5, 1); g.stroke(); });
    else if (eyes === 31) both((e, s) => { g.save(); g.shadowColor = '#5cf5ff'; g.shadowBlur = 16; g.beginPath(); g.moveTo(e - 8, s < 0 ? -7 : -2); g.quadraticCurveTo(e, s < 0 ? -2 : -9, e + 8, s < 0 ? -2 : -7); g.quadraticCurveTo(e + 3, 7, e - 5, 4); g.closePath(); g.fillStyle = '#e8feff'; g.fill(); g.restore(); g.strokeStyle = INK; g.lineWidth = 2.6; g.stroke(); oval(g, e + 1.5 + look, -.5, 2, 4); g.fillStyle = '#0b5c80'; g.fill(); });
    else both((e, s) => {
      const r = eyes === 3 ? 8.6 : 7.4;
      oval(g, e, 0, r * .86, r * (eyes === 2 ? .8 : 1.14)); if (white !== 'rgba(0,0,0,0)') { g.fillStyle = white; g.fill(); g.strokeStyle = INK; g.lineWidth = 2.6; g.stroke(); }
      oval(g, e + 1.6 + look, .8, r * .54, r * .74); g.fillStyle = eyes === 3 ? c[4] : ink; g.fill(); if (eyes === 3) { oval(g, e + 1.8 + look, 1.4, 2.6, 3.6); g.fillStyle = INK; g.fill(); }
      oval(g, e + look, -2.6, 2.1); g.fillStyle = n === 7 ? '#17324d' : '#fff'; g.fill(); if (eyes === 3) { oval(g, e + 4 + look, 3.6, 1.4); g.fill(); }
      g.strokeStyle = ink; g.lineWidth = 3.6; g.beginPath();
      if (eyes === 1 || p.atk >= 0) { g.moveTo(e - 7.5, s < 0 ? -12.5 : -7.5); g.lineTo(e + 7.5, s < 0 ? -7.5 : -12.5); g.stroke(); }
      else if (eyes === 2) { g.fillStyle = c[1]; g.beginPath(); g.ellipse(e, -3.4, 8, 5.4, 0, Math.PI, TAU); g.fill(); g.moveTo(e - 8, -3); g.lineTo(e + 8, -3); g.stroke(); }
      else if (eyes === 5) { g.lineWidth = 2.6; for (const q of [-5, 0, 5]) { g.moveTo(e + q, -8); g.lineTo(e + q * 1.5, -13); } g.stroke(); }
      else if (eyes === 7) { g.lineWidth = 6; g.globalAlpha *= .8; g.strokeStyle = c[4]; g.moveTo(e - 1, 8); g.lineTo(e - 1, 14); g.stroke(); g.globalAlpha /= .8; }
      else if (sad) { g.moveTo(e - 7, s < 0 ? -9 : -13); g.lineTo(e + 7, s < 0 ? -13 : -9); g.stroke(); } });
    if (n !== 7 && n !== 31) for (const e of [L - 7, R + 7]) { oval(g, e, 9.5, 4.6, 2.8); g.fillStyle = 'rgba(255,90,110,.38)'; g.fill(); }
    g.strokeStyle = ink; g.lineWidth = 3.4; g.beginPath();
    const my = n === 7 ? 11 : 12;
    if (happy || p.atk >= 0) { g.moveTo(-6, my - 2); g.quadraticCurveTo(1, my + (happy ? 1 : -1), 9, my - 2); g.quadraticCurveTo(8, my + 9, 1, my + 9); g.quadraticCurveTo(-6, my + 9, -6, my - 2); g.fillStyle = n === 7 ? '#b9f4ff' : '#7c1c35'; g.fill(); g.stroke(); if (n === 3 || n === 31) { g.fillStyle = '#fff'; poly(g, -4, my, 0, my, -2, my + 4); g.fill(); poly(g, 3, my, 7, my, 5, my + 4); g.fill(); } }
    else if (hurt) { oval(g, 1, my + 3, 4.4, 5); g.fillStyle = '#7c1c35'; g.fill(); g.stroke(); }
    else if (sad) { g.moveTo(-5, my + 4); g.quadraticCurveTo(1, my - 2, 8, my + 4); g.stroke(); }
    else { g.moveTo(-5, my); g.quadraticCurveTo(1, my + 6, 8, my - 1); g.stroke(); if (n === 3 || n === 31) { g.fillStyle = '#fff'; poly(g, 3, my + 1.6, 7, my, 6, my + 5.4); g.fill(); } }
    g.restore();
  }

  function hat(g, n, h, c, p) {
    if (!h) return;
    const [x, y, k] = body(n).hat, t = p.t, a = c[4];
    g.save(); g.translate(x, y - (p.hop || 0)); g.rotate((p.lean || 0) * -.12 + sin(t * 2) * .02); g.scale(k, k);
    if (h === 1) { g.beginPath(); g.moveTo(-26, 4); g.quadraticCurveTo(-28, -17, 0, -18); g.quadraticCurveTo(28, -17, 26, 4); g.quadraticCurveTo(0, -4, -26, 4); shape(g, '#fff', 5); g.beginPath(); g.moveTo(-27, 4); g.quadraticCurveTo(0, -4, 27, 4); line(g, 7, '#24407a', 4); oval(g, 0, -8, 5); shape(g, '#ffcf4a', 2.5); }
    if (h === 2) { oval(g, 0, 1, 40, 9, .03); shape(g, '#e9b65a', 5); g.beginPath(); g.moveTo(-20, 0); g.quadraticCurveTo(-18, -22, 0, -22); g.quadraticCurveTo(18, -22, 20, 0); g.closePath(); shape(g, '#f7cf7c', 5); g.beginPath(); g.moveTo(-20, -1); g.quadraticCurveTo(0, 5, 20, -1); line(g, 6, '#e14b3c', 0); }
    if (h === 3) { g.beginPath(); g.arc(0, 13, 33, Math.PI * 1.1, Math.PI * 1.9); line(g, 6, INK, 0); g.beginPath(); g.arc(0, 13, 33, Math.PI * 1.1, Math.PI * 1.9); line(g, 3, a, 0); for (const s of [-1, 1]) { g.beginPath(); g.roundRect(s * 35 - 7, 2, 14, 24, 6); shape(g, a, 5); } }
    if (h === 4) { g.beginPath(); g.moveTo(-40, 5); g.quadraticCurveTo(-30, -11, -22, -10); g.quadraticCurveTo(0, -33, 22, -10); g.quadraticCurveTo(30, -11, 40, 5); g.quadraticCurveTo(0, -7, -40, 5); shape(g, '#23232e', 5); g.strokeStyle = '#ffcf4a'; g.lineWidth = 2.6; g.beginPath(); g.moveTo(-34, 1); g.quadraticCurveTo(0, -11, 34, 1); g.stroke(); oval(g, 0, -14, 5.4); g.fillStyle = '#fff'; g.fill(); g.fillRect(-3, -10, 6, 4); g.fillStyle = INK; oval(g, -2, -14, 1.3); g.fill(); oval(g, 2, -14, 1.3); g.fill(); }
    if (h === 5) { g.save(); g.rotate(-.1); poly(g, -21, 3, 2, -48, 21, 3); shape(g, '#5b3fc4', 5); g.save(); poly(g, -21, 3, 2, -48, 21, 3); g.clip(); g.fillStyle = '#ffe27a'; for (const [u, v, r] of [[-7, -8, 3.4], [6, -20, 2.7], [0, -34, 2], [11, -5, 2.4]]) { oval(g, u, v, r * (1 + .2 * sin(t * 4 + u))); g.fill(); } g.restore(); oval(g, 0, 3, 32, 6.5); shape(g, '#4a2fae', 5); g.restore(); }
    if (h === 6) for (const [u, v, r, f] of [[-17, -1, 8, a], [0, -7, 11, '#ff8fb8'], [17, -1, 8, '#fff']]) { for (let i = 0; i < 5; i++) { const w = i / 5 * TAU + t * .2; oval(g, u + cos(w) * r * .72, v + sin(w) * r * .72, r * .54); shape(g, f, 3); } for (let i = 0; i < 5; i++) { const w = i / 5 * TAU + t * .2; oval(g, u + cos(w) * r * .72, v + sin(w) * r * .72, r * .52); g.fillStyle = f; g.fill(); } oval(g, u, v, r * .4); g.fillStyle = '#ffd34d'; g.fill(); }
    if (h === 7) { for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * 9, 2); g.quadraticCurveTo(s * 13, -16, s * 19 + sin(t * 5 + s) * 3, -26); line(g, 3.4, c[0], 4); oval(g, s * 19 + sin(t * 5 + s) * 3, -28, 6); g.save(); g.shadowColor = a; g.shadowBlur = 14; shape(g, a, 3); g.restore(); } }
    if (h === 8) for (const s of [-1, 1]) { g.beginPath(); g.moveTo(s * 10, 5); g.quadraticCurveTo(s * 36, 2, s * 32, -30); g.quadraticCurveTo(s * 22, -10, s * 7, -9); g.closePath(); shape(g, '#f3e6cc', 5); g.strokeStyle = 'rgba(120,80,40,.45)'; g.lineWidth = 2; for (const q of [.3, .55]) { g.beginPath(); g.moveTo(s * (14 + 14 * q), 1 - 22 * q); g.lineTo(s * (20 + 16 * q), 5 - 22 * q); g.stroke(); } }
    if (h === 9) { g.beginPath(); g.moveTo(-28, 5); g.quadraticCurveTo(-32, -24, 0, -26); g.quadraticCurveTo(32, -24, 28, 5); g.quadraticCurveTo(0, -5, -28, 5); shape(g, a, 5); poly(g, -4, -24, 0, -45, 4, -24); shape(g, '#e8edf6', 4); g.beginPath(); g.moveTo(-28, 4); g.quadraticCurveTo(0, -6, 28, 4); line(g, 8, '#dfe6f2', 4); }
    if (h === 31) { g.save(); g.translate(0, -5 + sin(t * 2.2) * 2.4); g.shadowColor = '#ffd76a'; g.shadowBlur = 22; const w = g.createLinearGradient(-26, 0, 26, 0); w.addColorStop(0, '#d98a12'); w.addColorStop(.5, '#fff2a8'); w.addColorStop(1, '#e79a1c'); poly(g, -27, 2, -31, -25, -14, -12, 0, -36, 14, -12, 31, -25, 27, 2); shape(g, w, 5); g.shadowBlur = 0; for (const [u, v, q] of [[-31, -27, 4], [0, -39, 5.4], [31, -27, 4]]) { oval(g, u, v, q); shape(g, '#7ff6ff', 3); } for (const u of [-14, 0, 14]) { oval(g, u, -4, 3.4); g.fillStyle = u ? '#ff5f7e' : '#59f2ff'; g.fill(); } g.restore(); }
    g.restore();
  }

  // ---- held at 0,0 and pointing up
  function weapon(g, n, c, t) {
    const a = c[4];
    if (n === 1) { poly(g, -3.5, 14, 3.5, 14, 3, -26, -3, -26); shape(g, '#a8683a', 5); g.beginPath(); g.ellipse(0, -43, 12, 21, 0, 0, TAU); shape(g, '#e2a35d', 5); g.beginPath(); g.moveTo(0, -60); g.lineTo(0, -27); g.strokeStyle = a; g.lineWidth = 5; g.stroke(); }
    if (n === 2) { g.beginPath(); g.moveTo(0, 16); g.lineTo(0, -48); line(g, 5, '#d5dbe8', 5); g.beginPath(); g.moveTo(-13, -66); g.lineTo(-13, -52); g.quadraticCurveTo(-12, -42, 0, -42); g.quadraticCurveTo(12, -42, 13, -52); g.lineTo(13, -66); g.moveTo(0, -42); g.lineTo(0, -72); line(g, 5, a, 5); }
    if (n === 3) { g.beginPath(); g.moveTo(-6, -8); g.quadraticCurveTo(-13, -40, 5, -68); g.quadraticCurveTo(15, -36, 7, -8); g.closePath(); shape(g, '#ff7d6e', 5); g.beginPath(); g.moveTo(1, -12); g.quadraticCurveTo(-2, -36, 5, -56); g.strokeStyle = '#ffc2b5'; g.lineWidth = 4; g.stroke(); for (const [x, y] of [[-10, -28], [11, -38], [-6, -48]]) { oval(g, x, y, 4); shape(g, '#ff9f8f', 3); } g.beginPath(); g.moveTo(-13, -7); g.lineTo(13, -7); line(g, 6, a, 5); g.beginPath(); g.moveTo(0, -4); g.lineTo(0, 13); line(g, 6, '#6e4a7e', 5); }
    if (n === 4) { g.beginPath(); g.moveTo(0, 14); g.lineTo(0, -56); line(g, 7, '#7d8ca6', 5); g.beginPath(); g.moveTo(-24, -42); g.quadraticCurveTo(-21, -62, 0, -62); g.quadraticCurveTo(21, -62, 24, -42); line(g, 8, '#93a3bf', 5); for (const s of [-1, 1]) { poly(g, s * 24, -33, s * 16, -47, s * 33, -47); shape(g, '#93a3bf', 4); } g.beginPath(); g.moveTo(-12, -14); g.lineTo(12, -14); line(g, 6, a, 4); }
    if (n === 5) { g.beginPath(); g.moveTo(0, 14); g.lineTo(0, -36); line(g, 5, '#f7f2ff', 5); oval(g, 0, -50, 14); line(g, 5, a, 5); g.save(); oval(g, 0, -50, 11.5); const w = g.createRadialGradient(-4, -54, 1, 0, -50, 13); w.addColorStop(0, 'rgba(255,255,255,.9)'); w.addColorStop(.5, 'rgba(150,230,255,.35)'); w.addColorStop(1, 'rgba(255,170,240,.6)'); g.fillStyle = w; g.fill(); g.restore(); oval(g, 13, -68 + sin(t * 4) * 3, 4.4); g.strokeStyle = '#d9f6ff'; g.lineWidth = 2; g.stroke(); }
    if (n === 6) { g.save(); g.rotate(sin(t * 9) * .07); g.beginPath(); g.moveTo(0, 6); g.quadraticCurveTo(-17, -24, -3, -58); g.quadraticCurveTo(18, -28, 0, 6); shape(g, '#7cc7e8', 5); g.beginPath(); g.moveTo(1, 0); g.quadraticCurveTo(12, -26, -1, -50); g.quadraticCurveTo(4, -24, 1, 0); g.fillStyle = '#eafaff'; g.fill(); poly(g, 0, 2, -12, 18, 0, 13, 12, 18); shape(g, '#4b9bc4', 5); oval(g, -3, -44, 3.4); g.fillStyle = '#fff'; g.fill(); oval(g, -3, -44, 1.8); g.fillStyle = INK; g.fill(); g.restore(); }
    if (n === 7) { g.beginPath(); g.moveTo(0, 6); g.lineTo(0, -58); line(g, 4, '#e9edf5', 5); g.beginPath(); g.moveTo(0, 6); g.quadraticCurveTo(0, 17, 9, 14); line(g, 5, '#a8683a', 4); poly(g, -9, -16, 0, -68, 9, -16, 4.5, -20, 0, -15, -4.5, -20); shape(g, a, 5); g.beginPath(); g.moveTo(0, -64); g.lineTo(-3, -20); g.strokeStyle = 'rgba(255,255,255,.55)'; g.lineWidth = 3; g.stroke(); }
    if (n === 31) { g.save(); g.shadowColor = '#6ff6ff'; g.shadowBlur = 20; g.beginPath(); g.moveTo(0, 24); g.lineTo(0, -58); line(g, 6, '#ffd45e', 5); g.shadowBlur = 26; g.beginPath(); g.moveTo(-20, -86); g.quadraticCurveTo(-25, -60, -12, -53); g.quadraticCurveTo(0, -47, 12, -53); g.quadraticCurveTo(25, -60, 20, -86); g.moveTo(0, -50); g.lineTo(0, -96); line(g, 6.5, '#fff1a6', 5); g.restore(); oval(g, 0, -52, 7.4); shape(g, '#59f2ff', 4); oval(g, -2, -54.5, 2.4); g.fillStyle = '#fff'; g.fill(); for (const y of [2, -12]) { g.beginPath(); g.moveTo(-4, y); g.lineTo(4, y - 4); g.strokeStyle = '#a45f0a'; g.lineWidth = 3; g.stroke(); } }
  }

  // ---- around the fighter; back is true for the half that is behind it
  function aura(g, n, c, p, back) {
    if (!n) return;
    const t = p.t, add = f => { g.save(); g.globalCompositeOperation = 'lighter'; f(); g.restore(); };
    if (n === 1) for (let i = 0; i < 7; i++) { if ((i % 2 === 0) !== back) continue; const q = (t * .32 + i / 7) % 1; oval(g, sin(i * 2.4 + t) * 46, -4 - q * 124, 3 + i % 3 * 2); g.globalAlpha = min(1, 4 * q, 3 * (1 - q)) * .9; g.strokeStyle = '#d8f7ff'; g.lineWidth = 2; g.stroke(); g.fillStyle = 'rgba(190,240,255,.22)'; g.fill(); g.globalAlpha = 1; }
    if (n === 2) { g.save(); g.translate(0, -7); g.scale(1, .28); g.lineCap = 'round'; for (let i = 0; i < 3; i++) { g.beginPath(); g.arc(0, 0, 52 + i * 7, t * (2.4 - i * .5) + (back ? Math.PI : 0) , t * (2.4 - i * .5) + (back ? TAU : Math.PI) - .5); g.strokeStyle = ['#ffffff', '#9fe6ff', '#4fb6ef'][i]; g.globalAlpha = .8; g.lineWidth = 7 - i * 1.6; g.stroke(); } g.restore(); }
    if (n === 3 && !back) add(() => { g.strokeStyle = '#a5f3ff'; g.lineCap = 'round'; for (let i = 0; i < 4; i++) { if (sin(t * 11 + i * 2.1) < .25) continue; const r = Math.floor(t * 18) + i * 7, q = k => { const v = sin(r * 12.99 + k * 78.2) * 43758.5; return v - Math.floor(v); }; let x = (q(1) - .5) * 92, y = -q(2) * 104; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 4; k++) g.lineTo(x += (q(k + 3) - .5) * 24, y += (q(k + 9) - .5) * 24); g.lineWidth = 2.6; g.stroke(); } });
    if (n === 4) for (let i = 0; i < 9; i++) { if ((i % 2 === 0) !== back) continue; const q = (t * .22 + i / 9) % 1, x = sin(i * 1.9 + t * .7) * 52, y = -124 + q * 124; g.globalAlpha = min(1, 5 * q, 5 * (1 - q)); g.strokeStyle = '#fff'; g.lineWidth = 1.8; g.beginPath(); for (let k = 0; k < 3; k++) { const a = k * Math.PI / 3 + t; g.moveTo(x - cos(a) * 5, y - sin(a) * 5); g.lineTo(x + cos(a) * 5, y + sin(a) * 5); } g.stroke(); g.globalAlpha = 1; }
    if (n === 5) for (let i = 0; i < 8; i++) { const a = t * .9 + i / 8 * TAU; if ((sin(a) < 0) !== back) continue; g.save(); g.translate(cos(a) * 56, -50 + sin(a) * 15 + sin(t * 1.4 + i) * 13); g.rotate(a * 2); oval(g, 0, 0, 6.4, 3.4); g.fillStyle = i % 2 ? '#ffb3cf' : '#ff86b2'; g.fill(); g.restore(); }
    if (n === 6) add(() => { for (let i = 0; i < 9; i++) { const a = t * (.5 + i % 3 * .2) + i * 2.1; if ((sin(a) < 0) !== back) continue; const x = cos(a) * (42 + i % 3 * 8), y = -54 + sin(a * 1.3 + i) * 48, r = 11 * (.6 + .4 * sin(t * 4 + i)); const w = g.createRadialGradient(x, y, 0, x, y, r); w.addColorStop(0, '#f6ffb0'); w.addColorStop(.25, 'rgba(190,255,110,.7)'); w.addColorStop(1, 'rgba(120,255,90,0)'); g.fillStyle = w; g.fillRect(x - r, y - r, r * 2, r * 2); } });
    if (n === 7) add(() => { if (!back) return; for (let i = 0; i < 9; i++) { const x = -40 + i * 10, h = 40 + 30 * abs(sin(t * 5 + i * 1.3)); const w = g.createLinearGradient(0, 0, 0, -h - 40); w.addColorStop(0, 'rgba(70,150,255,.75)'); w.addColorStop(1, 'rgba(120,60,255,0)'); g.fillStyle = w; g.beginPath(); g.moveTo(x - 13, -4); g.quadraticCurveTo(x - 9, -h * .7, x + sin(t * 6 + i) * 7, -h - 42); g.quadraticCurveTo(x + 9, -h * .7, x + 13, -4); g.fill(); } });
    if (n === 31) {
      if (back) add(() => { g.save(); g.translate(0, -58); for (let i = 0; i < 12; i++) { const a = i / 12 * TAU + t * .16, l = 104 + 20 * sin(t * 2 + i * 2.3); const w = g.createLinearGradient(0, 0, cos(a) * l, sin(a) * l); w.addColorStop(0, 'rgba(255,214,110,.46)'); w.addColorStop(1, 'rgba(255,190,70,0)'); g.fillStyle = w; g.beginPath(); g.moveTo(0, 0); g.lineTo(cos(a - .085) * l, sin(a - .085) * l); g.lineTo(cos(a + .085) * l, sin(a + .085) * l); g.fill(); } g.restore(); });
      for (let i = 0; i < 7; i++) { const a = t * 1.25 + i / 7 * TAU; if ((sin(a) < 0) !== back) continue; const x = cos(a) * 68, y = -52 + sin(a) * 19; for (let k = 3; k > 0; k--) { const b = a - k * .09; oval(g, cos(b) * 68, -52 + sin(b) * 19, 4.4 - k); g.fillStyle = `rgba(140,246,255,${.42 - k * .1})`; g.fill(); } oval(g, x, y, 6.4); const w = g.createRadialGradient(x - 2, y - 2, 0, x, y, 7); w.addColorStop(0, '#fff'); w.addColorStop(.6, '#c9fbff'); w.addColorStop(1, '#54cfe8'); shape(g, w, 2.4); }
    }
  }

  /* p: t time, run 0..1, step phase of the legs, air, vy, dash, atk -1 or 0..1, spec -1 or 0..1, hurt 0..1, win, lose, lean, sx, sy, seed */
  function draw(g, parts, p, o = {}) {
    p = Object.assign({t: 0, run: 0, step: 0, atk: -1, spec: -1, hurt: 0, sx: 1, sy: 1, lean: 0, seed: 0}, p);
    const n = parts.body, b = body(n), c = color(parts.color, p.t), breath = sin(p.t * 2.6 + p.seed) * .018 * (1 - p.run), soft = o.plain;
    g.save();
    if (!soft) aura(g, parts.aura, c, p, true);
    const lift = b.legs === 'none' ? 11 + sin(p.t * 2.4 + p.seed) * 5 : p.win ? abs(sin(p.t * 7)) * 15 : abs(sin(p.step)) * 4.5 * p.run;
    g.save(); g.translate(0, -lift); feet(g, n, c, Object.assign({}, p, {air: p.air || p.win && lift > 4})); g.restore();
    g.translate(0, -lift); g.rotate(p.lean * .2 + (p.hurt > 0 ? -.34 * p.hurt : 0) + (p.lose ? -.08 : 0)); g.scale(p.sx * (1 - breath), p.sy * (1 + breath) * (p.lose ? .93 : 1));
    // the far arm
    const at = p.spec >= 0 ? p.spec : p.atk, swing = at < 0 ? 0 : at < .3 ? out(at / .3) : 1 - clamp((at - .45) / .55), sway = sin(p.t * 2.6 + p.seed) * 2;
    if (p.win) arm(g, c, -24, b.arm, -44, b.arm - 36 + sway * 3); else arm(g, c, -25, b.arm, -36 - swing * 9 + sin(p.step) * 9 * p.run, b.arm + 15 + sway - (p.air ? 16 : 0));
    behind(g, n, c, p);
    // the body: a dark line, one flat shade, one light
    if (n === 6) g.globalAlpha *= .93;
    g.lineJoin = 'round'; g.strokeStyle = INK; g.lineWidth = 6.5; g.stroke(b.p);
    g.save(); g.clip(b.p); g.fillStyle = c[1]; g.fillRect(-60, -120, 120, 120); g.save(); g.translate(o.right ? 7 : -7, -7); g.fillStyle = c[0]; g.fill(b.p); g.restore();
    if (n === 31) { g.strokeStyle = 'rgba(176,106,16,.5)'; g.lineWidth = 2; for (let y = -60; y < 0; y += 9) for (let x = -44 + (y / 9 & 1) * 6; x < 48; x += 12) { g.beginPath(); g.arc(x, y, 6.4, .15, Math.PI - .15); g.stroke(); } const q = (p.t * 70) % 260 - 130; g.globalCompositeOperation = 'lighter'; const w = g.createLinearGradient(q - 24, 0, q + 24, 26); w.addColorStop(0, 'rgba(255,255,255,0)'); w.addColorStop(.5, 'rgba(255,250,210,.62)'); w.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = w; g.fillRect(-60, -120, 120, 120); g.globalCompositeOperation = 'source-over'; }
    if (parts.color === 11) { g.fillStyle = '#fff'; for (let i = 0; i < 16; i++) { g.globalAlpha = .35 + .6 * abs(sin(p.t * 2 + i * 1.7)); oval(g, sin(i * 7.3) * 36, -12 - abs(sin(i * 3.1)) * 86, .9 + i % 3 * .6); g.fill(); } g.globalAlpha = 1; }
    if (n !== 7 && n !== 6) { oval(g, n === 3 ? 12 : 8, -19, 25, 21); g.fillStyle = c[3]; g.globalAlpha = .92; g.fill(); g.globalAlpha = 1; }
    if (n === 7) { g.fillStyle = 'rgba(14,22,38,.28)'; g.fillRect(-40, -47, 80, 5); oval(g, 0, -26, 8); shape(g, c[4], 3.4); }
    oval(g, o.right ? 20 : -19, -80, 11, 6, o.right ? .7 : -.7); g.fillStyle = 'rgba(255,255,255,.5)'; g.fill(); oval(g, o.right ? 29 : -29, -65, 3.2, 4.4); g.fill();
    if (o.rim) { g.strokeStyle = o.rim; g.globalAlpha = .85; g.lineWidth = 7; g.save(); g.translate(o.right ? 2.5 : -2.5, 2); g.setLineDash([]); g.beginPath(); g.rect(o.right ? 14 : -60, -120, 46, 86); g.clip(); g.stroke(b.p); g.restore(); g.globalAlpha = 1; }
    g.restore();
    if (n === 3) { g.strokeStyle = INK; g.lineWidth = 2.6; for (let i = 0; i < 3; i++) { g.beginPath(); g.arc(-18 + i * 6, -42, 8, 1.9, 3.5); g.stroke(); } }
    if (n === 31) { g.beginPath(); for (const s of [0, 1]) { g.moveTo(40, -66 + s * 6); g.bezierCurveTo(58, -70 + s * 12, 58 + sin(p.t * 3 + s) * 5, -48 + s * 14, 72 + sin(p.t * 2.6 + s) * 4, -56 + s * 18 + sin(p.t * 4 + s) * 4); } line(g, 2.6, c[4], 3); for (const [x, y, r] of [[-18, -92, -.7], [-29, -78, -1.05], [-35, -61, -1.3]]) { g.save(); g.translate(x, y); g.rotate(r + sin(p.t * 5 + y) * .08); g.beginPath(); g.moveTo(-9, 5); g.quadraticCurveTo(-4, -22, 2, -27); g.quadraticCurveTo(5, -10, 9, 5); shape(g, c[4], 4.4); g.restore(); } }
    face(g, n, parts.eyes, c, p); hat(g, n, parts.hat, c, p);
    // the near arm with what it holds; the swing goes over the head and down to the front
    let hx = 42 + sin(p.step + Math.PI) * 6 * p.run, hy = b.arm + 9 + sway, r = .42 + sway * .02 + p.run * .16;
    if (at >= 0) { const q = at < .26 ? out(at / .26) : 1, back = clamp((at - .5) / .5), a = mix(-1.15, 1.75, q) * (1 - back) + .42 * back; r = a; hx = mix(20 + 34 * sin(clamp(a + .7, 0, 2.2)), hx, back); hy = mix(b.arm - 28 * cos(a), hy, back); }
    if (p.win) { hx = 40; hy = b.arm - 40 + sway * 3; r = .12 + sin(p.t * 7) * .15; }
    if (p.lose) { hx = 34; hy = b.arm + 24; r = 2; }
    g.save(); g.translate(hx, hy); g.rotate(r); weapon(g, parts.weapon, c, p.t); g.restore();
    arm(g, c, 26, b.arm + 2, hx, hy);
    if (parts.weapon === 0 && at >= 0 && at < .5) { oval(g, hx + 4, hy, 14); shape(g, c[2], 4.5); }
    if (p.flash > 0) { g.globalAlpha = p.flash; g.fillStyle = '#fff'; g.fill(b.p); g.globalAlpha = 1; }
    g.restore();
    if (!soft) aura(g, parts.aura, c, p, false);
  }
  return {draw, color, weapon, INK, TAU, mix, clamp, out, oval, shape, line, poly};
})();
