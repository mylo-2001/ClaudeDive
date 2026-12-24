// Where every figure is and what it does. Half the height of the screen is 1; z comes towards the viewer.
const Acts = (() => {
  const TAU = 6.2832, G2 = -0.74, h = (i, k) => { const x = Math.sin(i * 91.7 + k * 47.3) * 4371.3; return x - Math.floor(x); };
  const mixed = (i, n) => { const k = [3, 7, 5, 1].find(v => n % v || v === 1); return (i * k) % n; }; // two groups stand between each other
  let beatAt = 0, hop = 0;
  function crowd(s, i, n, t, asp) { // several that share one field: soft ways that never meet for long
    const a = h(i, 1) * TAU, w = 0.34 + 0.16 * h(i, 2), lane = (i + 0.5) / n; return [(lane - 0.5) * 1.5 * asp + Math.sin(t * w + a) * 0.3 * asp, -1.5 + 1.7 * h(i, 3) + Math.sin(t * w * 1.3 + a * 2) * 0.35];
  }
  function at(s, i, n, t, asp, beat, all) {
    const cx = (s.px * 2 - 1) * asp, cy = 1 - s.py * 2, ph = h(i + s.seed, 5) * TAU, side = n > 1 ? (i - (n - 1) / 2) : 0, o = { x: cx, y: cy, z: 0, yaw: -0.6, pitch: 0, roll: 0, k: 1, ground: false };
    const go = (f, d = 0.05) => { const a = f(t), b = f(t + d); o.x = a[0]; o.y = a[1]; o.z = a[2]; const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2]; o.yaw = Math.atan2(-dz, dx); o.pitch = Math.atan2(dy, Math.hypot(dx, dz)) * 0.7; return Math.hypot(dx, dz) / d; };
    if (s.act === "fly") { const c = f => [Math.cos(f) * asp * 0.62 + side * 0.1, 0, -0.9 + Math.sin(f) * 1.25], w = 0.38 + 0.05 * h(i, 7); go(u => { const f = u * w + ph * (n > 1 ? 0.35 : 0) - side * 0.42 + 2.6, p = c(f); return [p[0], Math.max(cy, -0.1) * 0.7 + Math.sin(f * 2 + ph) * 0.16 + side * 0.07, p[2]]; }); o.roll = -0.32; }
    else if (s.act === "swim") { const w = 0.3 + 0.12 * h(i, 7); go(u => { const f = u * w + ph + side * 0.5; return [Math.cos(f) * asp * (0.45 + 0.3 * h(i, 8)), cy * 0.7 + side * 0.13 + Math.sin(f * 1.7) * 0.12, -0.7 + Math.sin(f) * (0.6 + 0.5 * h(i, 9))]; }); }
    else if (s.act === "walk") { const f = u => { const v = u * 0.16 + (n > 1 ? h(i, 4) * 2 : 0.2), q = Math.abs((v % 2) - 1), e = q * q * (3 - 2 * q); return [(e - 0.5) * 1.3 * asp, 0, -0.4 - (n > 1 ? h(i, 3) * 1.3 : 0) + Math.sin(v * 3) * 0.15]; }; go(f); o.ground = true; o.up = Math.abs(Math.sin(t * 5 + ph)) * 0.03; }
    else if (s.act === "chase") { const w = 0.62; go(u => { const f = u * w + (all.first + i) * (0.22 + s.size * 1.15); return [Math.cos(f) * asp * 0.66, 0, -0.75 + Math.sin(f) * 0.95 + Math.sin(f * 3) * 0.08]; }); o.ground = true; o.up = Math.abs(Math.sin(t * 6.5 + ph)) * 0.11; }
    else if (s.act === "play") { go(u => { const c = crowd(s, mixed(all.first + i, all.n), all.n, u, asp); return [c[0], 0, c[1]]; }, 0.1); const u = t / 1.25, me = Math.floor(u) % all.n === all.first + i, next = Math.floor(u + 1) % all.n === all.first + i; o.ground = true; o.up = me ? Math.sin((u % 1) * Math.PI) * 0.22 : Math.abs(Math.sin(t * 5.2 + ph)) * 0.07; if (me || next) o.look = true; }
    else if (s.act === "dance") { const row = i % 2, m = Math.ceil(n / 2), c = mixed(all.first + i, all.n) - (all.n - 1) / 2; o.x = n > 1 || all.n > 1 ? c * Math.min(2.2 * s.ps, (asp < 1 ? 1.75 : 1.65) * asp / all.n) : cx; o.z = all.n > 3 ? (row ? (asp < 1 ? -1.3 : -0.75) : 0) : 0; o.yaw = -1.2 + Math.sin(t * 2.1 + ph * 0.3) * 0.7; o.roll = Math.sin(t * 4.2) * 0.16; o.up = Math.abs(Math.sin(t * 4.2 + (i % 2) * 1.57)) * 0.1 + hop * 0.16; o.ground = true; o.k = 1 + hop * 0.06; }
    else if (s.act === "sail") { o.x = cx + Math.sin(t * 0.09 + ph) * asp * 0.35 + side * 0.7; o.z = -0.5 - h(i, 3) * 0.6 * (n > 1); o.yaw = Math.cos(t * 0.09 + ph) > 0 ? -0.35 : Math.PI + 0.35; o.water = -0.52; o.pitch = Math.sin(t * 0.9 + ph) * 0.05; o.roll = Math.sin(t * 0.7 + ph) * 0.06; o.up = Math.sin(t * 0.9 + ph + 1) * 0.02; }
    else if (s.act === "spin") { o.x += side * 0.6; o.yaw = t * 0.7 + ph * (n > 1); o.y += Math.sin(t * 0.8 + ph) * 0.04; }
    else if (s.act === "stand") { o.x += side * Math.min(0.62, 1.7 * asp / n); o.z = n > 2 ? -h(i, 3) * 0.7 : 0; o.ground = true; o.yaw = -0.65 + Math.sin(t * 0.45 + ph) * 0.35; }
    else if (s.act === "launch") { const u = (t - s.t0) * 0.5, v = u < 1.4 ? 0 : Math.pow(u - 1.4, 2) * 0.35; o.x += side * 0.5; o.ground = true; o.up = v % 4.2; o.x += u < 1.4 ? Math.sin(t * 50) * 0.006 : 0; o.yaw = t * 0.4; }
    else { o.x += side * Math.min(0.6, 1.7 * asp / n); o.y += Math.sin(t * 0.8 + ph) * 0.05 + (n > 1 ? (h(i, 6) - 0.5) * 0.4 : 0); o.yaw = -0.6 + Math.sin(t * 0.4 + ph) * 0.55; }
    return o;
  }
  // what the face shows now: the mood they asked for, or what fits to what it does; and everybody blinks
  function face(s, i, o, t) {
    const F = s.form.faces, r = h(i + s.seed, 11), slot = Math.floor(t / 2.6 + r * 7), q = h(slot, i + 21); let m = s.mood && F[s.mood] ? s.mood : "";
    if (m && q > 0.2) return (t * 0.27 + r) % 1 < 0.035 && F.sleepy && (m === "sad" || m === "normal") ? "sleepy" : m;
    if (!m || !q) m = s.act === "play" ? (o.look ? ((o.up || 0) > 0.05 ? "laugh" : "wow") : q < 0.45 ? "happy" : q < 0.6 ? "wink" : "normal") : s.act === "dance" ? (hop > 0.5 ? "laugh" : q < 0.6 ? "happy" : "wink") : s.act === "chase" ? (s.first + i ? "laugh" : "wow") : q < 0.3 ? "happy" : q < 0.42 ? "wink" : q < 0.5 ? "love" : "normal";
    return m === "normal" && (t * 0.27 + r) % 1 < 0.035 ? "sleepy" : m;
  }
  // everything on the scene, once per picture
  function draw(list, t, dt, env) {
    if (env.beat > 0.9 && t - beatAt > 0.22) { beatAt = t; hop = 1; } hop *= Math.exp(-dt * 7);
    const asp = env.asp, shared = {}; for (const s of list) { const g = shared[s.act] = shared[s.act] || { n: 0 }; s.first = g.n; g.n += s.n; }
    const L = [env.sunx * 1.4 - (env.day > 0.3 ? 0.15 : 0.5), 0.55 + env.suny * 1.2, 0.8], warm = env.day < 0.5 ? env.day * 2 : 2 - env.day * 2, d = Math.min(1, env.day * 1.5), mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
    const light = { L, lc: mix(mix([0.95, 0.98, 1.18], [1.35, 1.3, 1.18], d), [1.55, 0.98, 0.62], warm * 0.8), up: mix(env.sky1.map(v => v * 0.7 + 0.2), [0.5, 0.62, 0.85], d * 0.7), down: mix(env.sky2.map(v => v * 0.45 + 0.05), [0.3, 0.3, 0.26], d * 0.5), rim: env.glow1.map(v => v * 1.0 + 0.18), tint: env.sky2, tin: env.fog * 0.3 + env.tint * 0.06, beat: env.beat * env.pulse };
    const land = Math.max(env.sea, env.mountains, env.city, env.forest) / 0.55, sm = Math.min(1, land), hz = 2 * (-0.95 + 0.78 * sm * sm * (3 - 2 * sm)), foot = near => (Math.max(hz, -0.62) + (G2 - Math.max(hz, -0.62)) * near) / near; // the ground goes back to the horizon of the picture
    const todo = [];
    for (const s of list) for (let i = 0; i < s.n; i++) todo.push([s, i, at(s, i, s.n, t, asp, env.beat, { first: s.first, n: shared[s.act].n })]);
    const players = todo.filter(q => q[0].act === "play" && q[0].mesh); let ball = null;
    if (players.length > 1 && env.ball) { const u = t / 1.25, a = players[Math.floor(u) % players.length][2], b = players[Math.floor(u + 1) % players.length][2], f = u % 1; const bz = a.z + (b.z - a.z) * f; ball = { x: a.x + (b.x - a.x) * f, y: foot(Forms.CAM / (Forms.CAM - bz)) + 0.09 + Math.sin(f * Math.PI) * 0.75, z: a.z + (b.z - a.z) * f }; }
    todo.sort((a, b) => a[2].z - b[2].z);
    for (const [s, i, o] of todo) {
      const pop = s.a < 1 ? 1 - Math.pow(1 - s.a, 3) * Math.cos(s.a * 9) : 1, k = Math.max(0.001, s.ps * pop * (1 + env.bass * 0.05 * env.pulse) * o.k), m = s.mesh, near = Forms.CAM / (Forms.CAM - o.z);
      if (!m) { if (i < 1) Forms.halo(o.x * near, (o.ground ? foot(near) + s.ps * 0.8 : o.y) * near, 0.75 * s.ps + 0.2, 0.75 * s.ps + 0.2, env.glow1.map(v => v * 0.8 + 0.2), s.out ? 0 : Math.min(1, (t - s.t0) * 1.2), 2, t); continue; }
      if (s.form && s.form.front && s.act !== "spin" && s.act !== "launch") { if (o.look && ball) o.yaw = Math.atan2(-(ball.z - o.z), ball.x - o.x); o.yaw = Math.cos(o.yaw) * 0.55; o.roll += o.pitch * 0.3; o.pitch = 0; } // flat figures show their face
      const low = (m.low - m.mid[1]) * m.scale * k; let y = o.y + (o.up || 0); if (o.ground) y = foot(near) - low + (o.up || 0); if (o.water !== undefined) y = foot(near) + 0.1 - low * 0.8 + (o.up || 0);
      if (o.look && ball && !(s.form && s.form.front)) { const w = Math.atan2(-(ball.z - o.z), ball.x - o.x); o.yaw += Math.atan2(Math.sin(w - o.yaw), Math.cos(w - o.yaw)) * 0.7; }
      if (s.act === "swim" && env.sea > 0.3 && env.sky1) { const j = t * 0.9 + h(i + s.seed, 13) * TAU, up = Math.sin(j); y = foot(near) + 0.12 + up * 0.3; o.pitch = Math.cos(j) * 0.7; o.water = foot(near) + 0.02; o.dip = up < -0.25; } // over an open sea they jump out of the water
      if (o.water !== undefined && s.act === "sail") o.water = foot(near) + 0.1;
      if (o.dip) continue;
      if (o.ground) Forms.halo(o.x * near, (foot(near) + 0.01) * near, k * 0.95, k * 0.2, [0, 0, 0], 0.75 * Math.max(0.15, 1 - (o.up || 0) * 1.6) * s.a, 0);
      else if (s.n < 4) Forms.halo(o.x * near, y * near, k * 1.35, k * 1.2, env.glow1, 0.16 + env.beat * 0.1, 1);
      Forms.draw(m, { ...light, x: o.x, y, z: o.z, size: k, yaw: o.yaw, pitch: o.pitch, roll: o.roll, t: t + h(i, 9) * 5, water: o.water });
      if (s.form && s.form.faces) { const f = face(s, i, o, t), g = Forms.want(s.what + ":" + f, { parts: s.form.faces[f], moves: {}, frame: s.form.parts }) || Forms.want(s.what + ":normal", { parts: s.form.faces.normal, moves: {}, frame: s.form.parts }); if (g) Forms.draw(g, { ...light, x: o.x, y, z: o.z, size: k, yaw: o.yaw, pitch: o.pitch, roll: o.roll, t, water: o.water }); }
    }
    if (ball) { Forms.halo(ball.x * Forms.CAM / (Forms.CAM - ball.z), (foot(Forms.CAM / (Forms.CAM - ball.z)) + 0.01) * Forms.CAM / (Forms.CAM - ball.z), 0.13, 0.035, [0, 0, 0], 0.6, 0); Forms.draw(env.ball, { ...light, x: ball.x, y: ball.y, z: ball.z, size: 0.085, yaw: t * 3, pitch: t * 4, roll: 0, t }); }
  }
  return { draw };
})();
