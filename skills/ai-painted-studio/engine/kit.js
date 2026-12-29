// Painted World engine, part 5: small painter's habits shared by scenes.
// Adapted from leojhonson/painted-world (MIT License, see THIRD_PARTY_NOTICES.md).
(function (root) {
  const PW = root.PW, { V, G, fbm, clamp, noise } = PW;
  const K = (PW.kit = {});

  K.island = (rx, rz, seed, rough = 0.09, cx = 0, cz = 0) => (x, z) => {
    const a = Math.atan2((z - cz) / rz, (x - cx) / rx);
    return (
      1 +
      rough * (noise(Math.cos(a) * 1.5 + seed, Math.sin(a) * 1.5, seed) + 0.5 * noise(Math.cos(a) * 4.3, Math.sin(a) * 4.3 + seed, 3)) -
      Math.hypot((x - cx) / rx, (z - cz) / rz)
    );
  };

  K.grass = (b, o) => {
    const r = b.rng;
    for (let i = 0; i < o.n; i++) {
      const a = r() * 6.283, d = Math.sqrt(r()) * o.spread;
      const x = o.p[0] + Math.cos(a) * d, z = o.p[2] + Math.sin(a) * d * (o.squash ?? 0.7);
      const y = o.ground ? o.ground(x, z) : o.p[1];
      if (o.keep && !o.keep(x, z)) continue;
      const out = [
        (Math.cos(a) * d) / o.spread * 0.7 + r.gauss() * 0.4 + (o.lean?.[0] ?? 0),
        0,
        Math.sin(a) * 0.4 + r.gauss() * 0.3 + (o.lean?.[1] ?? 0),
      ];
      const h = o.h * r.range(0.45, 1.15) * (1 - (0.35 * d) / o.spread);
      b.stroke({
        p: [x, y - 0.02, z],
        t: V.norm([out[0] * 0.55, 1, out[2] * 0.55]),
        n: V.norm(V.add(out, [0.001, 0, 0])),
        c: b.vary(r.pick(o.col), 0.1, 0.03),
        len: h,
        wid: (o.wid ?? 0.07) * r.range(0.7, 1.3),
        brush: 5,
        face: 2,
        curve: r.range(0.1, 0.5),
        mat: o.mat,
        q: o.q || [h, r(), 0, 0],
        bias: 0.03,
      });
    }
  };

  K.foliage = (b, blobs, o) => {
    const r = b.rng;
    for (const [c, s] of blobs) {
      const rad = Array.isArray(s) ? s : [s, s * 0.8, s], sd = r() * 50;
      const g = G.place(G.ball(9, rad, (d) => 0.8 + 0.3 * fbm(d[0] * 2 + sd, d[1] * 2, d[2] * 2, 2)), c);
      b.under(g, { col: o.deep, mat: o.mat, q: o.q });
      b.cover(g, {
        density: o.density ?? 60,
        len: o.len,
        wid: o.wid,
        brush: o.brush ?? [4, 6, 3],
        mat: o.mat,
        q: o.q,
        jitter: 1.6,
        bias: o.bias ?? 0.08,
        v: 0.09,
        h: 0.03,
        dir: () => [r.gauss(), -0.6 + r.gauss() * 0.5, r.gauss()],
        col: (p, n) => {
          const k = noise(p[0] * 1.3 + 9, p[1] * 1.3, p[2] * 1.3);
          return V.mix(o.col[0], o.col[1], clamp(0.5 + k * 0.9 + n[1] * 0.2));
        },
        face: o.face ?? 0,
      });
    }
  };

  K.curve = (pts) => (u) => {
    const n = pts.length - 1, f = clamp(u, 0, 0.99999) * n, i = Math.floor(f), t = f - i;
    const P = (k) => pts[clamp(k, 0, n)];
    return P(i).map((_, d) => {
      const a = P(i - 1)[d], b = P(i)[d], c = P(i + 1)[d], e = P(i + 2)[d];
      return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t * t * t);
    });
  };

  K.near = (curve, n = 80) => {
    const s = [...Array(n + 1)].map((_, i) => curve(i / n));
    return (x, z) => {
      let m = 1e9, u = 0;
      for (let i = 0; i <= n; i++) {
        const d = Math.hypot(s[i][0] - x, s[i][s[i].length - 1] - z);
        if (d < m) { m = d; u = i / n; }
      }
      return [m, u];
    };
  };
})(typeof window !== 'undefined' ? window : globalThis);
