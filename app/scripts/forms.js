// Real 3D figures out of plain numbers: soft bodies (balls, limbs, tubes, sheets) are melted together, turned into a mesh once, and then lit and moved by the graphics card.
const FormsCode = () => {
  const V = { sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], len: a => Math.hypot(a[0], a[1], a[2]) };
  const rad = Math.PI / 180, clamp = (x, a, b) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
  const rgb = c => [1, 3, 5].map(i => Math.pow(parseInt(c.slice(i, i + 2), 16) / 255, 2.2));
  function turn(rot) { // the inverse rotation, rows
    const [a, b, c] = (rot || [0, 0, 0]).map(x => x * rad), ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cc = Math.cos(c), sc = Math.sin(c);
    const m = [cb * cc, sa * sb * cc - ca * sc, ca * sb * cc + sa * sc, cb * sc, sa * sb * sc + ca * cc, ca * sb * sc - sa * cc, -sb, sa * cb, ca * cb];
    return [m[0], m[3], m[6], m[1], m[4], m[7], m[2], m[5], m[8]];
  }
  // ---- how far a point is from one part
  function pill(ax, ay, az, bx, by, bz, r, r2) {
    const x = bx - ax, y = by - ay, z = bz - az, q = 1 / (x * x + y * y + z * z + 1e-9);
    return (px, py, pz) => { const t = clamp(((px - ax) * x + (py - ay) * y + (pz - az) * z) * q, 0, 1); return Math.hypot(px - ax - x * t, py - ay - y * t, pz - az - z * t) - (r + (r2 - r) * t); };
  }
  function smooth(pts, n) { // a soft line through the points
    const out = []; for (let i = 0; i < pts.length - 1; i++) { const p = [pts[Math.max(0, i - 1)], pts[i], pts[i + 1], pts[Math.min(pts.length - 1, i + 2)]]; for (let k = 0; k < n; k++) { const t = k / n; out.push([0, 1, 2].map(j => 0.5 * (2 * p[1][j] + (p[2][j] - p[0][j]) * t + (2 * p[0][j] - 5 * p[1][j] + 4 * p[2][j] - p[3][j]) * t * t + (3 * p[1][j] - p[0][j] - 3 * p[2][j] + p[3][j]) * t * t * t))); } }
    out.push(pts[pts.length - 1]); return out;
  }
  function part(p) {
    const r = Array.isArray(p.r) ? p.r : [p.r, p.r, p.r], at = p.at || [0, 0, 0], m = turn(p.rot), out = { p };
    const local = f => (x, y, z) => { x -= at[0]; y -= at[1]; z -= at[2]; return f(m[0] * x + m[1] * y + m[2] * z, m[3] * x + m[4] * y + m[5] * z, m[6] * x + m[7] * y + m[8] * z); };
    let R = Math.max(...r), lo, hi;
    if (p.s === "limb") { const b = p.to, r2 = p.r2 ?? r[0]; out.d = pill(...at, ...b, r[0], r2); const w = Math.max(r[0], r2); lo = at.map((v, i) => Math.min(v, b[i]) - w); hi = at.map((v, i) => Math.max(v, b[i]) + w); }
    else if (p.s === "tube") {
      const q = smooth(p.pts, p.pts.length > 6 ? 4 : 6), n = q.length - 1, r2 = p.r2 ?? r[0], mid = p.mid ?? null, rr = t => mid === null ? mix(r[0], r2, t) : t < 0.5 ? mix(r[0], mid, t * 2) : mix(mid, r2, t * 2 - 1);
      const c = q.slice(0, n).map((a, i) => pill(...a, ...q[i + 1], rr(i / n), rr((i + 1) / n))), w = Math.max(r[0], r2, mid || 0);
      out.d = (x, y, z) => { let d = 1e3; for (const f of c) { const e = f(x, y, z); if (e < d) d = e; } return d; };
      lo = [0, 1, 2].map(i => Math.min(...q.map(a => a[i])) - w); hi = [0, 1, 2].map(i => Math.max(...q.map(a => a[i])) + w);
    } else if (p.s === "box") { const o = Math.min(p.round ?? 0.02, ...r); out.d = local((x, y, z) => { const a = Math.abs(x) - r[0] + o, b = Math.abs(y) - r[1] + o, c = Math.abs(z) - r[2] + o; return Math.hypot(Math.max(a, 0), Math.max(b, 0), Math.max(c, 0)) + Math.min(Math.max(a, b, c), 0) - o; }); R = Math.hypot(...r); }
    else if (p.s === "ring") { const r2 = p.r2 ?? r[0] * 0.2; out.d = local((x, y, z) => Math.hypot(Math.hypot(x, z) - r[0], y) - r2); R = r[0] + r2; }
    else if (p.s === "can") { const h = p.h / 2, r2 = p.r2 ?? r[0], o = 0.012; out.d = local((x, y, z) => { const w = mix(r[0], r2, clamp(y / (2 * h) + 0.5, 0, 1)), a = Math.hypot(x, z) - w + o, b = Math.abs(y) - h + o; return Math.min(Math.max(a, b), 0) + Math.hypot(Math.max(a, 0), Math.max(b, 0)) - o; }); R = Math.hypot(Math.max(r[0], r2), h); }
    else if (p.s === "sheet") { // a flat outline with a thickness: wings, fins, ears, leaves, sails
      const q = p.pts, n = q.length, th = r[0], puff = p.puff || 0; R = Math.max(...q.map(a => Math.hypot(a[0], a[1]))) + th + puff;
      out.d = local((x, y, z) => { let d = 1e9, s = 1; for (let i = 0, j = n - 1; i < n; j = i++) { const ex = q[j][0] - q[i][0], ey = q[j][1] - q[i][1], wx = x - q[i][0], wy = y - q[i][1], t = clamp((wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-9), 0, 1), bx = wx - ex * t, by = wy - ey * t; d = Math.min(d, bx * bx + by * by); const a = y >= q[i][1], b = y < q[j][1], c = ex * wy > ey * wx; if ((a && b && c) || (!a && !b && !c)) s = -s; }
        d = s * Math.sqrt(d); const w = Math.abs(z) - (puff ? puff * Math.sqrt(clamp(-d / (puff * 1.6), 0, 1)) : 0); return Math.min(Math.max(d, w), 0) + Math.hypot(Math.max(d, 0), Math.max(w, 0)) - th; });
    } else out.d = local((x, y, z) => { const a = Math.hypot(x / r[0], y / r[1], z / r[2]), b = Math.hypot(x / (r[0] * r[0]), y / (r[1] * r[1]), z / (r[2] * r[2])); return b < 1e-6 ? -Math.min(...r) : a * (a - 1) / b; });
    out.lo = lo || at.map(v => v - R); out.hi = hi || at.map(v => v + R); return out;
  }
  function flip(q) { return { p: q.p, d: (x, y, z) => q.d(x, y, -z), lo: [q.lo[0], q.lo[1], -q.hi[2]], hi: [q.hi[0], q.hi[1], -q.lo[2]], other: true }; }

  // ---- one skin around a group of parts (surface nets)
  function skin(parts, cells, out, moves) {
    const lo = [0, 1, 2].map(i => Math.min(...parts.map(q => q.lo[i])) - 0.03), hi = [0, 1, 2].map(i => Math.max(...parts.map(q => q.hi[i])) + 0.03), h = Math.max(...hi.map((v, i) => v - lo[i])) / cells;
    const n = hi.map((v, i) => Math.ceil((v - lo[i]) / h) + 3), [nx, ny, nz] = n, at = (i, j, k) => i + nx * (j + ny * k), D = new Float32Array(nx * ny * nz).fill(1);
    for (const q of parts) {
      const w = (q.p.blend || 0) + h * 2.5, a = q.lo.map((v, i) => Math.max(0, Math.floor((v - w - lo[i]) / h) + 1)), b = q.hi.map((v, i) => Math.min(n[i] - 1, Math.ceil((v + w - lo[i]) / h) + 1)), s = q.p.blend || 0;
      for (let k = a[2]; k <= b[2]; k++) for (let j = a[1]; j <= b[1]; j++) for (let i = a[0]; i <= b[0]; i++) {
        const e = q.d(lo[0] + (i - 1) * h, lo[1] + (j - 1) * h, lo[2] + (k - 1) * h), u = at(i, j, k), d = D[u];
        if (s && d < 1) { const g = Math.max(s - Math.abs(d - e), 0) / s; D[u] = Math.min(d, e) - g * g * s * 0.25; } else if (e < d) D[u] = e;
      }
    }
    const near = (x, y, z, w) => parts.filter(q => x > q.lo[0] - w && x < q.hi[0] + w && y > q.lo[1] - w && y < q.hi[1] + w && z > q.lo[2] - w && z < q.hi[2] + w);
    const all = (set, x, y, z) => { let d = 1; for (const q of set) { const e = q.d(x, y, z), s = q.p.blend || 0; if (s && d < 1) { const g = Math.max(s - Math.abs(d - e), 0) / s; d = Math.min(d, e) - g * g * s * 0.25; } else if (e < d) d = e; } return d; };
    const id = new Int32Array(nx * ny * nz).fill(-1), base = out.n;
    for (let k = 0; k < nz - 1; k++) for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
      let c = 0, x = 0, y = 0, z = 0; const g = [];
      for (let v = 0; v < 8; v++) g.push(D[at(i + (v & 1), j + (v >> 1 & 1), k + (v >> 2))]);
      const neg = g.filter(v => v < 0).length; if (!neg || neg === 8) continue;
      for (let a = 0; a < 8; a++) for (const b of [1, 2, 4]) if (!(a & b)) { const u = g[a], v = g[a | b]; if (u < 0 !== v < 0) { const t = u / (u - v); x += (a & 1) + (b === 1 ? t : 0); y += (a >> 1 & 1) + (b === 2 ? t : 0); z += (a >> 2) + (b === 4 ? t : 0); c++; } }
      let px = lo[0] + (i - 1 + x / c) * h, py = lo[1] + (j - 1 + y / c) * h, pz = lo[2] + (k - 1 + z / c) * h; const set = near(px, py, pz, 0.16), e = h * 0.35;
      let N; for (let r = 0; r < 2; r++) { const a = all(set, px + e, py - e, pz - e), b = all(set, px - e, py - e, pz + e), f = all(set, px - e, py + e, pz - e), o = all(set, px + e, py + e, pz + e); N = [a - b - f + o, -a - b + f + o, -a + b - f + o]; const l = V.len(N) || 1; N = N.map(v => v / l); if (!r) { const d = clamp(all(set, px, py, pz), -h, h); px -= N[0] * d; py -= N[1] * d; pz -= N[2] * d; } }
      // colour, pattern and movement come from the parts that are near
      let W = 0, Wp = 0; const C = [0, 0, 0], C2 = [0, 0, 0], F = [0, 0]; let pat = 0, best = 0; const mv = {};
      for (const q of set) {
        const d = Math.max(0, q.d(px, py, pz)), w = Math.exp(-d / Math.max(0.006, (q.p.blend || 0) * 0.22)); if (w < 1e-4 && d > 0.02) continue;
        const u = q.pat === 4 ? clamp((N[1] + 0.5) / 0.75, 0, 1) : 1, g = u * u * (3 - 2 * u), has = q.pat && q.pat !== 4; W += w; for (let t = 0; t < 3; t++) { C[t] += (q.pat === 4 ? mix(q.c2[t], q.c[t], g) : q.c[t]) * w; if (has) C2[t] += q.c2[t] * w; } F[0] += q.p.gloss * w; F[1] += q.p.glow * w; if (has) { Wp += w; if (w > best) { best = w; pat = q.pat; } }
        const v = Math.exp(-d / 0.035), key = q.p.move ? q.p.move + (q.other ? "'" : "") : ""; mv[key] = Math.max(mv[key] || 0, v);
      }
      W = W || 1; { const s = clamp((Wp / W - 0.5) / 0.35, 0, 1); for (let t = 0; t < 3; t++) C2[t] = mix(C[t], Wp ? C2[t] / Wp * W : 0, s); if (s === 0) pat = pat === 5 ? 5 : 0; } const two = Object.entries(mv).sort((a, b) => b[1] - a[1]).slice(0, 2), sum = two.reduce((a, b) => a + b[1], 0) || 1, M = two.map(([k_, v]) => [k_ ? moves.indexOf(k_) + 1 : 0, v / sum]); while (M.length < 2) M.push([0, 0]);
      const ao = clamp(0.35 + 0.65 * all(near(px + N[0] * 0.11, py + N[1] * 0.11, pz + N[2] * 0.11, 0.16), px + N[0] * 0.11, py + N[1] * 0.11, pz + N[2] * 0.11) / 0.11, 0.2, 1);
      out.v.push(px, py, pz, ...N, C[0] / W, C[1] / W, C[2] / W, C2[0] / W, C2[1] / W, C2[2] / W, F[0] / W, F[1] / W, pat, ao, M[0][0], M[0][1], M[1][0], M[1][1]); id[at(i, j, k)] = out.n++;
    }
    const quad = (a, b, c, d, f) => { if (a < 0 || b < 0 || c < 0 || d < 0) return; f ? out.i.push(a, b, c, a, c, d) : out.i.push(a, c, b, a, d, c); };
    for (let k = 1; k < nz - 1; k++) for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
      const s = D[at(i, j, k)] < 0;
      if (s !== D[at(i + 1, j, k)] < 0) quad(id[at(i, j - 1, k - 1)], id[at(i, j, k - 1)], id[at(i, j, k)], id[at(i, j - 1, k)], s);
      if (s !== D[at(i, j + 1, k)] < 0) quad(id[at(i - 1, j, k - 1)], id[at(i - 1, j, k)], id[at(i, j, k)], id[at(i, j, k - 1)], s);
      if (s !== D[at(i, j, k + 1)] < 0) quad(id[at(i - 1, j - 1, k)], id[at(i, j - 1, k)], id[at(i, j, k)], id[at(i - 1, j, k)], s);
    }
  }
  const PATS = { stripes: 1, spots: 2, scales: 3, under: 4, fur: 5, bricks: 6 };
  function build(form, detail = 104) {
    const list = [], out = { v: [], i: [], n: 0 }, names = Object.keys(form.moves || {}), moves = [];
    for (const p0 of form.parts) { const p = { gloss: 0.25, glow: 0, blend: 0.04, ...p0 }, q = part(p); q.c = rgb(p.c || "#cccccc"); q.c2 = rgb(p.c2 || p.c || "#cccccc"); q.pat = p.c2 ? PATS[p.pattern] || 4 : 0; if (p.pattern === "fur") q.pat = 5; list.push(q); if (p.mirror) list.push({ ...flip(q), c: q.c, c2: q.c2, pat: q.pat }); }
    // everything becomes two units long, with its middle at zero
    const lo = [0, 1, 2].map(i => Math.min(...list.map(q => q.lo[i]))), hi = [0, 1, 2].map(i => Math.max(...list.map(q => q.hi[i])));
    for (const n of names) { moves.push(n); if (form.parts.some(p => p.move === n && p.mirror)) moves.push(n + "'"); }
    const body = list.filter(q => q.p.blend > 0); if (body.length) skin(body, detail, out, moves);
    if (form.frame) for (const p of form.frame) { const q = part({ blend: 0.04, ...p }), both = p.mirror ? [q, flip(q)] : [q]; for (const b of both) for (let t = 0; t < 3; t++) { lo[t] = Math.min(lo[t], b.lo[t]); hi[t] = Math.max(hi[t], b.hi[t]); } } // a face alone, measured like the whole figure
    for (const q of list) if (!(q.p.blend > 0)) skin([q], q.p.s === "sheet" || q.p.s === "tube" ? 56 : 26, out, moves);
    const size = Math.max(hi[0] - lo[0], hi[1] - lo[1], (hi[2] - lo[2]) * 0.8);
    return { v: new Float32Array(out.v), i: new Uint32Array(out.i), moves: moves.map(n => ({ ...form.moves[n.replace("'", "")], other: n.endsWith("'") })), wave: form.wave || null, mid: [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], low: out.v.reduce((m, v, k) => k % 20 === 1 && v < m ? v : m, 1e9), scale: 2 / size, detail };
  }

  // ---- drawing
  const VS = `#version 300 es
  precision highp float; layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec3 c;layout(location=3)in vec3 c2;layout(location=4)in vec4 f;layout(location=5)in vec4 m;
  uniform mat4 B[17],W;uniform vec4 P;uniform vec4 wave;uniform vec3 mid;uniform float T,sc,mirror;out vec3 N,X,Q,A,A2;out vec4 F;flat out int K;
  void main(){Q=p;mat4 b=B[int(m.x)]*m.y+B[int(m.z)]*m.w;vec3 q=(b*vec4(p,1)).xyz,k=mat3(b)*n;
  if(wave.y!=0.){float t=max(0.,wave.x-q.x);float s=wave.y*pow(t,1.4),a=T*wave.w-t*wave.z;q.z+=s*sin(a);k.x+=k.z*(wave.y*1.4*pow(t+.001,.4)*sin(a)-s*wave.z*cos(a));}
  vec4 w=W*vec4((q-mid)*sc,1);X=w.xyz;N=mat3(W)*k;A=c;A2=c2;F=f;K=int(f.z+.5);if(mirror!=0.)w.y=2.*mirror-w.y;float z=P.z-w.z;gl_Position=vec4(w.x*P.z/P.x,w.y*P.z,(z-P.w)*.2*z-.0*z,z);gl_Position.z=(z*1.02-P.w);}`;
  const FSH = `#version 300 es
  precision highp float;in vec3 N,X,Q,A,A2;in vec4 F;flat in int K;out vec4 o;uniform vec3 L,lc,up,down,rim,tint;uniform float cam,alpha,T,tin,beat;
  float h(vec3 p){p=fract(p*.3183+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
  float vn(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
  void main(){vec3 n=normalize(N),e=normalize(vec3(0,0,cam)-X),a=A;int k=K;float gl=F.x;
  if(k==1){a=mix(A,A2,smoothstep(.15,.35,sin(Q.x*34.+vn(Q*7.)*3.5)*.5+vn(Q*5.)*.35));}
  if(k==2){a=mix(A,A2,smoothstep(.62,.68,vn(Q*9.)));}
  if(k==3){vec2 u=vec2(Q.x*24.,atan(Q.z,Q.y+.001)*7.);u.x+=.5*mod(floor(u.y),2.);vec2 g=fract(u)-.5;float r=length(g);a=mix(A,A2,smoothstep(.2,.55,r));n=normalize(n+vec3(-g.x,-g.y,0)*.35*smoothstep(.55,.2,r));}
  if(k==5){float q=vn(Q*vec3(46.,20.,46.));a*=.82+.36*q;n=normalize(n+.22*vec3(vn(Q*40.)-.5,vn(Q*40.+9.)-.5,vn(Q*40.+19.)-.5));}
  if(k==6){vec2 u=vec2((Q.x+Q.z)*13.,Q.y*20.);u.x+=.5*mod(floor(u.y),2.);vec2 g=abs(fract(u)-.5);a=mix(A,A2,smoothstep(.42,.47,max(g.x*.9,g.y)));}
  float d=dot(n,L),w=smoothstep(-.35,1.,d),s=smoothstep(-.1,.35,d),fr=pow(1.-max(dot(n,e),0.),3.),hem=n.y*.5+.5;
  vec3 am=mix(down,up,hem),c=a*(am*F.w*1.05+lc*w*mix(.55,1.,F.w)*1.35);c+=a*a*lc*vec3(1.,.45,.3)*(smoothstep(-.4,.1,d)-smoothstep(.0,.5,d))*.22;
  vec3 r=reflect(-e,n),H=normalize(L+e);float sp=pow(max(dot(n,H),0.),mix(12.,260.,gl*gl))*mix(.12,2.4,gl)*s;vec3 env=mix(down,up,smoothstep(-.3,.6,r.y))+lc*smoothstep(.75,.98,r.y)*.5;
  c+=lc*sp+env*(gl*gl*.45+fr*mix(.25,.9,gl))*F.w+rim*fr*smoothstep(-.6,.5,-n.x*L.x*2.+n.y*.6)*1.1;c+=a*F.y*(2.2+beat*1.6);c=mix(c,tint*dot(c,vec3(.4,.5,.2))*1.6,tin);
  c*=.92;c=max(mix(vec3(dot(c,vec3(.3,.55,.15))),c,1.28),0.);c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);o=vec4(pow(clamp(c,0.,1.),vec3(1./2.2)),1.)*alpha;}`;
  const HV = `#version 300 es
  uniform vec4 b;uniform float asp;out vec2 u;void main(){u=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.;gl_Position=vec4((b.x+u.x*b.z)/asp,b.y+u.y*b.w,.9999,1);}`;
  const HF = `#version 300 es
  precision highp float;in vec2 u;out vec4 o;uniform vec4 c;uniform float add,T;float h(vec2 p){return fract(sin(dot(p,vec2(12.9,78.2)))*43758.5);}
  void main(){float r=length(u),g=pow(max(0.,1.-r),2.2)*c.a;if(add>1.5){vec3 q=vec3(0);for(int i=0;i<70;i++){float f=float(i),a=f*2.4+T*(1.2+h(vec2(f,1.))*1.6),d=.12+.62*fract(h(vec2(f,2.))-T*.22);vec2 p=vec2(cos(a),sin(a)*.62)*d;q+=c.rgb*.0009/(dot(u-p,u-p)+.0004)*smoothstep(.74,.5,d);}o=(vec4(q*c.a,0.)+vec4(c.rgb*g*.35,0.))*smoothstep(1.,.7,r);}else o=vec4(c.rgb*g,add>.5?0.:g);}`;
  let gl, pr, ha, U, H; const cache = new Map();
  function make(v, f) { const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, v], [gl.FRAGMENT_SHADER, f]]) { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(o)); gl.attachShader(p, o); } gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p)); const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name.replace("[0]", ""); u[n] = gl.getUniformLocation(p, n); } return [p, u]; }
  function start(canvas) { gl = canvas.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true }); cache.clear();[pr, U] = make(VS, FSH);[ha, H] = make(HV, HF); gl.enable(gl.DEPTH_TEST); gl.enable(gl.BLEND); }
  let worker = null; const asked = new Set();
  function want(key, form) { // the mesh, or null while it is being made
    if (cache.has(key)) return cache.get(key); if (asked.has(key)) return null; asked.add(key);
    if (!worker) { worker = new Worker(URL.createObjectURL(new Blob(["const Forms=(" + String(FormsCode) + ")(); onmessage=e=>{const b=Forms.build(e.data.form);postMessage({key:e.data.key,b},[b.v.buffer,b.i.buffer])}"]))); worker.onmessage = e => { asked.delete(e.data.key); mesh(e.data.key, null, e.data.b); }; worker.onerror = e => { window.broken = "worker " + e.message; }; }
    worker.postMessage({ key, form }); return null;
  }
  function mesh(key, form, made) {
    if (cache.has(key)) return cache.get(key); const t = performance.now(), b = made || build(form), vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, b.v, gl.STATIC_DRAW); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, b.i, gl.STATIC_DRAW);
    let o = 0;[3, 3, 3, 3, 4, 4].forEach((n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 80, o); o += n * 4; }); gl.bindVertexArray(null);
    const m = { ...b, vao, count: b.i.length, ms: Math.round(performance.now() - t), points: b.v.length / 20 }; delete m.v; delete m.i; if (cache.size > 90) cache.delete(cache.keys().next().value); cache.set(key, m); return m;
  }
  function bone(m, t) { // rotation around a point, column order
    let a = (m.spin ? t * (m.speed || 1) * 60 : (m.deg || 20) * Math.sin(t * (m.speed || 2) * 2 + (m.phase || 0) * 6.283) + (m.rest || 0)) * rad, x = [...(m.axis || [0, 0, 1])], c0 = [...(m.at || [0, 0, 0])]; if (m.other) { c0[2] *= -1; x = [-x[0], -x[1], x[2]]; if (m.odd) a = -a; }
    const l = V.len(x) || 1, [u, v, w] = x.map(k => k / l), c = Math.cos(a), s = Math.sin(a), d = 1 - c, r = [c + u * u * d, v * u * d + w * s, w * u * d - v * s, u * v * d - w * s, c + v * v * d, w * v * d + u * s, u * w * d + v * s, v * w * d - u * s, c + w * w * d];
    const q = c0.map((k, i) => k - (r[i] * c0[0] + r[3 + i] * c0[1] + r[6 + i] * c0[2])); return [r[0], r[1], r[2], 0, r[3], r[4], r[5], 0, r[6], r[7], r[8], 0, ...q, 1];
  }
  const CAM = 5.2;
  function begin(w, h) { gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); begin.asp = w / h; }
  function halo(x, y, w, h, c, a, add, t = 0) { gl.useProgram(ha); gl.depthMask(false); gl.disable(gl.DEPTH_TEST); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.uniform4f(H.b, x, y, w, h); gl.uniform1f(H.asp, begin.asp); gl.uniform4f(H.c, ...c, a); gl.uniform1f(H.add, add); gl.uniform1f(H.T, t); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); }
  function draw(m, o) { // o: x y z size yaw pitch roll t, light
    const cy = Math.cos(o.yaw), sy = Math.sin(o.yaw), cp = Math.cos(o.pitch || 0), sp = Math.sin(o.pitch || 0), cr = Math.cos(o.roll || 0), sr = Math.sin(o.roll || 0), k = o.size;
    // yaw * pitch(z) * roll(x)
    const r = [cy * cp, sp, -sy * cp, -cy * sp * cr + sy * sr, cp * cr, sy * sp * cr + cy * sr, cy * sp * sr + sy * cr, -cp * sr, -sy * sp * sr + cy * cr], W = [r[0] * k, r[1] * k, r[2] * k, 0, r[3] * k, r[4] * k, r[5] * k, 0, r[6] * k, r[7] * k, r[8] * k, 0, o.x, o.y, o.z || 0, 1];
    gl.useProgram(pr); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); const B = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; for (const b of m.moves.slice(0, 16)) B.push(...bone(b, o.t));
    gl.uniformMatrix4fv(U.B, false, B); gl.uniformMatrix4fv(U.W, false, W); gl.uniform4f(U.P, begin.asp, 1, CAM, 1); const v = m.wave; gl.uniform4f(U.wave, v ? v.from : 0, v ? v.amp : 0, v ? v.waves * 6.283 : 0, v ? v.speed * 2 : 0); gl.uniform3f(U.mid, ...m.mid); gl.uniform1f(U.sc, m.scale); gl.uniform1f(U.T, o.t);
    const n = Math.hypot(...o.L); gl.uniform3f(U.L, ...o.L.map(x => x / n)); gl.uniform3f(U.lc, ...o.lc); gl.uniform3f(U.up, ...o.up); gl.uniform3f(U.down, ...o.down); gl.uniform3f(U.rim, ...o.rim); gl.uniform3f(U.tint, ...o.tint); gl.uniform1f(U.tin, o.tin || 0); gl.uniform1f(U.cam, CAM); gl.uniform1f(U.beat, o.beat || 0);
    gl.bindVertexArray(m.vao); if (o.water !== undefined) { gl.uniform1f(U.mirror, o.water); gl.uniform1f(U.alpha, 0.34); gl.drawElements(gl.TRIANGLES, m.count, gl.UNSIGNED_INT, 0); gl.clear(gl.DEPTH_BUFFER_BIT); }
    gl.uniform1f(U.mirror, 0); gl.uniform1f(U.alpha, o.alpha ?? 1); gl.drawElements(gl.TRIANGLES, m.count, gl.UNSIGNED_INT, 0); gl.bindVertexArray(null);
  }
  return { start, mesh, want, begin, draw, halo, build, CAM };
};
const Forms = { ...FormsCode(), code: FormsCode };
