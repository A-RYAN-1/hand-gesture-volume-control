// Camera mode: the whole mirrored picture, with everything the tracker sees drawn over it.
// `points` are the 21 landmarks in the mirrored video's own pixels.
(function (root) {
  const G = root.Gestures;
  const FINGERS = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]];
  const COLOURS = ["#ff5a3c", "#ffc61a", "#4be08a", "#38c6ff", "#c58bff"];
  const PALM = [0, 1, 5, 9, 13, 17, 0];
  const TIPS = [4, 8, 12, 16, 20];
  const TRAIL = 14, MAX_SPARKS = 160;
  let trails = TIPS.map(() => []), sparks = [], rings = [], last = null;

  // The largest rectangle of the video's shape inside the area, so nothing is cut off.
  const fit = (area, width, height) => {
    const k = Math.min(area.w / width, area.h / height);
    return { x: area.x + (area.w - width * k) / 2, y: area.y + (area.h - height * k) / 2, w: width * k, h: height * k, k };
  };

  const path = (ctx, at, ids) => { ctx.beginPath(); ids.forEach((i, n) => ctx[n ? "lineTo" : "moveTo"](...at[i])); };
  const arc = (ctx, x, y, r, from, to, colour, width) => {
    ctx.beginPath(); ctx.arc(x, y, r, from, to); ctx.strokeStyle = colour; ctx.lineWidth = width; ctx.stroke();
  };

  const skeleton = (ctx, at, u, beat) => {
    const bones = [[PALM, "#fff"], ...FINGERS.map((ids, n) => [n ? [0, ...ids].slice(1) : [0, ...ids], COLOURS[n]])];
    for (const [ids, colour] of bones) {
      path(ctx, at, ids);
      ctx.strokeStyle = "rgba(23,19,12,.75)"; ctx.lineWidth = u * 0.085; ctx.stroke();
      ctx.strokeStyle = colour; ctx.lineWidth = u * 0.045; ctx.shadowColor = colour; ctx.shadowBlur = u * (0.12 + beat * 0.25); ctx.stroke();
      ctx.shadowBlur = 0;
    }
    at.forEach(([x, y], i) => {
      const r = u * (TIPS.includes(i) ? 0.07 + beat * 0.035 : 0.042);
      ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fillStyle = "#fff"; ctx.fill();
      ctx.strokeStyle = "#17130c"; ctx.lineWidth = u * 0.018; ctx.stroke();
    });
  };

  // A string between thumb and finger that swings with the music, a spinning dial and the volume round it.
  const pinch = (ctx, at, u, s) => {
    const [ax, ay] = at[4], [bx, by] = at[8], mx = (ax + bx) / 2, my = (ay + by) / 2;
    const gap = Math.hypot(bx - ax, by - ay) || 1, nx = -(by - ay) / gap, ny = (bx - ax) / gap;
    ctx.beginPath(); ctx.moveTo(ax, ay);
    for (let i = 1; i <= 24; i += 1) {
      const t = i / 24, swing = s.still ? 0 : Math.sin(t * Math.PI) * Math.sin(t * 18 + s.turn * 14) * u * (0.03 + s.beat * 0.16);
      ctx.lineTo(ax + (bx - ax) * t + nx * swing, ay + (by - ay) * t + ny * swing);
    }
    ctx.strokeStyle = "#ff3df0"; ctx.lineWidth = u * 0.05; ctx.shadowColor = "#ff3df0"; ctx.shadowBlur = u * 0.3; ctx.stroke(); ctx.shadowBlur = 0;
    for (const [x, y] of [at[4], at[8]]) { ctx.beginPath(); ctx.arc(x, y, u * 0.11, 0, 7); ctx.fillStyle = "#ff3df0"; ctx.fill(); }

    const r = Math.max(u * 0.3, gap / 2 + u * 0.18), top = -Math.PI / 2;
    for (let i = 0; i < 3; i += 1) {
      const from = s.turn * (i % 2 ? -2 : 2) + i * 2.1;
      arc(ctx, mx, my, r * (1 - i * 0.09), from, from + 1.4, "rgba(255,255,255,.55)", u * 0.018);
    }
    arc(ctx, mx, my, r + u * 0.13, 0, 7, "rgba(23,19,12,.5)", u * 0.09);
    arc(ctx, mx, my, r + u * 0.13, top, top + (s.percent / 100) * Math.PI * 2, s.stage, u * 0.09);
    return { mx, my, r: r + u * 0.3 };
  };

  const label = (ctx, text, x, y, size, ink, stage) => {
    ctx.font = `800 ${size}px Anybody, system-ui, sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    const w = ctx.measureText(text).width + size;
    ctx.beginPath(); ctx.roundRect(x - w / 2, y - size * 0.75, w, size * 1.5, size); ctx.fillStyle = ink; ctx.fill();
    ctx.fillStyle = stage; ctx.fillText(text, x, y);
  };

  const spark = (x, y, colour, speed, size) => {
    const a = Math.random() * Math.PI * 2;
    if (sparks.length < MAX_SPARKS) sparks.push({ x, y, vx: Math.cos(a) * speed, vy: Math.sin(a) * speed - speed * 0.6, life: 1, colour, size });
  };

  const effects = (ctx, at, u, s) => {
    TIPS.forEach((tip, n) => {
      const trail = trails[n];
      trail.push(at[tip]); if (trail.length > TRAIL) trail.shift();
      for (let i = 1; i < trail.length; i += 1) {
        ctx.beginPath(); ctx.moveTo(...trail[i - 1]); ctx.lineTo(...trail[i]);
        ctx.globalAlpha = i / trail.length * 0.7; ctx.strokeStyle = COLOURS[n]; ctx.lineWidth = u * 0.1 * (i / trail.length); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      if (s.beat > 0.6 && Math.random() < 0.3) spark(...at[tip], COLOURS[n], u * 0.05, u * 0.035);
    });
    if (last !== null && Math.abs(s.percent - last) >= 2) for (const tip of [4, 8]) spark(...at[tip], s.stage, u * 0.07, u * 0.045);
    last = s.percent;
  };

  // A circle that fills while a fist or an open palm is being held.
  const hold = (ctx, at, u, fraction, text, s) => {
    const [x, y] = at[9], r = u * 1.25;
    arc(ctx, x, y, r, 0, 7, "rgba(23,19,12,.45)", u * 0.1);
    arc(ctx, x, y, r, -Math.PI / 2, -Math.PI / 2 + fraction * Math.PI * 2, "#fff", u * 0.1);
    label(ctx, text, x, y + r + u * 0.25, Math.max(13, u * 0.2), s.ink, s.stage);
  };

  const draw = (ctx, video, area, points, s) => {
    const box = fit(area, video.videoWidth || 4, video.videoHeight || 3);
    ctx.save();
    ctx.beginPath(); ctx.roundRect(box.x, box.y, box.w, box.h, 24); ctx.clip();
    ctx.translate(box.x + box.w, box.y); ctx.scale(-1, 1); // a mirror
    if (s.muted || s.paused) ctx.filter = s.muted ? "grayscale(1) brightness(.6)" : "saturate(.35)";
    ctx.drawImage(video, 0, 0, box.w, box.h);
    ctx.restore();

    // The frame beats with the music.
    ctx.beginPath(); ctx.roundRect(box.x, box.y, box.w, box.h, 24);
    ctx.strokeStyle = s.muted ? s.stage : s.ink; ctx.lineWidth = 6 + s.beat * 10; ctx.stroke();

    ctx.save(); // nothing drawn on the hand leaves the picture
    ctx.beginPath(); ctx.roundRect(box.x, box.y, box.w, box.h, 24); ctx.clip();
    const at = points && points.map(([x, y]) => [box.x + x * box.k, box.y + y * box.k]);
    if (at) {
      const u = G.handSize(at) || 1;
      if (!s.still) effects(ctx, at, u, s);
      const closed = s.muted || s.fist > 0;
      const dial = closed ? null : pinch(ctx, at, u, s);
      skeleton(ctx, at, u, s.beat);
      if (dial) {
        const size = Math.max(16, u * 0.26);
        label(ctx, `${Math.round(s.percent)}%`, dial.mx, Math.max(box.y + size, dial.my - dial.r - size * 0.4), size, s.ink, s.stage);
      }
      if (s.fist > 0 && s.fist < 1) hold(ctx, at, u, s.fist, "Hold to mute", s);
      if (s.palm > 0 && s.palm < 1) hold(ctx, at, u, s.palm, "Hold to pause", s);
      if (rings.some((ring) => !ring.at)) rings.forEach((ring) => { ring.at = ring.at || at[9]; });
    } else { trails = TIPS.map(() => []); last = null; }

    for (const p of sparks) {
      p.x += p.vx; p.y += p.vy; p.vy += p.size * 0.06; p.life -= 0.03;
      if (p.life <= 0) continue;
      ctx.globalAlpha = p.life; ctx.beginPath(); ctx.arc(p.x, p.y, p.size * p.life, 0, 7); ctx.fillStyle = p.colour; ctx.fill();
    }
    sparks = sparks.filter((p) => p.life > 0);
    for (const ring of rings) {
      ring.life -= 0.03;
      const [x, y] = ring.at || [box.x + box.w / 2, box.y + box.h / 2];
      if (ring.life > 0 && ring.life < 1) { ctx.globalAlpha = ring.life; arc(ctx, x, y, (1 - ring.life) * box.w * 0.6, 0, 7, s.stage, 14 * ring.life); }
    }
    rings = rings.filter((ring) => ring.life > 0);
    ctx.restore();
  };

  // A shock wave from the hand, for mute and pause.
  const burst = () => rings.push({ life: 1 }, { life: 1.15 });

  root.Feed = { draw, burst };
})(self);
