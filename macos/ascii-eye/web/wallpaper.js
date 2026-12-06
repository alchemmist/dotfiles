const RAMP = " .,:;!/|\\~+-=?*#%@MW&8$";
const W = 0.030;
const KANJI = {
  1: [[.30,.12,.30,.88,W],[.70,.12,.70,.88,W],[.30,.12,.70,.12,W],[.30,.373,.70,.373,W],[.30,.627,.70,.627,W],[.30,.88,.70,.88,W]],
  2: [[.46,.06,.34,.17,W*.9],[.24,.22,.76,.22,W],[.24,.22,.24,.78,W],[.41,.22,.41,.78,W*.85],[.59,.22,.59,.78,W*.85],[.76,.22,.76,.78,W],[.14,.86,.86,.86,W*1.1]],
  3: [[.24,.18,.76,.18,W],[.30,.50,.70,.50,W],[.18,.84,.82,.84,W*1.1],[.50,.18,.50,.84,W]],
  4: [[.30,.24,.70,.24,W],[.30,.72,.70,.72,W],[.30,.24,.30,.72,W],[.70,.24,.70,.72,W],[.50,.08,.50,.92,W]],
  5: [[.22,.18,.78,.18,W],[.22,.82,.78,.82,W],[.22,.18,.22,.82,W],[.78,.18,.78,.82,W],[.50,.18,.50,.82,W],[.22,.50,.78,.50,W]],
  6: [[.34,.12,.66,.12,W],[.34,.88,.66,.88,W],[.34,.12,.34,.88,W],[.66,.12,.66,.88,W],[.34,.50,.66,.50,W]],
  7: [[.14,.50,.86,.50,W],[.50,.10,.50,.90,W]],
  8: [[.28,.14,.24,.86,W*.9],[.50,.20,.50,.78,W*.85],[.74,.12,.74,.88,W]],
  9: [[.52,.12,.22,.88,W],[.50,.34,.80,.88,W]],
  10: [[.16,.32,.84,.32,W],[.50,.10,.24,.90,W],[.52,.40,.80,.90,W]],
};

const cfg = {
  eyeScale: 0.7, eyeOffX: 0, eyeOffY: 0, lidClose: 0, lidBase: 0.72, autoBlink: true,
  spring: 78, damping: 14.5, saccades: 1, pupil: 1, threat: 0,
  bg: [0.012,0.012,0.016], env: [1,0.15,0.18], envMix: 1,
  iris: [1,0.12,0.16], irisDepth: 1, sclera: [1,1,1], veinCol: [1,0.12,0.10], veinAmt: 1,
  patMode: 0, patScale: 1, patRot: 0, patGain: 0.72, patTex: 0.88, patRim: 0.78, patCol: [1,0.95,0.96],
  sealMode: 0, sealKanji: 1, sealText: "\u773C", sealImage: "", sealImgColor: true,
  sealSize: 0.19, sealRot: 0, sealOp: 0.95, sealGlow: 0.55, sealCol: [1,0.93,0.95],
  grain: 1, gamma: 1, vignette: 0.25, invert: false,
  cellW: 8, cellH: 13.333333, fps: 60,
};

function applyTheme(i){
  cfg.envMix = 1; cfg.irisDepth = 1; cfg.veinAmt = 1;
  const T = [
    [[1,.15,.18],[1,.12,.16],[1,.12,.10],[.012,.012,.016],[1,.93,.95],[1,.95,.96]],
    [[.25,1,.45],[.25,1,.45],[.20,.95,.45],[.008,.028,.018],[.85,1,.9],[.80,1,.88]],
    [[.45,.75,1],[.45,.75,1],[.45,.75,1],[.008,.016,.035],[.9,.97,1],[.85,.95,1]],
    [[.85,.85,.88],[.85,.85,.88],[.80,.80,.85],[.02,.02,.022],[1,1,1],[1,1,1]],
    [[.62,.30,1],[.62,.28,1],[.65,.30,1],[.020,.010,.040],[.93,.86,1],[.82,.55,1]],
    [[1,.35,.62],[1,.35,.62],[1,.38,.62],[.040,.010,.028],[1,.90,.95],[1,.60,.80]],
  ][i] || null;
  if(!T) return;
  cfg.env=T[0]; cfg.iris=T[1]; cfg.veinCol=T[2]; cfg.bg=T[3]; cfg.sealCol=T[4]; cfg.patCol=T[5];
}

const cv = document.getElementById('gl');
const gl = cv.getContext('webgl', { antialias: false, alpha: false });
function sh(t, src){ const s = gl.createShader(t); gl.shaderSource(s, src); gl.compileShader(s);
  if(!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s)); return s; }
const prog = gl.createProgram();
gl.attachShader(prog, sh(gl.VERTEX_SHADER, document.getElementById('vs').textContent));
gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, document.getElementById('fs').textContent));
gl.linkProgram(prog);
gl.useProgram(prog);
const vb = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, vb);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
const pl = gl.getAttribLocation(prog, 'pos');
gl.enableVertexAttribArray(pl);
gl.vertexAttribPointer(pl, 2, gl.FLOAT, false, 0, 0);
const U = {};
for (const n of ['uRes','uCell','uGrid','uAspect','uTime','uYaw','uPitch','uPupil','uLid','uThreat','uGlitch',
  'uEyeScale','uEyeOff','uBg','uEnv','uIris','uSclera','uVeinCol','uPatCol','uSealCol','uEnvMix','uIrisDepth',
  'uVeinAmt','uPatMode','uPatScale','uPatRot','uPatGain','uPatTex','uPatRim','uSealSize','uSealRot','uSealOp',
  'uSealGlowAmt','uSealGlowTex','uSealOn','uSealRGB','uGrain','uGamma','uVignette','uInvert','uSealTex','uSealGlow','uAtlas','uAtlasGrid'])
  U[n] = gl.getUniformLocation(prog, n);

function mkTex(){ const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); return t; }
const emptyTex = mkTex();
gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0,0,0,0]));
function texFromCanvas(c, t){ gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c); return t; }

let atlasTex = mkTex();
function buildAtlas(){
  const th = 96, tw = Math.max(10, Math.round(96 * cfg.cellW / cfg.cellH));
  const c = document.createElement('canvas');
  c.width = tw * 8; c.height = th * 3;
  const x = c.getContext('2d');
  x.clearRect(0, 0, c.width, c.height);
  x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle';
  x.font = Math.round(th * 0.9) + 'px "Noto Sans Mono","DejaVu Sans Mono",Consolas,monospace';
  for (let i = 0; i < RAMP.length; i++){
    if (RAMP[i] === ' ') continue;
    x.fillText(RAMP[i], (i % 8 + 0.5) * tw, (Math.floor(i / 8) + 0.55) * th);
  }
  texFromCanvas(c, atlasTex);
}

const SS = 256;
let sealTex = mkTex(), sealGlowTex = mkTex(), sealImg = null, sealOn = 0, sealRGB = 0;
function buildSeal(){
  const c = document.createElement('canvas'); c.width = c.height = SS;
  const x = c.getContext('2d');
  x.clearRect(0, 0, SS, SS);
  let ink = true;
  if (cfg.sealMode === 0){
    const st = KANJI[cfg.sealKanji];
    if (!st) ink = false;
    else {
      x.strokeStyle = '#fff'; x.lineCap = 'round';
      for (const s of st){
        x.lineWidth = s[4] * 2 * SS;
        x.beginPath(); x.moveTo(s[0]*SS, s[1]*SS); x.lineTo(s[2]*SS, s[3]*SS); x.stroke();
      }
    }
  } else if (cfg.sealMode === 1){
    const t = (cfg.sealText || '').trim();
    if (!t) ink = false;
    else {
      x.fillStyle = '#fff'; x.textAlign = 'center'; x.textBaseline = 'middle';
      let px = SS * 0.8;
      const fam = '"Noto Sans CJK JP","Noto Sans JP","Yu Gothic","MS Gothic",sans-serif';
      x.font = px + 'px ' + fam;
      const w = x.measureText(t).width;
      if (w > SS * 0.9){ px = px * SS * 0.9 / w; x.font = px + 'px ' + fam; }
      x.fillText(t, SS/2, SS/2);
    }
  } else {
    if (sealImg){
      const s = Math.min(SS/sealImg.width, SS/sealImg.height) * 0.92;
      const w = sealImg.width*s, h = sealImg.height*s;
      x.drawImage(sealImg, (SS-w)/2, (SS-h)/2, w, h);
    } else ink = false;
  }
  const g = document.createElement('canvas'); g.width = g.height = SS;
  const gx = g.getContext('2d');
  gx.filter = 'blur(' + Math.max(2, Math.round(SS/22)) + 'px)';
  gx.drawImage(c, 0, 0);
  texFromCanvas(c, sealTex);
  texFromCanvas(g, sealGlowTex);
  sealOn = ink ? 1 : 0;
  sealRGB = (cfg.sealMode === 2 && cfg.sealImgColor && sealImg) ? 1 : 0;
}

let cols = 16, rows = 12;
function resize(){
  cv.width = 3024;
  cv.height = 1964;
  gl.viewport(0, 0, cv.width, cv.height);
  cols = Math.max(16, Math.floor(cv.width / cfg.cellW));
  rows = Math.max(12, Math.floor(cv.height / cfg.cellH));
}
window.addEventListener('resize', resize);

let yaw=0, pitch=0, vyaw=0, vpitch=0, pupil=1;
let blinkT=-1, nextBlink=3.2, click=0, glitch=0, paused=false;
let mx=0, my=0, lastDraw=0;
const t0 = performance.now()/1000;
let last = t0;
window.addEventListener('mousemove', e => { mx = e.clientX/innerWidth*2-1; my = e.clientY/innerHeight*2-1; });
window.addEventListener('mousedown', () => { blinkT=0; click=1; glitch=0.85; });
window.addEventListener('keydown', e => { if(e.code==='Space') blinkT=0; if(e.code==='KeyG') glitch=1; });

function setUniforms(t){
  gl.uniform2f(U.uRes, cv.width, cv.height);
  gl.uniform2f(U.uCell, cfg.cellW, cfg.cellH);
  gl.uniform2f(U.uGrid, cols, rows);
  gl.uniform1f(U.uAspect, cols*(cfg.cellW/cfg.cellH)*1.1117/rows);
  gl.uniform1f(U.uTime, t);
  gl.uniform1f(U.uYaw, yaw); gl.uniform1f(U.uPitch, pitch);
  gl.uniform1f(U.uPupil, pupil); gl.uniform1f(U.uLid, lidOpen);
  gl.uniform1f(U.uThreat, threat); gl.uniform1f(U.uGlitch, glitch);
  gl.uniform1f(U.uEyeScale, cfg.eyeScale);
  gl.uniform2f(U.uEyeOff, cfg.eyeOffX, cfg.eyeOffY);
  gl.uniform3fv(U.uBg, cfg.bg); gl.uniform3fv(U.uEnv, cfg.env); gl.uniform3fv(U.uIris, cfg.iris);
  gl.uniform3fv(U.uSclera, cfg.sclera); gl.uniform3fv(U.uVeinCol, cfg.veinCol);
  gl.uniform3fv(U.uPatCol, cfg.patCol); gl.uniform3fv(U.uSealCol, cfg.sealCol);
  gl.uniform1f(U.uEnvMix, cfg.envMix); gl.uniform1f(U.uIrisDepth, cfg.irisDepth); gl.uniform1f(U.uVeinAmt, cfg.veinAmt);
  gl.uniform1i(U.uPatMode, cfg.patMode);
  gl.uniform1f(U.uPatScale, cfg.patScale); gl.uniform1f(U.uPatRot, cfg.patRot);
  gl.uniform1f(U.uPatGain, cfg.patGain); gl.uniform1f(U.uPatTex, cfg.patTex); gl.uniform1f(U.uPatRim, cfg.patRim);
  gl.uniform1f(U.uSealSize, cfg.sealSize); gl.uniform1f(U.uSealRot, cfg.sealRot);
  gl.uniform1f(U.uSealOp, cfg.sealOp); gl.uniform1f(U.uSealGlowAmt, cfg.sealGlow);;
  gl.uniform1i(U.uSealOn, sealOn); gl.uniform1i(U.uSealRGB, sealRGB);
  gl.uniform1f(U.uGrain, cfg.grain); gl.uniform1f(U.uGamma, cfg.gamma); gl.uniform1f(U.uVignette, cfg.vignette);
  gl.uniform1i(U.uInvert, cfg.invert ? 1 : 0);
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, sealTex); gl.uniform1i(U.uSealTex, 0);
  gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, sealGlowTex); gl.uniform1i(U.uSealGlowTex, 1);
  gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, atlasTex); gl.uniform1i(U.uAtlas, 2);
  gl.uniform2f(U.uAtlasGrid, 8, 3);
}

let lidOpen = 0.72, threat = 0;
function physics(dt, t){
  const sx = (0.014*Math.sin(t*7.3)+0.008*Math.cos(t*17.1))*cfg.saccades;
  const sy = (0.010*Math.cos(t*6.1)+0.006*Math.sin(t*14.9))*cfg.saccades;
  const dy = Math.max(-0.62, Math.min(0.62, mx*0.56+sx));
  const dp = Math.max(-0.46, Math.min(0.46, my*0.44+sy));
  vyaw += ((dy-yaw)*cfg.spring - vyaw*cfg.damping)*dt;
  vpitch += ((dp-pitch)*cfg.spring - vpitch*cfg.damping)*dt;
  yaw += vyaw*dt; pitch += vpitch*dt;
  const dist = Math.hypot(mx, my);
  const prox = Math.max(0, Math.min(1, 1-dist/0.85));
  threat = Math.max(0, Math.min(1.6, prox*0.85 + click*0.9 + cfg.threat));
  const target = Math.max(0.35, Math.min(2.2, (1.12-0.46*prox-0.25*click)*cfg.pupil));
  pupil += (target-pupil)*Math.min(1, dt*11);
  const base = cfg.lidBase - 0.14*click - 0.06*prox;
  lidOpen = Math.max(0.02, Math.min(0.95, base*(1-blinkCurve)));
}
let blinkCurve = 0;

function frame(now){
  requestAnimationFrame(frame);
  const t = now/1000;
  const dt = Math.min(0.05, Math.max(1e-4, t-last));
  last = t;
  if (paused) return;
  if (cfg.fps > 0 && (t-lastDraw) < 1.0/cfg.fps) return;
  lastDraw = t;
  const tt = t - t0;
  if (cfg.autoBlink && tt > nextBlink && blinkT < 0){ blinkT = 0; nextBlink = tt + 3.4 + (Math.sin(tt*2.1)+1)*1.3; }
  blinkCurve = cfg.lidClose/100;
  if (blinkT >= 0){
    blinkT += dt;
    if (blinkT < 0.24) blinkCurve = Math.max(blinkCurve, Math.sin(blinkT/0.24*Math.PI));
    else blinkT = -1;
  }
  click = Math.max(0, click - dt*2.2);
  glitch = Math.max(0, glitch - dt*3.5);
  physics(dt, tt);
  setUniforms(tt);
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
}

window.wallpaperPropertyListener = {
  applyUserProperties(p){
    const n = (k, f) => { if (p[k] !== undefined) f(p[k].value); };
    n('eyesize', v => cfg.eyeScale = v);
    n('eyeoffx', v => cfg.eyeOffX = v);
    n('eyeoffy', v => cfg.eyeOffY = v);
    n('eyeclose', v => cfg.lidClose = v);
    n('autoblink', v => cfg.autoBlink = !!v);
    n('spring', v => cfg.spring = v);
    n('damping', v => cfg.damping = v);
    n('saccades', v => cfg.saccades = v);
    n('pupil', v => cfg.pupil = v);
    n('threat', v => cfg.threat = v);
    const col = (k, f) => { if (p[k] !== undefined) f(String(p[k].value).split(' ').map(Number)); };
    col('bgcolor', v => cfg.bg = v);
    col('envcolor', v => cfg.env = v);
    col('iriscolor', v => cfg.iris = v);
    col('veincolor', v => cfg.veinCol = v);
    col('patcolor', v => cfg.patCol = v);
    col('sealcolor', v => cfg.sealCol = v);
    n('envmix', v => cfg.envMix = v);
    n('irisdepth', v => cfg.irisDepth = v);
    n('veinamount', v => cfg.veinAmt = v);
    n('patscale', v => cfg.patScale = v);
    n('patrot', v => cfg.patRot = v);
    n('patgain', v => cfg.patGain = v);
    n('patrim', v => cfg.patRim = v);
    n('sealsize', v => cfg.sealSize = v);
    n('sealrot', v => cfg.sealRot = v);
    n('sealopacity', v => cfg.sealOp = v);
    n('sealglow', v => cfg.sealGlow = v);
    n('grain', v => cfg.grain = v);
    n('vignette', v => cfg.vignette = v);
    n('fps', v => cfg.fps = v);
    if (p.theme !== undefined && p.theme.value > 0) applyTheme(p.theme.value - 1);
    if (p.patmode !== undefined) cfg.patMode = p.patmode.value | 0;
    if (p.sealmode !== undefined){ cfg.sealMode = p.sealmode.value | 0; buildSeal(); }
    if (p.sealkanji !== undefined){ cfg.sealKanji = p.sealkanji.value | 0; buildSeal(); }
    if (p.sealtext !== undefined){ cfg.sealText = String(p.sealtext.value); buildSeal(); }
    if (p.sealimgcolor !== undefined){ cfg.sealImgColor = !!p.sealimgcolor.value; buildSeal(); }
    if (p.sealimage !== undefined && p.sealimage.value){
      const img = new Image();
      img.onload = () => { sealImg = img; buildSeal(); };
      img.src = p.sealimage.value;
    }
    if (p.cellw !== undefined || p.cellh !== undefined){
      n('cellw', v => cfg.cellW = v); n('cellh', v => cfg.cellH = v);
      resize(); buildAtlas();
    }
  },
  setPaused(v){ paused = !!v; }
};

resize();
buildAtlas();
buildSeal();
