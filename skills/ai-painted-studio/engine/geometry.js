// Painted World engine, part 1: numbers, noise and simple 3D forms.
// Adapted from leojhonson/painted-world (MIT License, see THIRD_PARTY_NOTICES.md).
(function (root) {
  const PW = (root.PW = root.PW || {});

  const V = (PW.V = {
    add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
    sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
    mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
    dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
    cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
    len: (a) => Math.hypot(a[0], a[1], a[2]),
    norm: (a) => {
      const l = Math.hypot(a[0], a[1], a[2]) || 1;
      return [a[0] / l, a[1] / l, a[2] / l];
    },
    mix: (a, b, t) => a.map((x, i) => x + (b[i] - x) * t),
  });

  const clamp = (PW.clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x));
  PW.mix = (a, b, t) => a + (b - a) * t;
  PW.smooth = (a, b, x) => {
    const t = clamp((x - a) / (b - a));
    return t * t * (3 - 2 * t);
  };
  PW.hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  PW.rgb = (r, g, b) => [r / 255, g / 255, b / 255];

  PW.rng = function (seed) {
    let s = seed >>> 0;
    const r = () => {
      s = (s + 0x6d2b79f5) | 0;
      let t = Math.imul(s ^ (s >>> 15), 1 | s);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    r.range = (a, b) => a + (b - a) * r();
    r.gauss = () => (r() + r() + r() + r() - 2) * 0.86;
    r.pick = (a) => a[Math.floor(r() * a.length)];
    return r;
  };

  // smooth value noise, about -1..1
  const h3 = (x, y, z) => {
    let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 2147483647 ^ 1274126177);
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  };
  const noise = (PW.noise = (x, y, z = 0) => {
    const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z);
    const f = (t) => t * t * t * (t * (t * 6 - 15) + 10), u = f(x - X), v = f(y - Y), w = f(z - Z);
    const L = (a, b, t) => a + (b - a) * t;
    const p = (k) => L(L(h3(X, Y, k), h3(X + 1, Y, k), u), L(h3(X, Y + 1, k), h3(X + 1, Y + 1, k), u), v);
    return L(p(Z), p(Z + 1), w) * 2 - 1;
  });
  PW.fbm = (x, y, z = 0, o = 4) => {
    let a = 0.5, s = 0;
    for (let i = 0; i < o; i++) {
      s += a * noise(x, y, z);
      x = x * 2.03 + 7.1;
      y = y * 2.03 - 3.7;
      z = z * 2.03 + 1.3;
      a *= 0.5;
    }
    return s;
  };

  // ---- forms ---------------------------------------------------------------
  const G = (PW.G = {});
  G.normals = function (g) {
    const N = (g.N = new Float32Array(g.P.length)), P = g.P, I = g.I;
    for (let i = 0; i < I.length; i += 3) {
      const a = I[i] * 3, b = I[i + 1] * 3, c = I[i + 2] * 3;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2];
      const vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
      const x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
      for (const k of [a, b, c]) { N[k] += x; N[k + 1] += y; N[k + 2] += z; }
    }
    for (let i = 0; i < N.length; i += 3) {
      const l = Math.hypot(N[i], N[i + 1], N[i + 2]) || 1;
      N[i] /= l; N[i + 1] /= l; N[i + 2] /= l;
    }
    return g;
  };
  G.out = function (g, c) {
    let s = 0;
    for (let i = 0; i < g.P.length; i += 3) {
      const p = [g.P[i], g.P[i + 1], g.P[i + 2]], o = typeof c === 'function' ? c(p) : c;
      s += V.dot(V.sub(p, o), [g.N[i], g.N[i + 1], g.N[i + 2]]);
    }
    if (s < 0) {
      for (let i = 0; i < g.N.length; i++) g.N[i] *= -1;
      for (let i = 0; i < g.I.length; i += 3) [g.I[i], g.I[i + 1]] = [g.I[i + 1], g.I[i]];
    }
    return g;
  };
  G.facet = function (g) {
    const P = [], I = [];
    for (let i = 0; i < g.I.length; i++) {
      const k = g.I[i] * 3;
      P.push(g.P[k], g.P[k + 1], g.P[k + 2]);
      I.push(i);
    }
    return G.normals({ P, I });
  };
  G.sheet = function (nu, nv, fn) {
    const P = [], I = [];
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) P.push(...fn(i / nu, j / nv));
    const w = nu + 1;
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) {
      const a = j * w + i;
      I.push(a, a + w, a + 1, a + 1, a + w, a + w + 1);
    }
    return G.normals({ P, I });
  };
  G.ground = (x0, x1, z0, z1, nx, nz, h) =>
    G.sheet(nx, nz, (u, v) => {
      const x = x0 + (x1 - x0) * u, z = z0 + (z1 - z0) * v;
      return [x, h(x, z), z];
    });
  G.ball = (n, r = [1, 1, 1], warp) =>
    G.sheet(n * 2, n, (u, v) => {
      const a = -u * Math.PI * 2, b = v * Math.PI;
      const d = [Math.sin(b) * Math.cos(a), Math.cos(b), Math.sin(b) * Math.sin(a)];
      const k = warp ? warp(d) : 1;
      return [d[0] * r[0] * k, d[1] * r[1] * k, d[2] * r[2] * k];
    });
  G.rock = function (rng, r, cuts = 11, n = 14) {
    const pl = [];
    for (let i = 0; i < cuts; i++) {
      const a = rng() * 6.283, y = rng.range(-0.9, 1);
      const s = Math.sqrt(1 - y * y);
      pl.push([Math.cos(a) * s, y, Math.sin(a) * s, rng.range(0.62, 0.95)]);
    }
    pl.push([rng.range(-0.25, 0.25), 0.96, rng.range(-0.25, 0.25), rng.range(0.55, 0.8)]);
    return G.ball(n, r, (d) => {
      let m = 1.08;
      for (const p of pl) {
        const c = d[0] * p[0] + d[1] * p[1] + d[2] * p[2];
        if (c > 0.05) m = Math.min(m, p[3] / c);
      }
      return m;
    });
  };
  G.tube = function (pts, r, sides = 8) {
    const n = pts.length - 1, rf = typeof r === 'function' ? r : () => r;
    const up = Math.abs(V.norm(V.sub(pts[n], pts[0]))[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0];
    const fr = pts.map((p, i) => {
      const t = V.norm(V.sub(pts[Math.min(n, i + 1)], pts[Math.max(0, i - 1)]));
      const b = V.norm(V.cross(t, up));
      return [b, V.cross(b, t)];
    });
    return G.out(
      G.sheet(sides, n, (u, v) => {
        const i = Math.round(v * n), a = u * 6.28318, R = rf(v), [b, c] = fr[i];
        const x = Math.cos(a) * R, y = Math.sin(a) * R;
        return V.add(pts[i], V.add(V.mul(b, x), V.mul(c, y)));
      }),
      (p) => pts.reduce((m, q) => (V.len(V.sub(q, p)) < V.len(V.sub(m, p)) ? q : m)),
    );
  };
  G.box = function (sx, sy, sz, k = 1) {
    const out = { P: [], I: [] }, h = [sx / 2, sy / 2, sz / 2];
    for (const [a, b, c] of [[0, 1, 2], [1, 2, 0], [2, 0, 1]]) {
      for (const s of [-1, 1]) {
        const o = out.P.length / 3, nn = Math.max(1, k);
        for (let j = 0; j <= nn; j++) for (let i = 0; i <= nn; i++) {
          const p = [0, 0, 0];
          p[c] = s * h[c];
          p[a] = (i / nn * 2 - 1) * h[a];
          p[b] = (j / nn * 2 - 1) * h[b];
          out.P.push(...p);
        }
        for (let j = 0; j < nn; j++) for (let i = 0; i < nn; i++) {
          const q = o + j * (nn + 1) + i, w = nn + 1;
          if (s > 0) out.I.push(q, q + 1, q + w, q + 1, q + w + 1, q + w);
          else out.I.push(q, q + w, q + 1, q + 1, q + w, q + w + 1);
        }
      }
    }
    return G.normals(out);
  };
  G.map = function (g, fn) {
    const P = new Float32Array(g.P.length);
    for (let i = 0; i < P.length; i += 3) {
      const p = fn([g.P[i], g.P[i + 1], g.P[i + 2]]);
      P[i] = p[0]; P[i + 1] = p[1]; P[i + 2] = p[2];
    }
    return G.normals({ P, I: g.I });
  };
  G.place = (g, pos, yaw = 0, s = 1, pitch = 0, roll = 0) => {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cx = Math.cos(pitch), sx = Math.sin(pitch);
    const cz = Math.cos(roll), sz = Math.sin(roll);
    return G.map(g, ([x, y, z]) => {
      x *= s; y *= s; z *= s;
      [x, y] = [x * cz - y * sz, x * sz + y * cz];
      [y, z] = [y * cx - z * sx, y * sx + z * cx];
      [x, z] = [x * cy + z * sy, -x * sy + z * cy];
      return [x + pos[0], y + pos[1], z + pos[2]];
    });
  };
  G.join = function (...gs) {
    const P = [], N = [], I = [];
    for (const g of gs) {
      const o = P.length / 3;
      for (const v of g.P) P.push(v);
      for (const v of g.N) N.push(v);
      for (const v of g.I) I.push(v + o);
    }
    return { P, N, I };
  };
})(typeof window !== 'undefined' ? window : globalThis);
