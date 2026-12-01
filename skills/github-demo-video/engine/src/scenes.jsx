// Scene components. Each receives its copy from the generated timeline, so one
// file serves every storyboard.
import { AbsoluteFill, interpolate, spring, useCurrentFrame } from "remotion";
import { ClipCard } from "./ClipCard";
import { C, CARD, FONT, FONT_DISPLAY } from "./theme";
import { Background, CaptionBand, Footer, Kicker, Pills, useCinematicIn, useSettle, useTypo } from "./ui";

function AccentRule({ style }) {
  return (
    <div
      style={{
        width: 120,
        height: 4,
        borderRadius: 2,
        background: `linear-gradient(90deg, rgba(94,236,131,0) 0%, ${C.accent} 50%, rgba(94,236,131,0) 100%)`,
        ...style,
      }}
    />
  );
}

export function HookScene({ scene, footer, first }) {
  const ty = useTypo();
  const k0 = useCinematicIn(0);
  const t0 = useCinematicIn(5);
  const r0 = useCinematicIn(10, 1.0, 0);
  const tg0 = useCinematicIn(12);
  const settle = useSettle(0);
  const k = first ? settle : k0;
  const t = first ? settle : t0;
  const r = first ? settle : r0;
  const tg = first ? settle : tg0;
  const p = useCinematicIn(first ? 8 : 18);
  return (
    <AbsoluteFill>
      <Background />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", padding: "0 140px 40px" }}>
        <Kicker label={scene.kicker} size={22} style={k} />
        <div
          style={{
            ...t,
            fontFamily: FONT_DISPLAY,
            fontWeight: 800,
            fontSize: 90,
            lineHeight: 1.04,
            letterSpacing: -1.5,
            color: C.text,
            textAlign: "center", textWrap: "balance",
            marginTop: 38,
            maxWidth: 1560,
          }}
        >
          {ty(scene.title)}
        </div>
        <AccentRule style={{ ...r, marginTop: 34 }} />
        <div
          style={{
            ...tg,
            fontFamily: FONT,
            fontWeight: 500,
            fontSize: 35,
            lineHeight: 1.3,
            color: C.muted,
            textAlign: "center", textWrap: "balance",
            marginTop: 30,
            maxWidth: 1340,
          }}
        >
          {ty(scene.tagline)}
        </div>
        <Pills items={scene.pills} style={{ ...p, marginTop: 52 }} />
      </AbsoluteFill>
      <Footer text={footer} />
    </AbsoluteFill>
  );
}

function StatusPills({ items, style }) {
  const ty = useTypo();
  if (!items || !items.length) return null;
  return (
    <div style={{ display: "flex", gap: 14, justifyContent: "center", flexWrap: "wrap", maxWidth: 1640, ...style }}>
      {items.map((p) => {
        const i = p.indexOf(" · ");
        const name = i >= 0 ? p.slice(0, i) : p;
        const status = i >= 0 ? p.slice(i + 3) : null;
        return (
          <div
            key={p}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              padding: "10px 22px",
              borderRadius: 999,
              border: `1.5px solid ${C.border}`,
              background: C.panel,
              fontFamily: FONT,
              fontSize: 22,
              whiteSpace: "nowrap",
            }}
          >
            <span style={{ width: 8, height: 8, borderRadius: "50%", background: C.accent2, flex: "none" }} />
            <span style={{ color: C.text, fontWeight: 600 }}>{ty(name)}</span>
            {status ? <span style={{ color: C.accent, fontWeight: 700 }}>{status}</span> : null}
          </div>
        );
      })}
    </div>
  );
}

export function OutroScene({ scene, footer }) {
  const ty = useTypo();
  const k = useCinematicIn(0);
  const t = useCinematicIn(5);
  const r = useCinematicIn(10, 1.0, 0);
  const tg = useCinematicIn(12);
  const p = useCinematicIn(18);
  const long = (scene.title || "").length > 48;
  return (
    <AbsoluteFill>
      <Background />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", padding: "0 140px 40px" }}>
        <Kicker label={scene.kicker} size={22} style={k} />
        <div
          style={{
            ...t,
            fontFamily: FONT_DISPLAY,
            fontWeight: 800,
            fontSize: long ? 70 : 82,
            lineHeight: 1.08,
            letterSpacing: -1.2,
            color: C.text,
            textAlign: "center", textWrap: "balance",
            marginTop: 38,
            maxWidth: 1600,
          }}
        >
          {ty(scene.title)}
        </div>
        <AccentRule style={{ ...r, marginTop: 34 }} />
        <div
          style={{
            ...tg,
            fontFamily: FONT,
            fontWeight: 500,
            fontSize: 34,
            lineHeight: 1.3,
            color: C.muted,
            textAlign: "center", textWrap: "balance",
            marginTop: 30,
            maxWidth: 1400,
          }}
        >
          {ty(scene.tagline)}
        </div>
        <StatusPills items={scene.pills} style={{ ...p, marginTop: 52 }} />
      </AbsoluteFill>
      <Footer text={footer} />
    </AbsoluteFill>
  );
}

// One-line clip header: kicker pill + headline must fit in ~1780 px.
function headlineSize(headline = "", kicker = "") {
  const budget = 1780 - (kicker || "").length * 13.5 - 90;
  const est = (headline || "").length * 21.5; // ~px per char at 40 px
  return est <= budget ? 40 : Math.max(28, Math.floor((40 * budget) / est));
}

// The first scene of a video (no title slide before it) is fully visible on
// frame 0, so the file's first frame works as a poster / thumbnail.
export function ClipScene({ scene, footer, first }) {
  const ty = useTypo();
  const frame = useCurrentFrame();
  const k0 = useCinematicIn(0, 1.12, 6);
  const h0 = useCinematicIn(4, 1.12, 6);
  const settle = useSettle(0, 1.02);
  const k = first ? {} : k0;
  const h = first ? {} : h0;
  const cardOpacity = first ? 1 : interpolate(frame, [4, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cardScale = first ? 1 : interpolate(frame, [4, 18], [0.985, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={first ? settle : undefined}>
      <Background />
      <div
        style={{
          position: "absolute",
          top: 22,
          left: 60,
          right: 60,
          height: 50,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: 22,
        }}
      >
        <Kicker label={scene.kicker} size={17} style={k} />
        <div
          style={{
            ...h,
            fontFamily: FONT_DISPLAY,
            fontWeight: 700,
            fontSize: headlineSize(scene.headline, scene.kicker),
            letterSpacing: -0.4,
            color: C.text,
            whiteSpace: "nowrap",
          }}
        >
          {ty(scene.headline)}
        </div>
      </div>
      <AbsoluteFill style={{ opacity: cardOpacity, transform: `scale(${cardScale})`, transformOrigin: `${CARD.x + CARD.w / 2}px ${CARD.y + CARD.h / 2}px` }}>
        <ClipCard src={scene.src} segments={scene.segments} hold={scene.hold} view={scene.view} masks={scene.masks} highlights={scene.highlights} srcW={scene.srcW} srcH={scene.srcH} />
      </AbsoluteFill>
      <CaptionBand text={scene.caption} top={CARD.y + CARD.h + 14} instant={first} />
      <Footer text={footer} />
    </AbsoluteFill>
  );
}

// Reveal of one list item (row/bullet) at frame `at`: slide in from the left,
// fade and de-blur; the accent bar lights up briefly while it is "spoken".
function useReveal(at) {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - at);
  const s = spring({ frame: local, fps: 30, config: { damping: 200, mass: 0.8, stiffness: 110 } });
  return {
    style: {
      opacity: interpolate(local, [0, 9], [0, 1], { extrapolateRight: "clamp" }),
      transform: `translateX(${interpolate(s, [0, 1], [-46, 0])}px)`,
      filter: `blur(${interpolate(s, [0, 1], [6, 0])}px)`,
    },
    glow: interpolate(frame, [at, at + 8, at + 40, at + 70], [0, 1, 1, 0.35], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
  };
}

function ListTitle({ scene }) {
  const ty = useTypo();
  const k = useCinematicIn(0);
  const t = useCinematicIn(5);
  const r = useCinematicIn(10, 1.0, 0);
  return (
    <>
      <Kicker label={scene.kicker} size={21} style={k} />
      <div
        style={{
          ...t,
          fontFamily: FONT_DISPLAY,
          fontWeight: 800,
          fontSize: (scene.title || "").length > 46 ? 58 : 64,
          lineHeight: 1.08,
          letterSpacing: -1,
          color: C.text,
          textAlign: "center",
          textWrap: "balance",
          marginTop: 30,
          maxWidth: 1600,
        }}
      >
        {ty(scene.title || scene.headline)}
      </div>
      <AccentRule style={{ ...r, marginTop: 26 }} />
    </>
  );
}

function DataRow({ row, at, compact }) {
  const ty = useTypo();
  const { style, glow } = useReveal(at);
  return (
    <div
      style={{
        ...style,
        display: "flex",
        alignItems: "center",
        width: 1560,
        minHeight: compact ? 128 : 150,
        borderRadius: 18,
        background: C.panel,
        border: `1px solid ${C.border}`,
        boxShadow: `0 18px 40px rgba(0,0,0,0.35), 0 0 ${Math.round(34 * glow)}px rgba(94,236,131,${0.16 * glow})`,
        overflow: "hidden",
      }}
    >
      <div style={{ alignSelf: "stretch", width: 6, background: C.accent, opacity: 0.45 + 0.55 * glow, flex: "none" }} />
      <div
        style={{
          width: 430,
          flex: "none",
          padding: "0 30px 0 34px",
          fontFamily: FONT,
          fontWeight: 700,
          fontSize: 29,
          lineHeight: 1.25,
          color: C.accent,
          textWrap: "balance",
        }}
      >
        {ty(row.label)}
      </div>
      <div style={{ width: 1, alignSelf: "stretch", margin: "22px 0", background: C.border, flex: "none" }} />
      <div style={{ flex: 1, padding: compact ? "18px 40px" : "22px 40px" }}>
        <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 800, fontSize: compact ? 48 : 54, lineHeight: 1.08, letterSpacing: -0.5, color: C.text }}>
          {ty(row.value)}
        </div>
        {row.note ? (
          <div style={{ fontFamily: FONT, fontWeight: 500, fontSize: 24, lineHeight: 1.35, color: C.muted, marginTop: 8 }}>{ty(row.note)}</div>
        ) : null}
      </div>
    </div>
  );
}

// Data scene: kicker, title, rows {label, value, note} revealed one by one
// (timed to the narration), footnote in small print.
export function DataScene({ scene, footer }) {
  const ty = useTypo();
  const frame = useCurrentFrame();
  const rows = scene.rows || [];
  const reveal = scene.reveal || rows.map((_, i) => 24 + i * 18);
  const compact = rows.length > 3;
  const lastAt = reveal.length ? reveal[reveal.length - 1] : 30;
  const fn = interpolate(frame, [lastAt + 6, lastAt + 20], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill>
      <Background />
      <AbsoluteFill style={{ alignItems: "center", flexDirection: "column", paddingTop: 92 }}>
        <ListTitle scene={scene} />
        <div style={{ display: "flex", flexDirection: "column", gap: compact ? 16 : 22, marginTop: 44 }}>
          {rows.map((row, i) => (
            <DataRow key={i} row={row} at={reveal[i]} compact={compact} />
          ))}
        </div>
      </AbsoluteFill>
      {scene.footnote ? (
        <div
          style={{
            position: "absolute",
            left: 180,
            right: 180,
            bottom: 62,
            textAlign: "center",
            fontFamily: FONT,
            fontWeight: 500,
            fontSize: 21,
            lineHeight: 1.35,
            color: C.muted,
            opacity: fn * 0.85,
            textWrap: "balance",
          }}
        >
          {ty(scene.footnote)}
        </div>
      ) : null}
      <Footer text={footer} />
    </AbsoluteFill>
  );
}

function Bullet({ text, at }) {
  const ty = useTypo();
  const { style, glow } = useReveal(at);
  return (
    <div
      style={{
        ...style,
        display: "flex",
        alignItems: "center",
        gap: 22,
        width: 1280,
        padding: "22px 32px",
        borderRadius: 16,
        background: C.panel,
        border: `1px solid ${C.border}`,
        boxShadow: `0 14px 32px rgba(0,0,0,0.32), 0 0 ${Math.round(30 * glow)}px rgba(94,236,131,${0.14 * glow})`,
      }}
    >
      <span
        style={{
          width: 14,
          height: 14,
          borderRadius: "50%",
          background: C.accent,
          boxShadow: `0 0 ${Math.round(4 + 10 * glow)}px rgba(94,236,131,0.8)`,
          flex: "none",
        }}
      />
      <span style={{ fontFamily: FONT, fontWeight: 600, fontSize: 34, lineHeight: 1.3, color: C.text }}>{ty(text)}</span>
    </div>
  );
}

// Text scene: kicker, title, bullets revealed one by one (timed to the narration).
export function TextScene({ scene, footer }) {
  const ty = useTypo();
  const bullets = scene.bullets || scene.points || [];
  const reveal = scene.reveal || bullets.map((_, i) => 24 + i * 18);
  const tg = useCinematicIn(12);
  return (
    <AbsoluteFill>
      <Background />
      <AbsoluteFill style={{ alignItems: "center", flexDirection: "column", paddingTop: bullets.length > 4 ? 120 : 175 }}>
        <ListTitle scene={scene} />
        {scene.tagline ? (
          <div style={{ ...tg, fontFamily: FONT, fontWeight: 500, fontSize: 32, lineHeight: 1.35, color: C.muted, textAlign: "center", textWrap: "balance", marginTop: 24, maxWidth: 1400 }}>
            {ty(scene.tagline)}
          </div>
        ) : null}
        <div style={{ display: "flex", flexDirection: "column", gap: 20, marginTop: 50 }}>
          {bullets.map((b, i) => (
            <Bullet key={i} text={b} at={reveal[i]} />
          ))}
        </div>
      </AbsoluteFill>
      {scene.caption ? <CaptionBand text={scene.caption} top={970} /> : null}
      <Footer text={footer} />
    </AbsoluteFill>
  );
}

export const SCENE_TYPES = {
  hook: HookScene,
  clip: ClipScene,
  outro: OutroScene,
  text: TextScene,
  data: DataScene,
};
