// Painted World engine, part 6: procedural Web Audio with mute/pause/dispose and offline WAV rendering.
// Adapted from leojhonson/painted-world (MIT License, see THIRD_PARTY_NOTICES.md).
(function (root) {
  const PW = root.PW, { clamp } = PW;
  const SR = 48000;

  const noise = (ctx, kind, sec, seed) => {
    const n = Math.max(256, Math.round(sec * ctx.sampleRate));
    const b = ctx.createBuffer(2, n, ctx.sampleRate);
    const F = Math.min(Math.floor(n / 2), Math.round(ctx.sampleRate * 0.25));
    for (let c = 0; c < 2; c++) {
      const r = PW.rng(seed + c * 7);
      const a = new Float32Array(n + F);
      const d = b.getChannelData(c);
      let x = 0, p0 = 0, p1 = 0, p2 = 0;
      for (let i = 0; i < n + F; i++) {
        const w = r() * 2 - 1;
        if (kind === 'brown') {
          x = (x + 0.02 * w) / 1.02;
          a[i] = x * 3.2;
        } else if (kind === 'pink') {
          p0 = 0.99765 * p0 + w * 0.099;
          p1 = 0.963 * p1 + w * 0.2965;
          p2 = 0.57 * p2 + w * 1.0527;
          a[i] = (p0 + p1 + p2 + w * 0.1848) * 0.16;
        } else {
          a[i] = w * 0.5;
        }
      }
      for (let i = 0; i < n; i++) {
        const k = i < F ? i / F : 1;
        d[i] = a[i] * Math.sqrt(k) + (i < F ? a[n + i] * Math.sqrt(1 - k) : 0);
      }
    }
    return b;
  };

  // short voices; every one starts and ends in silence
  const V = {
    tone(S, at, g, pan, notes, type = 'sine', wet = 0.5) {
      const c = S.ctx;
      for (const [dt, f0, f1, len, k] of notes) {
        const o = c.createOscillator(), e = c.createGain(), t = at + dt;
        o.type = type;
        o.frequency.setValueAtTime(f0, t);
        o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + len);
        e.gain.setValueAtTime(0, t);
        e.gain.linearRampToValueAtTime(g * k, t + Math.min(0.02, len * 0.3));
        e.gain.setTargetAtTime(0, t + len * 0.6, len * 0.16);
        o.connect(e);
        S.send(e, pan, wet);
        o.start(t);
        o.stop(t + len * 1.6 + 0.05);
      }
    },
    robin: (S, t, g, p) => V.tone(S, t, g * 0.05, p, [[0, 3100, 3900, 0.09, 0.8], [0.12, 4300, 3300, 0.11, 1], [0.27, 3600, 4700, 0.07, 0.7], [0.37, 4900, 3700, 0.13, 0.9], [0.56, 3000, 3300, 0.16, 0.6]]),
    wren: (S, t, g, p) => V.tone(S, t, g * 0.035, p, [...Array(9)].map((_, i) => [i * 0.068, 4700 + (i % 2) * 500, 4100 + (i % 3) * 300, 0.05, 0.5 + 0.5 * Math.sin(i / 3)])),
    dove: (S, t, g, p) => V.tone(S, t, g * 0.075, p, [[0, 470, 500, 0.24, 0.7], [0.33, 560, 500, 0.5, 1], [0.95, 480, 465, 0.34, 0.7]], 'sine', 0.8),
    cuckoo: (S, t, g, p) => V.tone(S, t, g * 0.06, p, [[0, 700, 690, 0.2, 1], [0.38, 555, 548, 0.3, 0.9]], 'sine', 1),
    gull: (S, t, g, p) => { for (const [f, k] of [[1, 1], [2, 0.35], [3, 0.12]]) V.tone(S, t, g * 0.028 * k, p, [[0, 1050 * f, 1500 * f, 0.16, 0.7], [0.17, 1500 * f, 930 * f, 0.42, 1], [0.72, 1300 * f, 900 * f, 0.3, 0.6], [1.1, 1250 * f, 880 * f, 0.28, 0.45]], 'sine', 1); },
    drip: (S, t, g, p) => V.tone(S, t, g * 0.07, p, [[0, 720, 1500, 0.05, 1], [0.045, 1250, 1900, 0.04, 0.4]], 'sine', 0.8),
    plop: (S, t, g, p) => V.tone(S, t, g * 0.13, p, [[0, 210, 560, 0.09, 1], [0.1, 380, 820, 0.06, 0.45], [0.2, 520, 980, 0.05, 0.2]], 'sine', 0.6),
    bell: (S, t, g, p) => { for (const [f, k, l] of [[620, 1, 0.9], [1490, 0.4, 0.5], [2260, 0.2, 0.3]]) V.tone(S, t, g * 0.022 * k, p, [[0, f, f * 0.998, l, 1], [0.42, f * 1.01, f, l, 0.6]], 'sine', 1); },
    frog: (S, t, g, p) => V.tone(S, t, g * 0.03, p, [...Array(6)].map((_, i) => [i * 0.055, 430, 360, 0.035, 0.6 + 0.4 * (i > 1)]), 'triangle', 0.8),
    latch: (S, t, g, p) => V.tone(S, t, g * 0.09, p, [[0, 1900, 1300, 0.02, 0.5], [0.07, 420, 260, 0.05, 1]], 'triangle', 0.7),
  };

  class Sound {
    constructor(scene, ctx) {
      this.sc = scene;
      this.live = !ctx;
      this.disposed = false;
      this.muted = false;
      const AudioCtx = root.AudioContext || root.webkitAudioContext;
      const c = (this.ctx = ctx || new AudioCtx());
      const A = scene.audio || { layers: [], calls: [] };
      this.out = c.createGain();
      this.out.gain.value = this.live ? 0 : 1;
      const lim = c.createDynamicsCompressor();
      lim.threshold.value = -10;
      lim.ratio.value = 6;
      this.out.connect(lim).connect(c.destination);
      const ir = c.createBuffer(2, Math.round(SR * 1.4), c.sampleRate);
      for (let k = 0; k < 2; k++) {
        const d = ir.getChannelData(k), r = PW.rng(3 + k);
        for (let i = 0; i < d.length; i++) d[i] = (r() * 2 - 1) * Math.exp(-i / (c.sampleRate * 0.32)) * 0.05;
      }
      this.rev = c.createConvolver();
      this.rev.normalize = false;
      this.rev.buffer = ir;
      this.rev.connect(this.out);
      this.layers = (A.layers || []).map((l, i) => {
        const s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain(), p = c.createStereoPanner();
        s.buffer = noise(c, l.noise, Math.max(2, (scene.loop || 12) / 3), 17 + i * 31);
        s.loop = true;
        f.type = l.type;
        f.frequency.value = l.f;
        f.Q.value = l.q ?? 0.6;
        g.gain.value = 0;
        p.pan.value = l.pan || 0;
        s.connect(f).connect(g).connect(p).connect(this.out);
        s.start(0);
        return { l, s, f, g, p };
      });
      this.last = null;
    }
    send(n, pan, wet) {
      if (this.disposed) return;
      const p = this.ctx.createStereoPanner(), w = this.ctx.createGain();
      p.pan.value = pan;
      w.gain.value = wet;
      n.connect(p);
      p.connect(this.out);
      p.connect(w).connect(this.rev);
    }
    wake() {
      if (this.disposed || this.muted) return;
      if (this.ctx.state === 'suspended') {
        this.ctx.resume().catch(() => {});
      }
      this.out.gain.setTargetAtTime(1, this.ctx.currentTime, 0.8);
    }
    setMuted(muted) {
      this.muted = Boolean(muted);
      if (this.disposed) return;
      if (this.muted) {
        this.out.gain.setTargetAtTime(0, this.ctx.currentTime, 0.08);
      } else {
        this.wake();
      }
    }
    suspend() {
      if (this.disposed || !this.live) return;
      if (this.ctx.state === 'running') {
        this.ctx.suspend().catch(() => {});
      }
    }
    resume() {
      if (this.disposed || !this.live || this.muted) return;
      if (this.ctx.state === 'suspended') {
        this.ctx.resume().catch(() => {});
      }
    }
    step(s, t, at = this.ctx.currentTime + 0.02) {
      if (this.disposed) return;
      if ((this.live && (this.k = (this.k || 0) + 1) % 3 === 0) || !this.live) {
        for (const { l, f, g } of this.layers) {
          g.gain.setTargetAtTime(Math.max(0, l.g(s, t)), at, 0.06);
          if (l.fr) f.frequency.setTargetAtTime(Math.max(20, l.fr(s, t)), at, 0.08);
        }
      }
      const calls = this.sc.audio?.calls || [];
      const a = this.last;
      if (a !== null && !this.muted) {
        for (const [q, v, g, p] of calls) {
          if ((a < q && q <= t) || (t < a && (q > a || q <= t))) {
            const k = clamp(g(s));
            if (k > 0.03) {
              if (typeof v === 'function') v(this, at, k, p || 0);
              else if (V[v]) V[v](this, at, k, p || 0);
            }
          }
        }
      }
      this.last = t;
    }
    dispose() {
      if (this.disposed) return;
      this.disposed = true;
      for (const layer of this.layers || []) {
        try { layer.s.stop(); } catch { /* already stopped */ }
        try { layer.s.disconnect(); } catch { /* ignore */ }
        try { layer.f.disconnect(); } catch { /* ignore */ }
        try { layer.g.disconnect(); } catch { /* ignore */ }
        try { layer.p.disconnect(); } catch { /* ignore */ }
      }
      this.layers = [];
      try { this.rev?.disconnect(); } catch { /* ignore */ }
      try { this.out?.disconnect(); } catch { /* ignore */ }
      if (this.live && this.ctx && this.ctx.state !== 'closed') {
        this.ctx.close().catch(() => {});
      }
    }
  }
  PW.Sound = Sound;

  // film sound: two loops rendered, the second kept, so tails run across the seam
  PW.renderSound = async function (scene) {
    const T = scene.loop;
    const rows = PW.soundTrack(scene);
    const OfflineCtx = root.OfflineAudioContext || root.webkitOfflineAudioContext;
    const ctx = new OfflineCtx(2, Math.round(SR * T * 2), SR);
    const S = new Sound(scene, ctx);
    for (let k = 0; k < 2; k++) {
      rows.forEach((s, i) => S.step(s, i / 60, k * T + i / 60));
    }
    const b = await ctx.startRendering();
    const n = Math.round(SR * T);
    const L = b.getChannelData(0).subarray(n);
    const R = b.getChannelData(1).subarray(n);
    let pk = 0;
    for (let i = 0; i < n; i++) pk = Math.max(pk, Math.abs(L[i]), Math.abs(R[i]));
    const g = Math.min(1.6, 0.6 / (pk || 1));
    const v = new DataView(new ArrayBuffer(44 + n * 4));
    const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    w(0, 'RIFF'); v.setUint32(4, 36 + n * 4, true); w(8, 'WAVEfmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
    v.setUint32(24, SR, true); v.setUint32(28, SR * 4, true);
    v.setUint16(32, 4, true); v.setUint16(34, 16, true);
    w(36, 'data'); v.setUint32(40, n * 4, true);
    for (let i = 0; i < n; i++) {
      v.setInt16(44 + i * 4, clamp(L[i] * g, -1, 1) * 32767, true);
      v.setInt16(46 + i * 4, clamp(R[i] * g, -1, 1) * 32767, true);
    }
    return v.buffer;
  };
})(typeof window !== 'undefined' ? window : globalThis);
