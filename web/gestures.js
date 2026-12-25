// The gesture rules of the Windows program (mapping.py, gestures.py), for the browser.
// `points` are 21 [x, y] pixel positions in MediaPipe's order.
(function (root) {
  const WRIST = 0, THUMB_MCP = 2, THUMB_TIP = 4, INDEX_TIP = 8, MIDDLE_MCP = 9;
  const FINGERS = [[8, 6], [12, 10], [16, 14], [20, 18]]; // [tip, PIP] of index, middle, ring, little finger
  // Fitted on HaGRID; the same values as config.py.
  const LIMITS = {
    pinchMin: 0.15, pinchMax: 1.0, smoothing: 0.4,
    fistExtension: 0.77, fistThumbReach: 0.56, fistFrames: 10,
    palmExtension: 1.27, palmThumbExtension: 1.34, palmFrames: 30, palmMove: 0.25,
  };

  const distance = (points, a, b) => Math.hypot(points[b][0] - points[a][0], points[b][1] - points[a][1]);
  const handSize = (points) => distance(points, WRIST, MIDDLE_MCP);

  const pinchRatio = (points) => {
    const size = handSize(points);
    return size === 0 ? null : distance(points, THUMB_TIP, INDEX_TIP) / size;
  };
  const pinchToPercent = (ratio, low = LIMITS.pinchMin, high = LIMITS.pinchMax) =>
    Math.min(1, Math.max(0, (ratio - low) / (high - low))) * 100;
  const smooth = (previous, current, alpha = LIMITS.smoothing) =>
    previous === null ? current : alpha * current + (1 - alpha) * previous;

  const extensions = (points) => {
    const all = FINGERS.map(([tip, pip]) => {
      const toPip = distance(points, WRIST, pip);
      return toPip === 0 ? null : distance(points, WRIST, tip) / toPip;
    });
    return handSize(points) === 0 || all.includes(null) ? null : all;
  };
  const isFist = (points) => {
    const all = extensions(points);
    return all !== null && Math.max(...all) <= LIMITS.fistExtension
      && distance(points, THUMB_TIP, MIDDLE_MCP) / handSize(points) <= LIMITS.fistThumbReach;
  };
  const isPalm = (points) => {
    const all = extensions(points);
    const base = distance(points, WRIST, THUMB_MCP);
    return all !== null && base !== 0 && Math.min(...all) >= LIMITS.palmExtension
      && distance(points, WRIST, THUMB_TIP) / base >= LIMITS.palmThumbExtension;
  };

  // Acts once after `frames` frames in a row; with `maxMove`, only while the hand stays still.
  class Hold {
    constructor(frames, maxMove = Infinity) {
      this.frames = frames;
      this.maxMove = maxMove;
      this.count = 0;
      this.anchor = null;
    }
    get forming() {
      return this.count > 0;
    }
    update(active, points) {
      if (!active) {
        this.count = 0;
        this.anchor = null;
        return false;
      }
      const [x, y] = points[MIDDLE_MCP];
      if (!this.anchor || Math.hypot(x - this.anchor[0], y - this.anchor[1]) > this.maxMove * handSize(points)) {
        this.count = 0;
        this.anchor = [x, y];
      }
      this.count += 1;
      return this.count === this.frames;
    }
  }

  const api = { LIMITS, pinchRatio, pinchToPercent, smooth, isFist, isPalm, handSize, Hold };
  if (typeof module === "object") module.exports = api;
  else root.Gestures = api;
})(typeof self === "undefined" ? this : self);
