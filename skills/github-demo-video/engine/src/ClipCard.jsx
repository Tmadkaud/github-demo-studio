// Screen-recording card: plays one or more source segments back to back (each
// with its own playback rate), holds the last frame for the remainder of the
// scene, and frames the recording (1920x1200 unless srcW/srcH say otherwise) through an animated "view" rect
// (slow zoom/pan toward the area of interest; never distorted, always inside
// the recording). Optional masks redact sensitive values in source pixels.
import { Easing, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { C, CARD, FONT, SRC_H, SRC_W } from "./theme";

const EASES = {
  inout: Easing.bezier(0.45, 0, 0.2, 1),
  out: Easing.bezier(0.16, 1, 0.3, 1),
  linear: (t) => t,
};

function lerp(a, b, t) {
  return a + (b - a) * t;
}

export function viewAt(kfs, frame, srcW = SRC_W, srcH = SRC_H) {
  if (!kfs || !kfs.length) return { cx: srcW / 2, cy: srcH / 2, w: srcW };
  let i = -1;
  for (let k = 0; k < kfs.length; k++) if (kfs[k].f <= frame) i = k;
  if (i < 0) return kfs[0];
  if (i === kfs.length - 1) return kfs[i];
  const a = kfs[i];
  const b = kfs[i + 1];
  const t = (frame - a.f) / (b.f - a.f);
  const e = (EASES[b.ease] || EASES.inout)(Math.min(1, Math.max(0, t)));
  return {
    cx: lerp(a.cx, b.cx, e),
    cy: lerp(a.cy, b.cy, e),
    w: Math.exp(lerp(Math.log(a.w), Math.log(b.w), e)),
  };
}

function rectFor(v, srcW = SRC_W, srcH = SRC_H) {
  // Widest view that keeps the card aspect inside the recording (1920 for 1920x1200 clips).
  const w = Math.min(srcW, (srcH * CARD.w) / CARD.h, v.w);
  const h = (w * CARD.h) / CARD.w;
  const x = Math.min(Math.max(v.cx - w / 2, 0), srcW - w);
  const y = Math.min(Math.max(v.cy - h / 2, 0), srcH - h);
  return { x, y, w, h };
}

function Mask({ m, scale, rx, ry }) {
  return (
    <div
      style={{
        position: "absolute",
        left: (m.x - rx) * scale,
        top: (m.y - ry) * scale,
        width: m.w * scale,
        height: m.h * scale,
        borderRadius: 4 * scale,
        background: m.bg || "#262c36",
        display: "flex",
        alignItems: "center",
        paddingLeft: 6 * scale,
        color: "#8b949e",
        fontFamily: FONT,
        fontSize: Math.max(8, m.h * 0.62 * scale),
        letterSpacing: 1.5 * scale,
        overflow: "hidden",
        whiteSpace: "nowrap",
      }}
    >
      {m.label || "••••••••••••••••"}
    </div>
  );
}

function Highlight({ hl, scale, rx, ry, frame }) {
  const fade = 8;
  const a = interpolate(frame, [hl.f0, hl.f0 + fade, hl.f1 - fade, hl.f1], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  if (a <= 0) return null;
  const grow = interpolate(frame, [hl.f0, hl.f0 + 12], [1.06, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pad = 6;
  return (
    <div
      style={{
        position: "absolute",
        left: (hl.x - rx) * scale - pad,
        top: (hl.y - ry) * scale - pad,
        width: hl.w * scale + pad * 2,
        height: hl.h * scale + pad * 2,
        borderRadius: 10,
        border: `3px solid ${C.accent}`,
        background: "rgba(94,236,131,0.07)",
        boxShadow: "0 0 0 4px rgba(94,236,131,0.16), 0 0 26px 4px rgba(94,236,131,0.45)",
        opacity: a,
        transform: `scale(${grow})`,
        pointerEvents: "none",
      }}
    />
  );
}

export function ClipCard({ src, segments, hold, view, masks, highlights, srcW = SRC_W, srcH = SRC_H }) {
  const frame = useCurrentFrame();
  const r = rectFor(viewAt(view, frame, srcW, srcH), srcW, srcH);
  const scale = CARD.w / r.w;
  const videoStyle = {
    position: "absolute",
    left: -r.x * scale,
    top: -r.y * scale,
    width: srcW * scale,
    height: srcH * scale,
  };
  return (
    <div
      style={{
        position: "absolute",
        left: CARD.x,
        top: CARD.y,
        width: CARD.w,
        height: CARD.h,
        borderRadius: 16,
        overflow: "hidden",
        background: "#0d1117",
        border: `1px solid ${C.border}`,
        boxShadow: "0 30px 80px rgba(0,0,0,0.62), 0 0 0 1px rgba(94,236,131,0.05), 0 0 60px rgba(94,236,131,0.06)",
      }}
    >
      {segments.map((s, i) => (
        <Sequence key={i} from={s.start} durationInFrames={s.len} layout="none">
          <OffthreadVideo src={staticFile(s.src || src)} trimBefore={s.trimBefore} playbackRate={s.rate} muted style={videoStyle} />
        </Sequence>
      ))}
      {hold && hold.len > 0 ? (
        // A near-zero playback rate keeps the last displayed source frame on
        // screen (Freeze clamps to the composition length, so it is avoided).
        <Sequence from={hold.start} durationInFrames={hold.len} layout="none">
          <OffthreadVideo src={staticFile(hold.clip || src)} trimBefore={hold.src} playbackRate={0.000001} muted style={videoStyle} />
        </Sequence>
      ) : null}
      {(masks || [])
        .filter((m) => frame >= (m.f0 ?? 0) && frame < (m.f1 ?? 1e9))
        .map((m, i) => (
          <Mask key={i} m={m} scale={scale} rx={r.x} ry={r.y} />
        ))}
      {(highlights || []).map((hl, i) => (
        <Highlight key={`h${i}`} hl={hl} scale={scale} rx={r.x} ry={r.y} frame={frame} />
      ))}
    </div>
  );
}
