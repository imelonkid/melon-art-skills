// Painted World engine, part 4: time, the hand, offline film clock, and container-responsive player with pause/dispose.
// Adapted from leojhonson/painted-world (MIT License, see THIRD_PARTY_NOTICES.md).
(function (root) {
  const PW = root.PW, { clamp, smooth } = PW;

  // smooth path through keys [time, [x,y,z], alpha]; no sudden starts or stops
  PW.path = function (keys) {
    return (t) => {
      const n = keys.length;
      if (t <= keys[0][0]) return { p: keys[0][1], a: keys[0][2] };
      if (t >= keys[n - 1][0]) return { p: keys[n - 1][1], a: keys[n - 1][2] };
      let i = 0;
      while (keys[i + 1][0] < t) i++;
      const A = keys[i], B = keys[i + 1];
      const P = keys[Math.max(0, i - 1)], Q = keys[Math.min(n - 1, i + 2)];
      const h = B[0] - A[0], u = (t - A[0]) / h, u2 = u * u, u3 = u2 * u;
      const p = A[1].map((a, k) => {
        const b = B[1][k];
        const ma = i ? ((b - P[1][k]) / (B[0] - P[0])) * h : 0;
        const mb = i + 2 < n ? ((Q[1][k] - a) / (Q[0] - A[0])) * h : 0;
        return (2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * ma + (-2 * u3 + 3 * u2) * b + (u3 - u2) * mb;
      });
      return { p, a: A[2] + (B[2] - A[2]) * smooth(0, 1, u) };
    };
  };

  // soft follower with weight: critically damped spring
  PW.follow = (s, target, k, dt) => {
    const a = k * k * (target - s.x) - 2 * k * s.v;
    s.v += a * dt;
    s.x += s.v * dt;
    return s.x;
  };

  const STEP = 1 / 60;

  // Film: frame i of a loop. The world is run through one whole loop first, so its state at the seam already matches.
  PW.Film = class {
    constructor(canvas, scene, o) {
      this.sc = scene;
      this.p = new PW.Painter(canvas, scene, o);
      this.n = Math.round(scene.loop * 60);
      this.i = -this.n;
      this.sim = scene.sim();
      this.log = [];
    }
    tick() {
      const t = ((this.i + this.n) % this.n) * STEP, h = this.sc.hand(t);
      this.sim.step(STEP, h, t);
      this.t = t;
      this.h = h;
      this.i++;
    }
    seek(frame) { while (this.i <= frame) this.tick(); }
    draw() { this.p.frame({ t: this.t, sim: this.sim, hand: this.h }); }
    dispose(opts) { this.p.dispose(opts); }
  };

  // the control curves for the sound of one settled loop
  PW.soundTrack = function (scene) {
    const s = scene.sim(), n = Math.round(scene.loop * 60), rows = [];
    for (let i = -n; i < n; i++) {
      const t = ((i + n) % n) * STEP;
      s.step(STEP, scene.hand(t), t);
      if (i >= 0) rows.push(s.sound());
    }
    return rows;
  };

  PW.play = function (canvas, scene, o = {}) {
    const getSidePx = () => {
      const rect = canvas.getBoundingClientRect();
      const side = Math.min(rect.width || root.innerWidth || 720, rect.height || root.innerHeight || 720);
      const dpr = Math.min(root.devicePixelRatio || 1, 2);
      return Math.round(clamp(side * dpr, 360, 1080));
    };

    const levels = [[1, 2], [0.8, 2], [1, 1], [0.7, 1], [0.45, 1]];
    let lv = o.level ?? (typeof matchMedia === 'function' && matchMedia('(pointer:coarse)').matches ? 2 : 1);
    let painter;
    try {
      painter = new PW.Painter(canvas, scene, {
        density: levels[lv][0],
        ss: levels[lv][1],
        shadow: o.shadow ?? 2048,
      });
      const s0 = getSidePx();
      painter.resize(s0, s0);
    } catch (e) {
      if (o.onError) {
        o.onError(e);
        throw e;
      }
      if (typeof document !== 'undefined' && document.body) {
        document.body.dataset.error = 'This page needs a browser with WebGL2.';
      }
      console.error(e);
      return null;
    }

    const sim = scene.sim();
    const startPos = Array.isArray(scene.start) ? scene.start : [0, 0, 0];
    const hand = { p: startPos.slice(), a: 0, down: false };
    const want = { p: startPos.slice(), down: false };
    let touched = false;
    let interactedNotified = false;
    let t = 0, last = 0, acc = 0, began = 0;
    let sound = null;
    let muted = Boolean(o.muted);
    let paused = Boolean(o.paused);
    let disposed = false;
    let rafId = null;
    let slow = 0, warm = 0;

    const ensureSound = () => {
      if (disposed || sound || !PW.Sound || !scene.audio) return;
      try {
        sound = new PW.Sound(scene);
        sound.setMuted(muted);
      } catch {
        sound = null;
      }
    };

    const move = (e) => {
      const r = canvas.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) return;
      want.p = painter.pick((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height, scene.plane);
    };

    const onPointerDown = (e) => {
      if (disposed || paused) return;
      move(e);
      if (hand.a < 0.05) hand.p = want.p.slice();
      want.down = true;
      touched = true;
      if (!interactedNotified) {
        interactedNotified = true;
        if (o.onInteract) o.onInteract();
      }
      try { canvas.setPointerCapture(e.pointerId); } catch { /* ignore */ }
      if (!muted) {
        ensureSound();
        sound?.wake();
      }
      e.preventDefault();
    };

    const onPointerMove = (e) => {
      if (disposed || paused) return;
      if (want.down) move(e);
    };

    const onPointerUp = () => {
      want.down = false;
    };

    canvas.addEventListener('pointerdown', onPointerDown);
    canvas.addEventListener('pointermove', onPointerMove);
    canvas.addEventListener('pointerup', onPointerUp);
    canvas.addEventListener('pointercancel', onPointerUp);

    const handleResize = () => {
      if (disposed) return;
      const s = getSidePx();
      if (canvas.width !== s || canvas.height !== s) {
        painter.resize(s, s);
      }
    };

    let ro = null;
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(handleResize);
      ro.observe(canvas);
    } else if (typeof root.addEventListener === 'function') {
      root.addEventListener('resize', handleResize);
    }

    const loop = (now) => {
      if (disposed || paused) {
        rafId = null;
        return;
      }
      rafId = root.requestAnimationFrame(loop);
      if (!last) {
        last = now;
        if (!began) began = now;
      }
      const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
      last = now;
      acc += dt;
      while (acc >= STEP) {
        acc -= STEP;
        t = (t + STEP) % scene.loop;
        const k = 1 - Math.exp(-STEP * 14);
        hand.p = hand.p.map((x, i) => x + (want.p[i] - x) * k);
        hand.down = want.down;
        hand.a += ((want.down ? 1 : 0) - hand.a) * (1 - Math.exp(-STEP * 9));
        sim.step(STEP, hand, t);
        if (sound && !muted) sound.step(sim.sound(), t);
      }
      const paint = clamp((now - began) / 2200) * 1.05;
      const hint = touched ? 0 : smooth(2.2, 3.2, (now - began) / 1000) * (0.55 + 0.25 * Math.sin(now / 520));
      painter.frame({ t, paint, sim, hand: touched ? hand : { p: startPos, a: hint } });

      // 5-tier adaptive FPS quality downgrade: step quality down on modest machines, never back up
      if (now - began > 4000 && ++warm > 5) {
        slow = slow * 0.95 + (dt > 0.03 ? 0.05 : 0);
        if (slow > 0.55 && lv < levels.length - 1) {
          lv++;
          painter.density = levels[lv][0];
          painter.ss = levels[lv][1];
          const s = getSidePx();
          painter.resize(s, s);
          slow = 0;
          warm = -60;
        }
      }
    };

    const handle = {
      pause() {
        if (disposed || paused) return;
        paused = true;
        want.down = false;
        if (rafId !== null) {
          root.cancelAnimationFrame(rafId);
          rafId = null;
        }
        sound?.suspend();
      },
      resume() {
        if (disposed || !paused) return;
        paused = false;
        last = 0;
        sound?.resume();
        if (rafId === null) {
          rafId = root.requestAnimationFrame(loop);
        }
      },
      setMuted(nextMuted) {
        muted = Boolean(nextMuted);
        if (disposed) return;
        if (!muted && touched) {
          ensureSound();
        }
        sound?.setMuted(muted);
      },
      isMuted() {
        return muted;
      },
      resize: handleResize,
      getPainter: () => painter,
      getSim: () => sim,
      getLevel: () => lv,
      dispose(disposeOpts = {}) {
        if (disposed) return;
        disposed = true;
        if (rafId !== null) {
          root.cancelAnimationFrame(rafId);
          rafId = null;
        }
        canvas.removeEventListener('pointerdown', onPointerDown);
        canvas.removeEventListener('pointermove', onPointerMove);
        canvas.removeEventListener('pointerup', onPointerUp);
        canvas.removeEventListener('pointercancel', onPointerUp);
        if (ro) {
          ro.disconnect();
          ro = null;
        } else if (typeof root.removeEventListener === 'function') {
          root.removeEventListener('resize', handleResize);
        }
        sound?.dispose();
        sound = null;
        painter.dispose({ loseContext: Boolean(disposeOpts.loseContext) });
      },
    };

    PW.live = {
      get painter() { return painter; },
      sim,
      hand,
      get level() { return lv; },
      scene,
      handle,
    };

    if (!paused) {
      rafId = root.requestAnimationFrame(loop);
    }

    return handle;
  };
})(typeof window !== 'undefined' ? window : globalThis);
