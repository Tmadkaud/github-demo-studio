// Shared UI primitives: background, entrance motion, kicker, pills, caption
// band and footer.
import { AbsoluteFill, interpolate, spring, useCurrentFrame } from "remotion";
import { useTypo } from "./i18n";
import { C, FONT, FPS } from "./theme";

export { typo, useTypo } from "./i18n";

// Spring entrance: scale 1.18 -> 1, blur 10 -> 0, opacity 0 -> 1 (~12 frames).
export function useCinematicIn(delay, from = 1.18, blurFrom = 10) {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - delay);
  const s = spring({ frame: local, fps: FPS, config: { damping: 200, mass: 0.9, stiffness: 90 } });
  return {
    transform: `scale(${interpolate(s, [0, 1], [from, 1])})`,
    filter: `blur(${interpolate(s, [0, 1], [blurFrom, 0])}px)`,
    opacity: interpolate(local, [0, 12], [0, 1], { extrapolateRight: "clamp" }),
  };
}

// Entrance for the very first scene of a video: fully visible on frame 0 (so
// the file's first frame works as a poster), with a gentle scale settle.
export function useSettle(delay = 0, from = 1.035) {
  const frame = useCurrentFrame();
  const s = spring({ frame: Math.max(0, frame - delay), fps: FPS, config: { damping: 200, mass: 1.2, stiffness: 60 } });
  return { transform: `scale(${interpolate(s, [0, 1], [from, 1])})` };
}

// Near-black green gradient that slowly "breathes" (1 -> 1.07 over 210 frames),
// with two faint accent glows in the Universe style.
export function Background() {
  const frame = useCurrentFrame();
  const s = interpolate(frame, [0, 210], [1, 1.07], { extrapolateRight: "clamp" });
  return (
    <>
      <AbsoluteFill style={{ backgroundColor: C.bgDeep }} />
      <AbsoluteFill
        style={{
          transform: `scale(${s})`,
          background: [
            "radial-gradient(760px 420px at 6% -6%, rgba(72,234,121,0.10) 0%, rgba(72,234,121,0) 70%)",
            "radial-gradient(900px 520px at 96% 108%, rgba(94,236,131,0.08) 0%, rgba(94,236,131,0) 70%)",
            `radial-gradient(1400px 820px at 50% 22%, #152019 0%, ${C.bg} 46%, ${C.bgDeep} 78%)`,
          ].join(", "),
        }}
      />
    </>
  );
}

export function Kicker({ label, size = 20, style }) {
  const t = useTypo();
  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: Math.round(size * 0.6),
        padding: `${Math.round(size * 0.38)}px ${Math.round(size)}px`,
        borderRadius: 999,
        border: `1.5px solid rgba(94,236,131,0.6)`,
        background: "rgba(17,29,22,0.9)",
        color: C.accent,
        fontFamily: FONT,
        fontWeight: 700,
        fontSize: size,
        letterSpacing: size * 0.08,
        whiteSpace: "nowrap",
        boxShadow: "0 0 24px rgba(94,236,131,0.10)",
        ...style,
      }}
    >
      <span
        style={{
          width: Math.round(size * 0.45),
          height: Math.round(size * 0.45),
          borderRadius: "50%",
          background: C.accent,
          boxShadow: `0 0 10px 2px rgba(94,236,131,0.75)`,
          flex: "none",
        }}
      />
      {t(label)}
    </div>
  );
}

export function Pills({ items, style, size = 21 }) {
  const t = useTypo();
  if (!items || !items.length) return null;
  return (
    <div style={{ display: "flex", gap: 14, justifyContent: "center", flexWrap: "wrap", maxWidth: 1560, ...style }}>
      {items.map((p) => (
        <div
          key={p}
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "9px 20px",
            borderRadius: 999,
            border: `1.5px solid ${C.border}`,
            background: C.panel,
            color: C.text,
            fontFamily: FONT,
            fontWeight: 600,
            fontSize: size,
            whiteSpace: "nowrap",
          }}
        >
          <span style={{ width: 8, height: 8, borderRadius: "50%", background: C.accent2, flex: "none" }} />
          {t(p)}
        </div>
      ))}
    </div>
  );
}

export function CaptionBand({ text, top, instant = false }) {
  const t = useTypo();
  const frame = useCurrentFrame();
  if (!text) return null;
  const opacity = instant ? 1 : interpolate(frame, [8, 18], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const y = instant ? 0 : interpolate(frame, [8, 18], [8, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", top, left: 0, right: 0, display: "flex", justifyContent: "center", opacity, transform: `translateY(${y}px)` }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 16,
          maxWidth: 1640,
          padding: "10px 28px 10px 22px",
          borderRadius: 12,
          background: "rgba(17,29,22,0.94)",
          border: `1px solid ${C.border}`,
          boxShadow: "0 10px 30px rgba(0,0,0,0.35)",
        }}
      >
        <span style={{ width: 4, alignSelf: "stretch", borderRadius: 2, background: C.accent, flex: "none" }} />
        <span style={{ fontFamily: FONT, fontWeight: 500, fontSize: 25, lineHeight: 1.3, color: C.text, textAlign: "center" }}>{t(text)}</span>
      </div>
    </div>
  );
}

export function Footer({ text }) {
  const t = useTypo();
  if (!text) return null;
  return (
    <div
      style={{
        position: "absolute",
        bottom: 16,
        left: 0,
        right: 0,
        textAlign: "center",
        color: C.muted2,
        fontFamily: FONT,
        fontWeight: 500,
        fontSize: 16,
        letterSpacing: 0.3,
      }}
    >
      {t(text)}
    </div>
  );
}
