// Offline timeline: the shader and spring physics live in wallpaper.js.
applyTheme(4);
cfg.sealOp = cfg.sealGlow = 0;
const fps = 30, seconds = 150, frames = fps * seconds;

async function renderMovie() {
  let parts = [], failure;
  const encoder = new VideoEncoder({
    output(chunk) {
      const bytes = new Uint8Array(chunk.byteLength);
      chunk.copyTo(bytes);
      parts.push(bytes);
    },
    error(error) { failure = error; },
  });
  encoder.configure({codec: 'avc1.640033', width: cv.width, height: cv.height,
    bitrate: 52000000, framerate: fps, avc: {format: 'annexb'}, latencyMode: 'realtime'});
  for (let i = -4 * fps; i < frames; i++) {
    const t = (i + frames) % frames / fps, a = t * 2 * Math.PI / seconds;
    mx = .63*Math.tanh(2*Math.sin(13*a + .8*Math.sin(7*a))) + .12*Math.sin(21*a);
    my = .48*Math.sin(9*a + .9*Math.cos(4*a));
    const b = 25*a + .7*Math.sin(6*a);
    blinkCurve = Math.pow(Math.max(0, Math.cos(b)), 180);
    glitch = .88*Math.pow(Math.max(0, Math.cos(b - .10)), 45);
    physics(1/fps, t);
    if (i < 0) continue; // warm up the springs across the seam
    setUniforms(20 + 15*Math.sin(a));
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    const frame = new VideoFrame(cv, {timestamp: Math.round(i*1e6/fps)});
    encoder.encode(frame, {keyFrame: i % (4*fps) === 0});
    frame.close();
    if (i % fps === fps-1 || i === frames-1) {
      await encoder.flush();
      if (failure) throw failure;
      if (!(await fetch('/chunk', {method:'POST', body:new Blob(parts)})).ok) throw Error('upload');
      parts = [];
    }
  }
  encoder.close();
  await fetch('/done', {method:'POST', body:String(fps)});
}
renderMovie().catch(error => fetch('/error', {method:'POST', body:String(error)}));
