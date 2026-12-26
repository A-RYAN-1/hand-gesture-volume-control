const G = Gestures;
const $ = (id) => document.getElementById(id);
const canvas = $("stage"), ctx = canvas.getContext("2d");
const still = matchMedia("(prefers-reduced-motion: reduce)");
const css = getComputedStyle(document.documentElement);
const STAGE = css.getPropertyValue("--stage").trim(), INK = css.getPropertyValue("--ink").trim(), HAND = css.getPropertyValue("--hand").trim();

const state = { mode: "intro", ratio: 0.72, percent: 67, muted: false, paused: false, seen: false, points: null, curl: 0, beat: 0, turn: 0 };

/* The drawn hand. Unit: hand size (wrist to middle knuckle); origin: the middle of the pinch. */
const bend = (a, b, one, two, side) => { // the joint between a and b for two bones of these lengths
  const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.min(Math.hypot(dx, dy), one + two - 1e-3);
  const along = (one * one - two * two + d * d) / (2 * d), off = Math.sqrt(Math.max(0, one * one - along * along)) * side;
  return [a[0] + (dx * along - dy * off) / d, a[1] + (dy * along + dx * off) / d];
};
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const THICK = 0.25; // of a finger
const discRadius = (gap) => Math.max(0.03, gap / 2 - THICK * 0.42);
const drawnHand = (ratio, curl) => {
  const p = [];
  const finger = (at, base, joint, tip, fold) => {
    p[at] = base; p[at + 1] = mix(joint, fold[0], curl); p[at + 3] = mix(tip, fold[1], curl); p[at + 2] = mix(p[at + 1], p[at + 3], 0.4);
  };
  const reach = discRadius(ratio) + THICK / 2, up = [0, -reach], down = [0, reach]; // the skin touches the disc
  p[0] = [1.35, 0.35];
  p[1] = [1.08, 0.5]; p[2] = [0.74, 0.52];
  const thumb = mix(down, [0.42, 0.06], curl);
  p[3] = bend(p[2], thumb, 0.44, 0.44, -1); p[4] = thumb;
  const index = mix(up, [0.62, 0.02], curl);
  finger(5, [0.48, -0.16], bend([0.48, -0.16], up, 0.5, 0.52, 1), index, [[0.2, -0.2], index]);
  finger(9, [0.55, -0.25], [0.3, -0.78], [0.12, -1.18], [[0.27, -0.36], [0.7, -0.08]]);
  finger(13, [0.7, -0.36], [0.62, -0.92], [0.52, -1.36], [[0.42, -0.52], [0.82, -0.16]]);
  finger(17, [0.88, -0.4], [0.92, -0.82], [0.92, -1.14], [[0.62, -0.62], [0.95, -0.22]]);
  return p;
};
let W, H, S, CX, CY, feedArea;
const layout = () => {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  W = innerWidth; H = innerHeight;
  canvas.width = W * dpr; canvas.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const phone = W <= 720;
  // On a phone the hand gets the room above the text.
  const room = phone && (document.body.classList.contains("playing") ? $("level") : document.querySelector(".intro")).getBoundingClientRect().top;
  S = phone ? Math.min(room * 0.64, W * 0.8) : Math.min(H * 0.66, W * 0.42);
  CX = W * (phone ? 0.42 : H < 480 ? 0.74 : 0.6); CY = phone ? room / 2 : H * 0.55;
  // The camera picture takes everything beside the text (above it on a phone), so nothing covers it.
  const column = Math.min(420, Math.max(250, W * 0.26));
  document.documentElement.style.setProperty("--column", `${column}px`);
  feedArea = phone ? { x: 12, y: 12, w: W - 24, h: Math.max(120, room - 24) } : { x: column, y: 20, w: W - column - 20, h: H - 40 };
};

const limb = (points, ids, width, colour, edge) => {
  ctx.lineCap = ctx.lineJoin = "round";
  for (const [w, c] of [[width + 0.05, edge], [width, colour]]) {
    const at = ids.map((i) => points[i]);
    ctx.beginPath(); ctx.moveTo(...at[0]); // round through the joints: a finger is not two sticks
    for (let i = 1; i < at.length - 1; i += 1) ctx.quadraticCurveTo(...at[i], ...(i === at.length - 2 ? at[i + 1] : mix(at[i], at[i + 1], 0.5)));
    ctx.lineWidth = w; ctx.strokeStyle = c; ctx.stroke();
  }
};
const disc = (gap, fore, back) => {
  const r = discRadius(gap) * (1 + state.beat * 0.05);
  if (r < 0.05) return; // the fingers are closed on it
  const circle = (radius, colour) => { ctx.beginPath(); ctx.arc(0, 0, radius, 0, 7); ctx.fillStyle = colour; ctx.fill(); };
  circle(r, fore);
  if (r < 0.1) return;
  ctx.strokeStyle = back; ctx.lineWidth = r * 0.022;
  for (const k of [0.9, 0.8, 0.7]) { ctx.beginPath(); ctx.arc(0, 0, r * k, state.turn, state.turn + 5.6); ctx.stroke(); }
  circle(r * (0.4 + state.beat * 0.07), back);
  if (state.paused) { ctx.fillStyle = fore; for (const x of [-0.17, 0.06]) ctx.fillRect(r * x, -r * 0.17, r * 0.11, r * 0.34); }
  else circle(r * 0.1, fore);
};
const draw = () => {
  const back = state.muted ? INK : STAGE, fore = state.muted ? STAGE : INK;
  ctx.clearRect(0, 0, W, H);
  ctx.save(); ctx.translate(CX, CY); ctx.scale(S, S);
  const p = drawnHand(state.ratio, state.curl);
    limb(p, [17, 18, 19, 20], THICK * 0.88, HAND, back); limb(p, [13, 14, 15, 16], THICK, HAND, back); limb(p, [9, 10, 11, 12], THICK, HAND, back);
    ctx.beginPath(); [0, 1, 2, 5, 9, 13, 17].forEach((i, n) => ctx[n ? "lineTo" : "moveTo"](p[i][0], p[i][1])); ctx.closePath();
    ctx.fillStyle = ctx.strokeStyle = HAND; ctx.lineWidth = THICK; ctx.stroke(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(p[0][0], p[0][1]); ctx.lineTo(4, 1.5); ctx.lineWidth = 0.5; ctx.stroke(); // the arm leaves the stage
  const closed = state.muted || state.curl > 0.5;
  if (!closed) disc(state.ratio, fore, back);
  limb(p, [5, 6, 7, 8], THICK, HAND, back); limb(p, [1, 2, 3, 4], THICK * 1.08, HAND, back);
  ctx.restore();
};
const render = () => {
  if (state.mode !== "camera") { draw(); return; }
  ctx.clearRect(0, 0, W, H);
  Feed.draw(ctx, video, feedArea, state.points, {
    percent: state.muted ? 0 : state.percent, muted: state.muted, paused: state.paused, beat: state.beat, turn: state.turn,
    still: still.matches, fist: fist.count / fist.frames, palm: palm.count / palm.frames, ink: INK, stage: STAGE,
  });
};

/* The music: a small loop made here, so there is no file to load or license. */
let audio, master, analyser, wave, nextStep = 0, step = 0, timer;
const startMusic = () => {
  if (audio) return;
  audio = new AudioContext(); master = audio.createGain(); analyser = audio.createAnalyser(); analyser.fftSize = 512; wave = new Uint8Array(256);
  const bus = audio.createDynamicsCompressor(); bus.connect(analyser); bus.connect(master); master.connect(audio.destination); master.gain.value = 0;
  const noise = audio.createBuffer(1, audio.sampleRate * 0.2, audio.sampleRate); noise.getChannelData(0).forEach((_, i, a) => { a[i] = Math.random() * 2 - 1; });
  const envelope = (t, peak, length) => { const g = audio.createGain(); g.gain.setValueAtTime(peak, t); g.gain.exponentialRampToValueAtTime(0.001, t + length); g.connect(bus); return g; };
  const tone = (t, type, hz, peak, length, cut) => {
    const o = audio.createOscillator(); o.type = type; o.frequency.value = hz;
    const f = audio.createBiquadFilter(); f.frequency.value = cut; o.connect(f).connect(envelope(t, peak, length)); o.start(t); o.stop(t + length); return o;
  };
  const hit = (t, peak, length, cut) => {
    const n = audio.createBufferSource(); n.buffer = noise; const f = audio.createBiquadFilter(); f.type = "highpass"; f.frequency.value = cut; n.connect(f).connect(envelope(t, peak, length)); n.start(t); n.stop(t + length);
  };
  const hz = (note) => 440 * 2 ** ((note - 69) / 12);
  const CHORDS = [[57, 60, 64, 67], [53, 57, 60, 64], [60, 64, 67, 71], [55, 59, 62, 65]];
  const play = (t, i) => {
    const bar = CHORDS[Math.floor(i / 16) % 4], s = i % 16;
    if (s % 4 === 0) tone(t, "sine", 120, 0.9, 0.22, 4000).frequency.exponentialRampToValueAtTime(42, t + 0.12);
    if (s % 8 === 4) hit(t, 0.35, 0.14, 1800);
    if (s % 4 === 2) hit(t, 0.16, 0.05, 7000);
    if ([0, 3, 6, 10, 14].includes(s)) tone(t, "sawtooth", hz(bar[0] - 24), 0.32, 0.2, 420);
    if ([2, 7, 10].includes(s)) bar.forEach((n) => tone(t, "triangle", hz(n + 12), 0.1, 0.34, 2600));
  };
  nextStep = audio.currentTime + 0.05;
  timer = setInterval(() => {
    if (audio.state !== "running") return;
    while (nextStep < audio.currentTime + 0.15) { play(nextStep, step); step += 1; nextStep += 60 / 106 / 4; }
  }, 40);
};

/* One place changes what is heard and shown. */
const range = $("range"), level = $("level");
const apply = () => {
  const shown = state.muted ? 0 : Math.round(state.percent);
  level.textContent = shown; document.documentElement.style.setProperty("--w", 55 + shown * 0.85);
  range.value = Math.round(state.percent); range.setAttribute("aria-valuetext", state.muted ? "Muted" : `${shown} percent`);
  document.body.classList.toggle("muted", state.muted);
  $("mute").setAttribute("aria-pressed", state.muted); $("pause").setAttribute("aria-pressed", state.paused);
  if (audio) {
    master.gain.setTargetAtTime(state.muted ? 0 : (state.percent / 100) ** 2, audio.currentTime, 0.02);
    if (state.paused) audio.suspend(); else audio.resume();
  }
  wake();
};
const setPercent = (percent) => { state.percent = percent; state.ratio = G.LIMITS.pinchMin + (percent / 100) * (G.LIMITS.pinchMax - G.LIMITS.pinchMin); apply(); };
const toggleMute = () => { state.muted = !state.muted; if (state.mode === "camera" && !still.matches) Feed.burst(); apply(); };
const togglePause = () => { state.paused = !state.paused; if (state.mode === "camera" && !still.matches) Feed.burst(); apply(); };

/* Frames run only while something moves: music, the camera, or the drawn hand closing. */
let frame = 0;
const wake = () => { if (!frame) frame = requestAnimationFrame(tick); };
const tick = () => {
  frame = 0;
  if (state.mode === "camera") readCamera();
  const goal = state.muted ? 1 : 0;
  state.curl = still.matches ? goal : state.curl + (goal - state.curl) * 0.25;
  if (Math.abs(goal - state.curl) < 0.01) state.curl = goal;
  const sounding = audio && audio.state === "running" && !state.muted && !state.paused;
  if (sounding && !still.matches) {
    analyser.getByteFrequencyData(wave);
    state.beat = Math.max(state.beat * 0.86, Math.max(0, (wave[1] - 150) / 105)); state.turn += 0.02;
  } else state.beat = 0;
  if (state.mode === "camera" && !still.matches) state.turn += 0.01;
  render();
  if (!document.hidden && (state.mode === "camera" || state.curl !== goal || (sounding && !still.matches))) wake();
};
document.addEventListener("visibilitychange", wake);
addEventListener("resize", () => { layout(); wake(); });

/* Mouse, touch and keyboard: the distance from the middle of the disc is the pinch. */
const begin = (mode) => { state.mode = mode; document.body.classList.add("playing"); document.body.classList.toggle("camera", mode === "camera"); startMusic(); layout(); apply(); range.focus({ preventScroll: true }); };
let dragging = false;
const drag = (e) => setPercent(G.pinchToPercent((2 * Math.hypot(e.clientX - CX, e.clientY - CY)) / S));
canvas.addEventListener("pointerdown", (e) => { if (state.mode !== "touch") return; dragging = true; canvas.setPointerCapture(e.pointerId); drag(e); });
canvas.addEventListener("pointermove", (e) => { if (state.mode === "touch" && (dragging || e.pointerType === "mouse")) drag(e); });
for (const end of ["pointerup", "pointercancel"]) canvas.addEventListener(end, () => { dragging = false; });
range.addEventListener("input", () => setPercent(Number(range.value)));
$("mute").onclick = toggleMute; $("pause").onclick = togglePause;
const byHand = () => { $("status").textContent = "Move away from the disc to turn it up, towards it to turn it down."; begin("touch"); };
$("hands").onclick = byHand;

/* The camera. */
// Served from this site (tools/fetch_web_tracker.py), and the page's own policy allows no other host.
const TRACKER = new URL("tracker/", document.baseURI).href;
const video = document.createElement("video"); video.playsInline = true; video.muted = true;
let tracker, lastTime = -1, smoothed = null;
const fist = new G.Hold(G.LIMITS.fistFrames), palm = new G.Hold(G.LIMITS.palmFrames, G.LIMITS.palmMove);
const readCamera = () => {
  if (video.currentTime === lastTime || video.readyState < 2) return;
  lastTime = video.currentTime;
  const found = tracker.detectForVideo(video, performance.now()).landmarks[0];
  const status = found ? "Open the pinch to turn it up." : "Hold one hand up to the camera.";
  if ($("status").textContent !== status) $("status").textContent = status;
  if (!found) { state.points = null; smoothed = null; fist.update(false); palm.update(false); return; }
  const w = video.videoWidth, h = video.videoHeight;
  const points = found.map(({ x, y }) => [(1 - x) * w, y * h]); // mirrored, like a mirror
  state.points = points;
  const fistSeen = G.isFist(points), palmSeen = !fistSeen && G.isPalm(points);
  if (fist.update(fistSeen, points)) toggleMute();
  if (palm.update(palmSeen, points)) togglePause();
  const ratio = G.pinchRatio(points);
  if (ratio === null || fist.forming || palm.forming) return; // a closing fist also closes the pinch
  smoothed = G.smooth(smoothed, ratio);
  setPercent(G.pinchToPercent(smoothed));
};
const stopCamera = () => { video.srcObject?.getTracks().forEach((track) => track.stop()); video.srcObject = null; };
$("stop").onclick = () => { stopCamera(); state.points = null; smoothed = null; fist.update(false); palm.update(false); $("stop").hidden = true; byHand(); };
$("camera").onclick = async () => {
  const button = $("camera"), label = button.textContent;
  startMusic(); // inside the click, or the browser keeps it silent
  button.disabled = true; button.textContent = "Starting...";
  try {
    video.srcObject = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" }, audio: false });
    await video.play();
    const { FilesetResolver, HandLandmarker } = await import(`${TRACKER}vision_bundle.mjs`);
    const files = await FilesetResolver.forVisionTasks(`${TRACKER}wasm`);
    tracker = await HandLandmarker.createFromOptions(files, { baseOptions: { modelAssetPath: `${TRACKER}hand_landmarker.task`, delegate: "GPU" }, runningMode: "VIDEO", numHands: 1 });
    video.srcObject.getVideoTracks()[0].onended = () => $("stop").click(); // unplugged, or taken back in the browser
    $("stop").hidden = false;
    begin("camera");
  } catch (error) {
    stopCamera();
    $("promise").textContent = error.name === "NotAllowedError" ? "The camera is blocked. Allow it in the address bar, or use the mouse or touch."
      : error.name === "NotFoundError" ? "No camera found. Use the mouse or touch." : "The hand tracking could not start. Use the mouse or touch.";
  } finally { button.disabled = false; button.textContent = label; }
};

$("save").onclick = () => canvas.toBlob((blob) => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob); link.download = "hand-volume.png"; link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});

layout(); draw();
document.fonts.ready.then(() => { layout(); wake(); });
