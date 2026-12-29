// Painted World engine, part 3: WebGL2 renderer with explicit resource disposal.
// Adapted from leojhonson/painted-world (MIT License, see THIRD_PARTY_NOTICES.md).
(function (root) {
  const PW = root.PW, { V } = PW;

  // ---- matrices (column major) ---------------------------------------------
  const M = {
    mul(a, b) {
      const o = new Float32Array(16);
      for (let c = 0; c < 4; c++)
        for (let r = 0; r < 4; r++) {
          let s = 0;
          for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
          o[c * 4 + r] = s;
        }
      return o;
    },
    persp(f, as, n, fa) {
      const t = 1 / Math.tan(f / 2), o = new Float32Array(16);
      o[0] = t / as; o[5] = t; o[10] = (fa + n) / (n - fa); o[11] = -1; o[14] = (2 * fa * n) / (n - fa);
      return o;
    },
    ortho(r, n, f) {
      const o = new Float32Array(16);
      o[0] = 1 / r; o[5] = 1 / r; o[10] = -2 / (f - n); o[14] = -(f + n) / (f - n); o[15] = 1;
      return o;
    },
    look(e, c, u) {
      const z = V.norm(V.sub(e, c)), x = V.norm(V.cross(u, z)), y = V.cross(z, x);
      return new Float32Array([
        x[0], y[0], z[0], 0,
        x[1], y[1], z[1], 0,
        x[2], y[2], z[2], 0,
        -V.dot(x, e), -V.dot(y, e), -V.dot(z, e), 1,
      ]);
    },
    inv(m) {
      const a = Array.from(m), n = 4, I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
      const A = (r, c) => a[c * 4 + r];
      const g = [...Array(4)].map((_, r) => [A(r, 0), A(r, 1), A(r, 2), A(r, 3), ...[0, 1, 2, 3].map((c) => I[r * 4 + c])]);
      for (let i = 0; i < n; i++) {
        let p = i;
        for (let r = i; r < n; r++) if (Math.abs(g[r][i]) > Math.abs(g[p][i])) p = r;
        [g[i], g[p]] = [g[p], g[i]];
        const d = g[i][i];
        g[i] = g[i].map((x) => x / d);
        for (let r = 0; r < n; r++) if (r !== i) {
          const k = g[r][i];
          g[r] = g[r].map((x, j) => x - k * g[i][j]);
        }
      }
      const o = new Float32Array(16);
      for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) o[c * 4 + r] = g[r][4 + c];
      return o;
    },
  };
  PW.M = M;

  const COMMON = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DArray;
const float TAU=6.2831853;
uniform float uT, uLoop, uPaint; uniform vec3 uSunDir;
float hash(float n){return fract(sin(n*127.1)*43758.5453);}
float hash2(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.y*17.13);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash2(i),hash2(i+vec2(1,0)),f.x),mix(hash2(i+vec2(0,1)),hash2(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){return vn(p)*.5+vn(p*2.03+7.1)*.27+vn(p*4.1+3.3)*.15;}
float turn(float k){return TAU*k*uT/uLoop;}
vec3 rot(vec3 v,vec3 a,float r){return v*cos(r)+cross(a,v)*sin(r)+a*dot(a,v)*(1.-cos(r));}
struct St{vec3 p;vec3 n;vec3 t;vec3 c;float len;float wid;float vis;float dry;float seed;float mat;vec4 q;float under;float wet;};
bool is(float m,float k){return abs(m-k)<.25;}
`;
  const LIGHT = `
uniform sampler2D uShadow,uSkyMap; uniform mat4 uSunM,uSkyM; uniform vec3 uSun,uShade,uShadeAdd; uniform vec4 uLit; uniform float uSkyR,uSunSoft;
float sunAt(vec3 p,vec3 n,float sd){
  vec4 h=uSunM*vec4(p+n*.05,1.);vec3 s=h.xyz*.5+.5;float a=sd*TAU,l=0.;
  for(int i=0;i<12;i++){float r=sqrt((float(i)+.5)/12.),b=float(i)*2.39996+a;vec2 o=vec2(cos(b),sin(b))*r*uSunSoft;l+=texture(uShadow,s.xy+o).r>s.z-.0016?1.:0.;}
  return l/12.;}
float skyAt(vec3 p,vec3 n,float sd){
  vec4 h=uSkyM*vec4(p+n*.04,1.);vec3 s=h.xyz*.5+.5;float o=0.;
  for(int i=0;i<14;i++){float r=(float(i)+1.)/14.,b=float(i)*2.39996+sd*TAU;vec2 k=vec2(cos(b),sin(b))*r*uSkyR;float d=s.z-texture(uSkyMap,s.xy+k).r;o+=clamp((d-.002)/(r*uSkyR*1.1),0.,1.);}
  return 1.-o/14.;}
vec3 family(vec3 a,float lit,float sky){
  vec3 warm=a*uSun, cool=a*uShade+uShadeAdd*(.35+.65*dot(a,vec3(.33)));
  cool*=mix(vec3(.60,.62,.76),vec3(1),sky); warm*=mix(vec3(.86,.82,.84),vec3(1),sky);
  return mix(cool,warm,lit);}
float litOf(St s){float d=dot(s.n,uSunDir);float f=smoothstep(uLit.x,uLit.y,d);float k=f*sunAt(s.p,s.n,s.seed);return k*(uLit.z+uLit.w*clamp(d,0.,1.));}
`;

  const VS_DECIDE = (sc) => COMMON + `
layout(location=0) in vec4 a0;layout(location=1) in vec4 a1;layout(location=2) in vec4 a2;layout(location=3) in vec4 a3;layout(location=4) in vec4 a4;layout(location=5) in vec4 a5;
out vec4 o0;out vec4 o1;out vec4 o2;out vec4 o3;
` + LIGHT + sc.glsl + `
void main(){
  St s;s.p=a0.xyz;s.seed=a0.w;s.n=a1.xyz;s.len=a1.w;s.t=a2.xyz;s.wid=a2.w;s.c=a3.rgb;s.mat=a3.w;s.q=a4;s.vis=1.;s.dry=0.;s.under=0.;s.wet=0.;
  world(s);
  float lit=0.,sky=1.;
  vec3 lean=s.n;if(a5.w>1.5)s.n=normalize(vec3(0,1,0)+uSunDir*.35);
  if(s.vis>.003){lit=litOf(s);sky=skyAt(s.p,s.n,s.seed);}
#ifdef RELIGHT
  lit=relight(s,lit);
#endif
  s.c=family(s.c,lit,sky);finish(s,lit,sky);if(a5.w>1.5)s.n=lean;
  float o=hash(s.seed*91.7)*.62+.28*(1.-smoothstep(.05,.3,s.wid));float g=smoothstep(o,o+.1,uPaint*1.02);
  s.vis*=g;
  o0=vec4(s.p,clamp(s.vis,0.,1.));o1=vec4(s.n,s.len*mix(.35,1.,g));o2=vec4(s.t,s.wid);o3=vec4(clamp(s.c,0.,1.),s.dry);
}`;

  const VS_STROKE = COMMON + `
layout(location=0) in vec4 a0;layout(location=1) in vec4 a1;layout(location=2) in vec4 a2;layout(location=3) in vec4 a3;layout(location=5) in vec4 a5;layout(location=6) in float aSeed;
uniform mat4 uVP;uniform vec3 uEye;uniform float uSeg;
flat out vec3 vC;flat out vec4 vK;out vec2 vUV;
void main(){
  float vis=a0.w;if(vis<.004){gl_Position=vec4(9,9,9,1);return;}
  float u=float(gl_VertexID>>1)/uSeg,sd=float(gl_VertexID&1)*2.-1.;
  vec3 P=a0.xyz,N=a1.xyz,T=a2.xyz;float len=a1.w,wid=a2.w,cv=a5.z,f=a5.w;
  vec3 E=normalize(uEye-P),B;vec3 q;
  if(f>1.5){
    float b=u*len;vec3 c=T*b*(1.-.35*abs(cv)*u)+N*cv*len*u*u;q=P+c;
    vec3 Tn=normalize(T+N*2.*cv*u);B=normalize(cross(E,Tn));q+=B*sd*wid*.5;
  }else{
    B=normalize(cross(N,T));if(f>.5)B=normalize(cross(E,T));
    float x=u-.5;q=P+T*x*len+B*(cv*len*(.25-x*x*1.)*1.2)+B*sd*wid*.5;
  }
  vec4 h=uVP*vec4(q,1.),h2=uVP*vec4(q+E*(a5.y+aSeed*.035),1.);
  h.z=h2.z/h2.w*h.w;gl_Position=h;vUV=vec2(sd*.5+.5,u);
  vC=a3.rgb;vK=vec4(a5.x,mix(.98,.42,smoothstep(0.,1.,vis))+a3.w*.3,aSeed,f);
}`;

  const FS_STROKE = `#version 300 es
precision highp float;precision highp sampler2DArray;
uniform sampler2DArray uBrush;flat in vec3 vC;flat in vec4 vK;in vec2 vUV;layout(location=0) out vec4 c;layout(location=1) out vec4 h;
void main(){vec2 uv=vUV;if(fract(vK.z*37.)>.5)uv.x=1.-uv.x;vec2 m=texture(uBrush,vec3(uv,vK.x)).rg;if(m.r<vK.y)discard;
 // Ground rooted blades with a shaded base and a translucent sunlit tip.
 vec3 pigment=vK.w>1.5?vC*mix(.48,1.16,smoothstep(.0,.92,uv.y)):vC;
 c=vec4(pigment,1.);h=vec4(clamp(m.g*.62+fract(vK.z*13.)*.38,0.,1.),1.,0.,1.);}`;

  const VS_MESH = (sc) => COMMON + `
layout(location=0) in vec4 a0;layout(location=1) in vec4 a1;layout(location=2) in vec4 a2;layout(location=3) in vec4 a3;
uniform mat4 uVP;out vec3 vC;out float vVis;out vec3 vP;
` + LIGHT + sc.glsl + `
void main(){St s;s.p=a0.xyz;s.seed=.5;s.n=a1.xyz;s.len=0.;s.t=vec3(1,0,0);s.wid=0.;s.c=a2.rgb;s.mat=a2.w;s.q=a3;s.vis=1.;s.dry=0.;s.under=1.;s.wet=0.;
 world(s);float lit=litOf(s),sky=skyAt(s.p,s.n,s.seed);
#ifdef RELIGHT
 lit=relight(s,lit);
#endif
 s.c=family(s.c,lit,sky);finish(s,lit,sky);vC=clamp(s.c,0.,1.);vVis=s.vis;vP=s.p;gl_Position=uVP*vec4(s.p,1.);}`;

  const FS_MESH = COMMON + `
in vec3 vC;in float vVis;in vec3 vP;layout(location=0) out vec4 c;layout(location=1) out vec4 h;
void main(){float g=vn(vP.xz*3.+vP.y*2.);if(vVis<.5||uPaint*1.5-.25<g)discard;c=vec4(vC,1.);h=vec4(.2,1.,0.,1.);}`;

  const VS_DEPTH_MESH = (sc) => COMMON + `
layout(location=0) in vec4 a0;layout(location=1) in vec4 a1;layout(location=2) in vec4 a2;layout(location=3) in vec4 a3;uniform mat4 uVP;out float vVis;
` + sc.glsl.split('//#FINISH')[0] + `
void main(){St s;s.p=a0.xyz;s.seed=.5;s.n=a1.xyz;s.len=0.;s.t=vec3(1,0,0);s.wid=0.;s.c=a2.rgb;s.mat=a2.w;s.q=a3;s.vis=1.;s.dry=0.;s.under=1.;s.wet=0.;world(s);vVis=s.vis;gl_Position=uVP*vec4(s.p,1.);}`;

  const FS_DEPTH = `#version 300 es
precision highp float;in float vVis;void main(){if(vVis<.5)discard;}`;

  const VS_DEPTH_STROKE = (sc) => COMMON + `
layout(location=0) in vec4 a0;layout(location=1) in vec4 a1;layout(location=2) in vec4 a2;layout(location=3) in vec4 a3;layout(location=4) in vec4 a4;layout(location=5) in vec4 a5;uniform mat4 uVP;uniform vec3 uEye;out float vVis;
` + sc.glsl.split('//#FINISH')[0] + `
void main(){St s;s.p=a0.xyz;s.seed=a0.w;s.n=a1.xyz;s.len=a1.w;s.t=a2.xyz;s.wid=a2.w;s.c=a3.rgb;s.mat=a3.w;s.q=a4;s.vis=1.;s.dry=0.;s.under=0.;s.wet=0.;world(s);
 vVis=s.vis;float u=float(gl_VertexID>>1),sd=float(gl_VertexID&1)*2.-1.;vec3 B=a5.w>.5?normalize(cross(uEye,s.t)):normalize(cross(s.n,s.t));
 vec3 q=s.p+s.t*(a5.w>1.5?u:u-.5)*s.len*.85+B*sd*s.wid*.36+(a5.w>1.5?s.n*a5.z*s.len*u*u:vec3(0));gl_Position=uVP*vec4(q,1.);}`;

  const VS_FULL = `#version 300 es
out vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0.,1.);}`;

  const FS_PAPER = `#version 300 es
precision highp float;in vec2 uv;out vec4 o;uniform sampler2D uC,uH;uniform vec2 uRes;uniform float uSS,uRelief,uLift;uniform vec3 uPaper;uniform vec4 uHand;
float h1(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.y*17.13);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
void main(){
  vec2 px=uv*uRes;ivec2 b=ivec2(floor(px)*uSS);int n=int(uSS+.5);vec2 g=px*1080./uRes.y;
  float grain=(vn(g*.55)-.5)*.5+(vn(g*1.4+40.)-.5)*.5+(vn(g*vec2(.09,.5)+9.)-.5)*.35;
  vec3 paper=uPaper*(1.+grain*.022);vec3 s=vec3(0);
  for(int y=0;y<n;y++)for(int x=0;x<n;x++){ivec2 q=b+ivec2(x,y);vec4 c=texelFetch(uC,q,0);vec2 h=texelFetch(uH,q,0).rg;
    float a=texelFetch(uH,q+ivec2(-1,1),0).r,d=texelFetch(uH,q+ivec2(1,-1),0).r;
    float r=clamp((d-a)*-1.,-.6,.6)*uRelief;vec3 k=c.rgb;
    float l=dot(k,vec3(.3,.59,.11)),sat=max(k.r,max(k.g,k.b))-min(k.r,min(k.g,k.b));k=mix(vec3(l),k,1.+uLift*(1.-smoothstep(.1,.45,sat)));
    k*=1.+r+grain*.03;s+=mix(paper,k,c.a);}
  s/=float(n*n);
  float r=length(px-uHand.xy)/(uRes.y/1080.);float disc=smoothstep(uHand.z+1.2,uHand.z-1.2,r),ring=smoothstep(2.4,.6,abs(r-uHand.z));
  s=mix(s,vec3(.975,.955,.93),(disc*.42+ring*.38)*uHand.w);o=vec4(clamp(s,0.,1.),1.);}`;

  class Painter {
    constructor(canvas, scene, opts = {}) {
      this.sc = scene;
      this.cv = canvas;
      this.disposed = false;
      this._programs = [];
      const gl = (this.gl = canvas.getContext('webgl2', {
        antialias: false,
        alpha: false,
        preserveDrawingBuffer: true,
        powerPreference: 'high-performance',
      }));
      if (!gl) throw new Error('WebGL2 is not available');
      gl.getExtension('EXT_color_buffer_float');
      gl.getExtension('OES_texture_float_linear');
      this.density = opts.density ?? 1;
      this.ss = opts.ss ?? 2;
      this.shadowSize = opts.shadow ?? 2048;
      const b = scene.build();
      this.groups = (Array.isArray(b) ? b : [b]).map((g) => this.group(g));
      this.count = this.groups.reduce((a, g) => a + g.n, 0);
      this.pDecide = this.prog(VS_DECIDE(scene), '#version 300 es\nprecision highp float;void main(){}', ['o0', 'o1', 'o2', 'o3']);
      this.pStroke = this.prog(VS_STROKE, FS_STROKE);
      this.pMesh = this.prog(VS_MESH(scene), FS_MESH);
      this.pDM = this.prog(VS_DEPTH_MESH(scene), FS_DEPTH);
      this.pDS = this.prog(VS_DEPTH_STROKE(scene), FS_DEPTH);
      this.pPaper = this.prog(VS_FULL, FS_PAPER);
      this.empty = gl.createVertexArray();
      this.brush = this.brushTex();
      this.data = {};
      this.shadow = this.depthTarget(this.shadowSize);
      this.sky = this.depthTarget(1024);
      this.resize(Math.max(1, canvas.width || 360), Math.max(1, canvas.height || 360));
      const R = scene.radius || 13, c = scene.center || [0, 0, 0], far = R * 6;
      this.sunDir = V.norm(scene.sun);
      const up = [0, 1, 0.001];
      this.sunM = M.mul(M.ortho(R, 1, far), M.look(V.add(c, V.mul(this.sunDir, R * 3)), c, up));
      const sd = V.norm(scene.skyDir || [0, 1, 0]);
      this.skyM = M.mul(M.ortho(R, 1, far), M.look(V.add(c, V.mul(sd, R * 3)), c, [0, 0.01, -1]));
    }
    prog(vs, fs, tf) {
      const gl = this.gl, p = gl.createProgram();
      const shaders = [];
      for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
        const o = gl.createShader(t);
        gl.shaderSource(o, s);
        gl.compileShader(o);
        if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) {
          const L = gl.getShaderInfoLog(o);
          const ln = +(/ERROR: \d+:(\d+)/.exec(L || '') || [])[1];
          gl.deleteShader(o);
          for (const prev of shaders) gl.deleteShader(prev);
          gl.deleteProgram(p);
          throw new Error(L + '\n' + s.split('\n').slice(Math.max(0, ln - 3), ln + 2).join('\n'));
        }
        gl.attachShader(p, o);
        shaders.push(o);
      }
      if (tf) gl.transformFeedbackVaryings(p, tf, gl.INTERLEAVED_ATTRIBS);
      gl.linkProgram(p);
      for (const o of shaders) gl.deleteShader(o);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
        const err = gl.getProgramInfoLog(p);
        gl.deleteProgram(p);
        throw new Error('link: ' + err);
      }
      this._programs.push(p);
      const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
      for (let i = 0; i < n; i++) {
        const a = gl.getActiveUniform(p, i), k = a.name.replace('[0]', '');
        u[k] = { l: gl.getUniformLocation(p, a.name), t: a.type };
      }
      return { p, u };
    }
    set(P, v) {
      const gl = this.gl;
      let unit = P.unit || 0;
      for (const k in v) {
        const u = P.u[k], x = v[k];
        if (!u || x == null) continue;
        switch (u.t) {
          case gl.FLOAT: gl.uniform1f(u.l, x); break;
          case gl.FLOAT_VEC2: gl.uniform2fv(u.l, x); break;
          case gl.FLOAT_VEC3: gl.uniform3fv(u.l, x); break;
          case gl.FLOAT_VEC4: gl.uniform4fv(u.l, x); break;
          case gl.FLOAT_MAT4: gl.uniformMatrix4fv(u.l, false, x); break;
          case gl.SAMPLER_2D:
            gl.activeTexture(gl.TEXTURE0 + unit);
            gl.bindTexture(gl.TEXTURE_2D, x);
            gl.uniform1i(u.l, unit++);
            break;
          case gl.SAMPLER_2D_ARRAY:
            gl.activeTexture(gl.TEXTURE0 + unit);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, x);
            gl.uniform1i(u.l, unit++);
            break;
        }
      }
      P.unit = unit;
    }
    use(P, v) { this.gl.useProgram(P.p); P.unit = 0; this.set(P, v); }
    group(g) {
      const gl = this.gl, f = g.b.finish(), S = PW.STRIDE * 4;
      const buf = (t, d, u = gl.STATIC_DRAW) => {
        const b = gl.createBuffer();
        gl.bindBuffer(t, b);
        gl.bufferData(t, d, u);
        return b;
      };
      const vao = (fn) => {
        const v = gl.createVertexArray();
        gl.bindVertexArray(v);
        fn();
        gl.bindVertexArray(null);
        return v;
      };
      const src = buf(gl.ARRAY_BUFFER, f.strokes);
      const out = buf(gl.ARRAY_BUFFER, Math.max(64, f.n * 64), gl.DYNAMIC_COPY);
      const mb = buf(gl.ARRAY_BUFFER, f.mesh);
      const ib = gl.createBuffer();
      const at = (loc, n, st, off, div) => {
        gl.enableVertexAttribArray(loc);
        gl.vertexAttribPointer(loc, n, gl.FLOAT, false, st, off);
        if (div) gl.vertexAttribDivisor(loc, 1);
      };
      const o = { n: f.n, fullDensity: g.fullDensity, tris: f.idx.length, castM: g.castMesh !== false, castS: !!g.castStrokes, sky: g.sky !== false, out };
      o.vDecide = vao(() => { gl.bindBuffer(gl.ARRAY_BUFFER, src); for (let i = 0; i < 6; i++) at(i, 4, S, i * 16); });
      o.vCast = vao(() => { gl.bindBuffer(gl.ARRAY_BUFFER, src); for (let i = 0; i < 6; i++) at(i, 4, S, i * 16, 1); });
      o.vDraw = vao(() => {
        gl.bindBuffer(gl.ARRAY_BUFFER, out);
        for (let i = 0; i < 4; i++) at(i, 4, 64, i * 16, 1);
        gl.bindBuffer(gl.ARRAY_BUFFER, src);
        at(5, 4, S, 80, 1);
        at(6, 1, S, 12, 1);
      });
      o.vMesh = vao(() => {
        gl.bindBuffer(gl.ARRAY_BUFFER, mb);
        for (let i = 0; i < 4; i++) at(i, 4, 64, i * 16);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, f.idx, gl.STATIC_DRAW);
      });
      o.tf = gl.createTransformFeedback();
      o.bufs = [src, out, mb, ib];
      o.vaos = [o.vDecide, o.vCast, o.vDraw, o.vMesh];
      return o;
    }
    brushTex() {
      const gl = this.gl, b = PW.brushes(), t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D_ARRAY, t);
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
      gl.texImage3D(gl.TEXTURE_2D_ARRAY, 0, gl.RG8, b.W, b.H, b.L, 0, gl.RG, gl.UNSIGNED_BYTE, b.d);
      gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
      const p = (k, v) => gl.texParameteri(gl.TEXTURE_2D_ARRAY, k, v);
      p(gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      p(gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      p(gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      p(gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      const e = gl.getExtension('EXT_texture_filter_anisotropic');
      if (e) p(e.TEXTURE_MAX_ANISOTROPY_EXT, 4);
      return t;
    }
    tex(int, w, h, fmt, type, filt, data = null) {
      const gl = this.gl, t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, int, w, h, 0, fmt, type, data);
      const p = (k, v) => gl.texParameteri(gl.TEXTURE_2D, k, v);
      p(gl.TEXTURE_MIN_FILTER, filt);
      p(gl.TEXTURE_MAG_FILTER, filt);
      p(gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      p(gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      return t;
    }
    depthTarget(s) {
      const gl = this.gl;
      const t = this.tex(gl.DEPTH_COMPONENT32F, s, s, gl.DEPTH_COMPONENT, gl.FLOAT, gl.NEAREST);
      const f = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, f);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, t, 0);
      gl.drawBuffers([gl.NONE]);
      gl.readBuffer(gl.NONE);
      return { t, f, s };
    }
    resize(w, h) {
      if (this.disposed) return;
      const gl = this.gl;
      const cw = Math.max(1, Math.round(w));
      const ch = Math.max(1, Math.round(h));
      this.cv.width = cw;
      this.cv.height = ch;
      const W = cw * this.ss, H = ch * this.ss;
      this.W = W; this.H = H;
      if (this.fb) {
        gl.deleteFramebuffer(this.fb);
        if (this.tC) gl.deleteTexture(this.tC);
        if (this.tH) gl.deleteTexture(this.tH);
        if (this.rb) gl.deleteRenderbuffer(this.rb);
      }
      this.tC = this.tex(gl.RGBA8, W, H, gl.RGBA, gl.UNSIGNED_BYTE, gl.NEAREST);
      this.tH = this.tex(gl.RG8, W, H, gl.RG, gl.UNSIGNED_BYTE, gl.NEAREST);
      this.rb = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, this.rb);
      gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT32F, W, H);
      this.fb = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.tC, 0);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, gl.TEXTURE_2D, this.tH, 0);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, this.rb);
      gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
      const c = this.sc.cam;
      this.vp = M.mul(M.persp((c.fov * Math.PI) / 180, cw / ch, 5, 200), M.look(c.eye, c.at, [0, 1, 0]));
      this.ivp = M.inv(this.vp);
    }
    upload(k, d) {
      const gl = this.gl;
      let t = this.data[k];
      const f = d.nearest ? gl.NEAREST : gl.LINEAR, int = d.nearest ? gl.RGBA32F : gl.RGBA16F;
      if (!t) t = this.data[k] = this.tex(int, d.w, d.h, gl.RGBA, gl.FLOAT, f, d.data);
      else {
        gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, d.w, d.h, gl.RGBA, gl.FLOAT, d.data);
      }
      return t;
    }
    pick(x, y, pl) {
      const f = (z) => {
        const v = [x * 2 - 1, 1 - y * 2, z, 1], m = this.ivp;
        const o = [0, 1, 2, 3].map((r) => m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r] * v[3]);
        return [o[0] / o[3], o[1] / o[3], o[2] / o[3]];
      };
      const a = f(-1), d = V.sub(f(1), a), t = V.dot(V.sub(pl.o, a), pl.n) / V.dot(d, pl.n);
      return V.add(a, V.mul(d, t));
    }
    project(p) {
      const m = this.vp;
      const o = [0, 1, 2, 3].map((r) => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]);
      return [(o[0] / o[3]) * 0.5 + 0.5, (o[1] / o[3]) * 0.5 + 0.5];
    }
    frame({ t, paint = 1, sim, hand }) {
      if (this.disposed) return;
      const gl = this.gl, sc = this.sc;
      const st = sim && sim.state ? sim.state() : {};
      const un = { ...(st.uniforms || {}) };
      for (const k in st.textures || {}) un[k] = this.upload(k, st.textures[k]);
      const base = { uT: t, uLoop: sc.loop, uPaint: paint, uSunDir: this.sunDir, ...un };
      const N = (g) => g.fullDensity ? g.n : Math.floor(g.n * this.density);
      gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.depthFunc(gl.LEQUAL);
      const depth = (T, m, eye, filter) => {
        gl.bindFramebuffer(gl.FRAMEBUFFER, T.f);
        gl.viewport(0, 0, T.s, T.s);
        gl.clear(gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.POLYGON_OFFSET_FILL);
        gl.polygonOffset(1.5, 3);
        this.use(this.pDM, { ...base, uVP: m });
        for (const g of this.groups) if (g.castM && g.tris && filter(g)) {
          gl.bindVertexArray(g.vMesh);
          gl.drawElements(gl.TRIANGLES, g.tris, gl.UNSIGNED_INT, 0);
        }
        this.use(this.pDS, { ...base, uVP: m, uEye: eye });
        for (const g of this.groups) if (g.castS && filter(g)) {
          gl.bindVertexArray(g.vCast);
          gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, N(g));
        }
        gl.disable(gl.POLYGON_OFFSET_FILL);
      };
      depth(this.shadow, this.sunM, this.sunDir, () => true);
      depth(this.sky, this.skyM, V.norm(sc.skyDir || [0, 1, 0]), (g) => g.sky);
      const L = {
        uShadow: this.shadow.t, uSkyMap: this.sky.t, uSunM: this.sunM, uSkyM: this.skyM,
        uSun: sc.light.sun, uShade: sc.light.shade, uShadeAdd: sc.light.add,
        uLit: sc.light.lit || [-0.05, 0.3, 0.82, 0.24],
        uSkyR: sc.light.skyR || 0.05, uSunSoft: sc.light.soft || 0.0022,
      };
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
      this.use(this.pDecide, { ...base, ...L });
      gl.enable(gl.RASTERIZER_DISCARD);
      for (const g of this.groups) {
        if (!g.n) continue;
        gl.bindVertexArray(g.vDecide);
        gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK, g.tf);
        gl.bindBuffer(gl.ARRAY_BUFFER, null);
        gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, g.out);
        gl.beginTransformFeedback(gl.POINTS);
        gl.drawArrays(gl.POINTS, 0, N(g));
        gl.endTransformFeedback();
        gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, null);
        gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK, null);
      }
      gl.disable(gl.RASTERIZER_DISCARD);
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
      gl.viewport(0, 0, this.W, this.H);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      this.use(this.pMesh, { ...base, ...L, uVP: this.vp });
      for (const g of this.groups) if (g.tris) {
        gl.bindVertexArray(g.vMesh);
        gl.drawElements(gl.TRIANGLES, g.tris, gl.UNSIGNED_INT, 0);
      }
      const seg = 4;
      this.use(this.pStroke, { ...base, uVP: this.vp, uEye: sc.cam.eye, uSeg: seg, uBrush: this.brush });
      for (const g of this.groups) if (g.n) {
        gl.bindVertexArray(g.vDraw);
        gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, seg * 2 + 2, N(g));
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, this.cv.width, this.cv.height);
      gl.disable(gl.DEPTH_TEST);
      const H = hand && hand.a > 0.001 ? this.project(hand.p) : [0, 0];
      this.use(this.pPaper, {
        uC: this.tC, uH: this.tH, uRes: [this.cv.width, this.cv.height], uSS: this.ss,
        uRelief: sc.relief ?? 0.2, uLift: sc.lift ?? 0.12, uPaper: PW.hex('#F1EADB'),
        uHand: [H[0] * this.cv.width, H[1] * this.cv.height, 27, hand ? hand.a : 0],
      });
      gl.bindVertexArray(this.empty);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    dispose({ loseContext = false } = {}) {
      if (this.disposed) return;
      this.disposed = true;
      const gl = this.gl;
      if (!gl) return;
      gl.bindVertexArray(null);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK, null);
      for (const g of this.groups || []) {
        for (const b of g.bufs || []) gl.deleteBuffer(b);
        for (const v of g.vaos || []) gl.deleteVertexArray(v);
        if (g.tf) gl.deleteTransformFeedback(g.tf);
      }
      this.groups = [];
      if (this.empty) gl.deleteVertexArray(this.empty);
      if (this.brush) gl.deleteTexture(this.brush);
      if (this.shadow) { gl.deleteTexture(this.shadow.t); gl.deleteFramebuffer(this.shadow.f); }
      if (this.sky) { gl.deleteTexture(this.sky.t); gl.deleteFramebuffer(this.sky.f); }
      if (this.fb) gl.deleteFramebuffer(this.fb);
      if (this.tC) gl.deleteTexture(this.tC);
      if (this.tH) gl.deleteTexture(this.tH);
      if (this.rb) gl.deleteRenderbuffer(this.rb);
      for (const k in this.data) {
        if (this.data[k]) gl.deleteTexture(this.data[k]);
      }
      this.data = {};
      for (const p of this._programs || []) gl.deleteProgram(p);
      this._programs = [];
      if (loseContext) {
        gl.getExtension('WEBGL_lose_context')?.loseContext();
      }
    }
  }
  PW.Painter = Painter;
})(typeof window !== 'undefined' ? window : globalThis);
