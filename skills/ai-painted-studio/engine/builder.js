// Painted World engine, part 2: laying strokes on forms.
// Adapted from leojhonson/painted-world (MIT License, see THIRD_PARTY_NOTICES.md).
(function (root) {
  const PW = root.PW, { V, clamp } = PW;
  const STRIDE = 24; // floats per stroke, six vec4
  PW.STRIDE = STRIDE;
  PW.BRUSH = { broad: 0, flat: 1, worn: 2, round: 3, dab: 4, blade: 5, leaf: 6, dry: 7 };

  class Builder {
    constructor(seed) {
      this.rng = PW.rng(seed);
      this.buf = new Float32Array(STRIDE * 65536);
      this.n = 0;
      this.mesh = { d: [], i: [], n: 0 };
      this.cast = [];
    }
    vary(c, v = 0.06, h = 0.03) {
      const r = this.rng, k = 1 + r.gauss() * v, w = r.gauss() * h, g = r.gauss() * h * 0.6;
      return [clamp(c[0] * k + w), clamp(c[1] * k + g), clamp(c[2] * k - w)];
    }
    stroke(o) {
      if ((this.n + 1) * STRIDE > this.buf.length) {
        const b = new Float32Array(this.buf.length * 2);
        b.set(this.buf);
        this.buf = b;
      }
      const k = this.n++ * STRIDE, b = this.buf, { p, n = [0, 1, 0], t = [1, 0, 0], c, q } = o;
      b[k] = p[0]; b[k + 1] = p[1]; b[k + 2] = p[2]; b[k + 3] = o.seed ?? this.rng();
      b[k + 4] = n[0]; b[k + 5] = n[1]; b[k + 6] = n[2]; b[k + 7] = o.len;
      b[k + 8] = t[0]; b[k + 9] = t[1]; b[k + 10] = t[2]; b[k + 11] = o.wid;
      b[k + 12] = c[0]; b[k + 13] = c[1]; b[k + 14] = c[2]; b[k + 15] = o.mat || 0;
      if (q) { b[k + 16] = q[0] || 0; b[k + 17] = q[1] || 0; b[k + 18] = q[2] || 0; b[k + 19] = q[3] || 0; }
      b[k + 20] = o.brush ?? 0; b[k + 21] = o.bias ?? 0.02; b[k + 22] = o.curve ?? 0; b[k + 23] = o.face ?? 0;
    }
    under(g, { col, mat = 0, q, keep } = {}) {
      const m = this.mesh, o = m.n, cf = typeof col === 'function' ? col : () => col;
      for (let i = 0; i < g.P.length; i += 3) {
        const p = [g.P[i], g.P[i + 1], g.P[i + 2]];
        const n = [g.N[i], g.N[i + 1], g.N[i + 2]];
        const c = cf(p, n);
        const Q = q ? (typeof q === 'function' ? q(p, n) : q) : [0, 0, 0, 0];
        m.d.push(p[0], p[1], p[2], 0.5, n[0], n[1], n[2], 0, c[0], c[1], c[2], mat, Q[0], Q[1], Q[2] || 0, Q[3] || 0);
      }
      for (let i = 0; i < g.I.length; i += 3) {
        const a = g.I[i], b = g.I[i + 1], c = g.I[i + 2];
        if (keep) {
          const p = [a, b, c].map((k) => [g.P[k * 3], g.P[k * 3 + 1], g.P[k * 3 + 2]]);
          if (!p.every((x) => keep(x))) continue;
        }
        m.i.push(a + o, b + o, c + o);
      }
      m.n += g.P.length / 3;
    }
    cover(g, o) {
      const r = this.rng, { P, N, I } = g, T = I.length / 3, cum = new Float64Array(T);
      let A = 0;
      const at = (k) => [P[k * 3], P[k * 3 + 1], P[k * 3 + 2]];
      const nt = (k) => [N[k * 3], N[k * 3 + 1], N[k * 3 + 2]];
      for (let i = 0; i < T; i++) {
        const a = at(I[i * 3]);
        A += V.len(V.cross(V.sub(at(I[i * 3 + 1]), a), V.sub(at(I[i * 3 + 2]), a))) / 2;
        cum[i] = A;
      }
      const count = Math.round(o.n ?? A * o.density);
      let ti = 0;
      const val = (f, ...a) => (typeof f === 'function' ? f(...a) : f);
      for (let s = 0; s < count; s++) {
        const u = ((s + r()) / count) * A;
        while (ti < T - 1 && cum[ti] < u) ti++;
        const a = Math.sqrt(r()), b = r();
        const w = [1 - a, a * (1 - b), a * b];
        const id = [I[ti * 3], I[ti * 3 + 1], I[ti * 3 + 2]];
        const p = [0, 0, 0], n = [0, 0, 0];
        for (let k = 0; k < 3; k++) {
          const pp = at(id[k]), nn = nt(id[k]);
          for (let d = 0; d < 3; d++) { p[d] += pp[d] * w[k]; n[d] += nn[d] * w[k]; }
        }
        const nn = V.norm(n);
        if (o.keep && !o.keep(p, nn)) continue;
        let t = o.dir ? o.dir(p, nn) : [1, 0, 0];
        const j = (o.jitter ?? 0.15) * r.gauss();
        t = V.sub(t, V.mul(nn, V.dot(t, nn)));
        if (V.len(t) < 1e-4) t = V.cross(nn, [0.3, 0.2, 0.9]);
        t = V.norm(t);
        t = V.norm(V.add(V.mul(t, Math.cos(j)), V.mul(V.cross(nn, t), Math.sin(j))));
        const c = o.col(p, nn), k = r.range(0.7, 1.3), size = o.size ? o.size(p, nn) : 1;
        this.stroke({
          p,
          n: nn,
          t,
          c: this.vary(c, o.v ?? 0.05, o.h ?? 0.022),
          len: val(o.len, p) * k * size,
          wid: val(o.wid, p) * r.range(0.75, 1.25) * size,
          mat: o.mat,
          q: o.q ? val(o.q, p, nn) : null,
          brush: Array.isArray(o.brush) ? r.pick(o.brush) : o.brush ?? r.pick([0, 1, 2]),
          bias: o.bias,
          curve: (o.curve ?? 0.12) * r.gauss(),
          face: o.face,
        });
      }
    }
    paint(g, o) {
      this.under(g, { col: o.under || ((p, n) => V.mul(o.col(p, n), o.underK ?? 0.86)), mat: o.mat, q: o.q, keep: o.underKeep });
      this.cover(g, o);
    }
    finish() {
      const r = PW.rng(99), b = this.buf, t = new Float32Array(STRIDE);
      for (let i = this.n - 1; i > 0; i--) {
        const j = Math.floor(r() * (i + 1));
        if (i === j) continue;
        const a = i * STRIDE, c = j * STRIDE;
        t.set(b.subarray(a, a + STRIDE));
        b.copyWithin(a, c, c + STRIDE);
        b.set(t, c);
      }
      return { strokes: b.subarray(0, this.n * STRIDE), n: this.n, mesh: new Float32Array(this.mesh.d), idx: new Uint32Array(this.mesh.i) };
    }
  }
  PW.Builder = Builder;

  // eight brush marks, 128 x 256 each: R = how much paint, G = ridge height
  let cachedBrushes = null;
  PW.brushes = function () {
    if (cachedBrushes) return cachedBrushes;
    const W = 128, H = 256, L = 8, d = new Uint8Array(W * H * L * 2), { noise, smooth } = PW;
    for (let l = 0; l < L; l++) for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const u = (x + 0.5) / W * 2 - 1, v = (y + 0.5) / H, a = Math.abs(u), S = l * 31.7;
      let m, h;
      const hair = noise(u * 22 + S, v * 1.6, S) * 0.6 + noise(u * 47 + S, v * 2.6, S + 9) * 0.4;
      const lump = noise(u * 5 + S, v * 3, S + 4);
      if (l < 3 || l === 7) {
        const s = 0.03 + 0.07 * (0.5 + 0.5 * noise(u * 7, S)) + 0.02 * (0.5 + 0.5 * hair) + 0.05 * u * u;
        const e = 0.97 - (l === 7 ? 0.4 : [0.12, 0.07, 0.24][l]) * (0.5 + 0.5 * noise(u * 9, S + 5)) - 0.09 * (0.5 + 0.5 * noise(u * 26, S + 8)) - 0.05 * u * u;
        const wob = 0.93 + 0.06 * noise(v * 4, S + (u > 0 ? 3 : 7));
        m = Math.min((v - s) / 0.05, (e - v) / 0.1, (wob - a) / 0.12);
        m = clamp(m, 0, 1);
        const gap = l === 7 ? 0.75 : [0.34, 0.2, 0.5][l];
        m *= 1 - gap * smooth(0.0, 0.75, hair * 0.75 + (v - 0.45) * 0.9 + lump * 0.25);
        h = 0.5 + 0.38 * hair + 0.2 * smooth(0.62, 0.86, a) - 0.12 * v;
      } else if (l === 3 || l === 4) {
        const R = l === 3 ? 0.86 : 0.8, vv = v * 2 - 1, ang = Math.atan2(vv, u);
        const rr = Math.hypot(u, vv) / (R + 0.12 * noise(Math.cos(ang) * 1.8 + S, Math.sin(ang) * 1.8));
        m = clamp((1 - rr) / 0.2, 0, 1) * (1 - 0.25 * smooth(0.1, 0.8, hair));
        h = 0.5 + 0.3 * hair + 0.2 * smooth(0.5, 0.85, rr);
      } else if (l === 5) {
        const w = 0.82 * Math.pow(1 - v, 0.62) * smooth(-0.05, 0.12, v) + 0.03;
        m = clamp((w - a) / 0.16, 0, 1) * clamp((1 - v) / 0.02, 0, 1) * (1 - 0.15 * smooth(0.2, 0.9, hair));
        h = 0.5 + 0.25 * hair + 0.2 * (1 - a);
      } else {
        const w = 0.9 * Math.pow(Math.sin(Math.PI * Math.pow(clamp(v), 0.8)), 0.85);
        m = clamp((w - a) / 0.16, 0, 1) * (1 - 0.12 * smooth(0.2, 0.9, hair));
        h = 0.55 + 0.2 * hair - 0.25 * Math.exp(-a * a * 160) + 0.12 * a;
      }
      const k = (l * H * W + y * W + x) * 2;
      d[k] = clamp(m) * 255;
      d[k + 1] = clamp(h) * 255;
    }
    cachedBrushes = { W, H, L, d };
    return cachedBrushes;
  };
})(typeof window !== 'undefined' ? window : globalThis);
