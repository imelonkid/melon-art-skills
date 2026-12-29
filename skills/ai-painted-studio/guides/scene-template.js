// THE BURIED FLOOR: a complete, small runnable template scene.
// Copy to <project_dir>/scenes/<name>.js and customize.
// Place: a ruined courtyard at noon. Gesture: brush the sand aside. Reveal: a mosaic fish. Return: the wind carries the sand back.
(function () {
  const { V, G, hex: C, fbm, noise, smooth, clamp, kit } = PW;
  const edge = kit.island(9.6, 7.4, 3.1, 0.09);
  const GW = 64, GH = 48; // outline, and the grid of the sand simulation
  const ground = (x, z) => 0.12 * fbm(x * 0.4, z * 0.4, 2, 3) * smooth(3.6, 5.5, Math.hypot(x, z * 1.3));
  const onFloor = (x, z) => Math.hypot(x / 5.2, z / 3.9) < 1;
  const fish = (x, z) => {
    const b = Math.hypot(x / 2.5, z / 1.05) - 1;
    const t = Math.max(Math.abs(z) - (0.25 + (x - 2.2) * 0.75), Math.abs(x - 3) - 0.85);
    return Math.min(b, t);
  };

  PW.scene = {
    title: 'The Buried Floor',
    alt: 'A painted ruin covered in sand. Brush the sand aside to find a mosaic fish.',
    loop: 16,
    radius: 12, // seconds, and half the size of the shadow area
    cam: { eye: [0, 21, 20], at: [0, 0.2, 0.2], fov: 43 },
    sun: [-0.75, 0.62, 0.2], // direction towards the sun
    light: { sun: [1.08, 1.03, 0.92], shade: [0.6, 0.66, 0.86], add: [0.025, 0.04, 0.09] },
    start: [-3, 0, 0],
    plane: { o: [0, 0, 0], n: [0, 1, 0] }, // where the hint sits, and the surface the hand moves on

    build() {
      const b = new PW.Builder(1), w = new PW.Builder(2), r = b.rng;
      const inside = (p) => edge(p[0], p[2]) > 0;
      const core = (p) => edge(p[0], p[2]) > 0.06;

      // the floor: one stroke per tile, laid in rings
      const g = G.ground(-11, 11, -8.5, 8.5, 130, 100, ground);
      b.under(g, { col: C('#BFAF97'), keep: core });
      const sea = ['#6FA3A8', '#86B4B2', '#5C8F9C'].map(C);
      const scale = ['#C9694C', '#D98B5F', '#B9574A', '#E3B27A'].map(C);
      const cream = ['#EDE0C6', '#E2D2B4'].map(C);
      for (let R = 0.02; R < 1; R += 0.034) {
        const n = Math.round(R * 175);
        for (let i = 0; i < n; i++) {
          const a = ((i + ((R * 97) % 1)) / n) * 6.2832;
          const x = Math.cos(a) * R * 5.2, z = Math.sin(a) * R * 3.9;
          const f = fish(x, z), rim = R > 0.9;
          if (r() < 0.02) continue;
          const c = rim
            ? r.pick(i % 6 < 3 ? sea : cream)
            : f < -0.1
              ? r.pick(scale)
              : f < 0.05
                ? C('#5B4A50')
                : r.pick(noise(x * 1.4, z * 1.4) > 0.1 ? sea : cream);
          b.stroke({
            p: [x, ground(x, z) + 0.03, z],
            n: V.norm([r.gauss() * 0.06, 1, r.gauss() * 0.06]),
            t: V.norm([-Math.sin(a) * 5.2, 0, Math.cos(a) * 3.9]),
            c: b.vary(c, 0.05),
            len: 0.21,
            wid: 0.125,
            brush: 1,
            bias: 0.03,
          });
        }
      }

      // broken columns: form first, strokes on top of it
      for (const [x, z, h, s] of [[-6.6, -2.9, 2.3, 0.62], [-3.4, -4.9, 1.2, 0.6], [6.4, -3.1, 1.7, 0.62], [7.2, 2.1, 0.6, 0.6]]) {
        const y = ground(x, z);
        const col = G.out(
          G.sheet(22, 8, (u, v) => {
            const a = u * 6.2832, q = s * (1 + 0.05 * Math.cos(a * 11));
            return [x + Math.cos(a) * q, y + v * h * (1 + 0.16 * noise(Math.cos(a) * 2 + x, Math.sin(a) * 2)), z + Math.sin(a) * q];
          }),
          [x, y + h / 2, z],
        );
        b.paint(col, {
          col: (p) => V.mix(C('#E6D8BF'), C('#C7B297'), clamp(0.5 + noise(p[0] * 3, p[1] * 2, p[2] * 3))),
          density: 130, len: 0.42, wid: 0.11, dir: () => [0, 1, 0], underK: 0.75,
        });
        b.paint(
          G.out(
            G.sheet(20, 4, (u, v) => {
              const a = u * 6.2832;
              return [x + Math.cos(a) * s * v, y + h * (1 + 0.16 * noise(Math.cos(a) * 2 + x, Math.sin(a) * 2) * v), z + Math.sin(a) * s * v];
            }),
            [x, y, z],
          ),
          { col: () => C('#F0E4CC'), density: 150, len: 0.3, wid: 0.1 },
        );
      }

      for (const [x, z] of [[-7.6, 1.8], [5.9, 4.1], [1.4, -5.6], [-4.9, 4.7]]) {
        kit.grass(b, {
          p: [x, 0, z], n: 110, spread: 0.7, h: 1.05,
          ground: (a, c) => ground(a, c) + 0.3,
          keep: (a, c) => edge(a, c) > 0.02,
          col: ['#A9A867', '#8C9A5C', '#C9BE82'].map(C),
          mat: 6,
        });
      }

      // the sand: a second surface whose height comes from the simulation. q.x carries the ground height.
      const s = G.ground(-11, 11, -8.5, 8.5, 150, 115, () => 0);
      const q = (p) => [ground(p[0], p[2])];
      const gold = (p) => V.mix(C('#E6CB9A'), C('#D9B682'), clamp(0.5 + fbm(p[0] * 0.5, p[2] * 0.8) * 1.6));
      const dir = (p) => [1, 0, 0.4 * noise(p[0] * 0.4, p[2] * 0.4)];
      w.under(s, { col: gold, mat: 2, q, keep: core });
      w.cover(s, { col: gold, mat: 2, q, keep: inside, density: 200, len: 0.5, wid: 0.12, dir });
      w.cover(s, { col: gold, mat: 2, q, keep: (p) => Math.abs(edge(p[0], p[2]) - 0.04) < 0.055, density: 60, len: 1, wid: 0.23, dir });
      return [{ b, castStrokes: false }, { b: w, castMesh: false }];
    },

    // world(): move strokes. finish(): last word on colour. The //#FINISH line between them is required.
    glsl: `
uniform sampler2D uSand;
float sand(vec2 p){return texture(uSand,(p+vec2(11.,8.5))/vec2(22.,17.)).r;}
void world(inout St s){
  if(is(s.mat,2.)){vec2 p=s.p.xz,e=vec2(.2,0.);float h=sand(p)*.4;
    s.p.y=s.q.x+h+.02;s.n=normalize(vec3(sand(p-e)-sand(p+e),1.,sand(p-e.yx)-sand(p+e.yx)));s.t=normalize(s.t-s.n*dot(s.t,s.n));
    s.vis=smoothstep(.05,.2,h+(s.seed-.5)*.06);if(s.under>.5){s.vis=step(.5,s.vis);s.p.y-=.03;}
  }else if(is(s.mat,6.)){s.t=normalize(s.t+vec3(.09*sin(turn(4.)+s.p.x)+.04*sin(turn(9.)+s.q.y*6.),0.,0.));}
}
//#FINISH
void finish(inout St s,float lit,float sky){}`,

    audio: {
      layers: [
        { noise: 'pink', type: 'bandpass', f: 1900, q: 0.6, g: (s) => 0.13 * s.stir },
        { noise: 'brown', type: 'lowpass', f: 340, g: (s, t) => 0.09 * (0.8 + 0.2 * Math.sin((t / 16) * 6.28318 * 3)) + 0.12 * s.back },
      ],
      calls: [[0.8, 'wren', () => 0.6, 0.5], [7.2, 'robin', (s) => s.open, -0.4]],
    },

    hand: PW.path([
      [0, [-4, 0, 1], 0],
      [1.1, [-3.8, 0, 0.9], 0],
      [1.7, [-3.2, 0, 0.5], 1],
      [3, [0, 0, -1.2], 1],
      [4.2, [3, 0, -0.3], 1],
      [5.4, [1.2, 0, 1.4], 1],
      [6.6, [-2, 0, 1.2], 1],
      [8.4, [-2.4, 0, 1.1], 1],
      [9, [-2.4, 0, 1.1], 0],
      [16, [-2.4, 0, 1.1], 0],
    ]),

    // the simulation: a fixed 60 steps a second, no Math.random, at rest again before the loop ends
    sim() {
      const n = GW * GH, H = new Float32Array(n).fill(1), out = new Float32Array(n * 4);
      let rel = 9, last = null, stir = 0, open = 0;
      return {
        step(dt, h) {
          const down = h.down ?? h.a > 0.5;
          const v = last ? Math.hypot(h.p[0] - last[0], h.p[2] - last[2]) / dt : 0;
          last = h.p;
          rel = down ? 0 : rel + dt;
          let sum = 0;
          for (let j = 0; j < GH; j++) {
            for (let i = 0; i < GW; i++) {
              const k = j * GW + i;
              const x = ((i + 0.5) / GW) * 22 - 11;
              const z = ((j + 0.5) / GH) * 17 - 8.5;
              const d = Math.hypot(x - h.p[0], z - h.p[2]);
              if (down) {
                H[k] += (
                  -7 * H[k] * Math.exp(-((d / 1.75) ** 4)) +
                  1.5 * Math.exp(-(((d - 2.2) / 0.45) ** 2)) * (H[k] > 0.5 && H[k] < 1.5 ? 1 : 0) * Math.min(1, v)
                ) * h.a * dt;
              }
              const wind = smooth(0, 1.6, rel * 2.6 - 1.2 - (x + 6) * 0.3);
              H[k] += (1 - H[k]) * wind * 1.5 * dt; // the wind arrives from the left
              out[k * 4] = H[k];
              if (onFloor(x, z)) sum += H[k] < 0.3 ? 1 : 0;
            }
          }
          stir += ((down ? clamp(v * 0.3) : 0) - stir) * 0.1;
          open += (clamp(sum / 330) - open) * 0.06;
        },
        state: () => ({ textures: { uSand: { w: GW, h: GH, data: out } }, uniforms: {} }),
        sound: () => ({ stir, open, back: rel > 0.2 && rel < 5 ? smooth(0.2, 1.4, rel) * smooth(5, 2.5, rel) : 0 }),
      };
    },
  };
})();
