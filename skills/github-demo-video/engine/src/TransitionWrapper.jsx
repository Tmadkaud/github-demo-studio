// Crossfade + slight push-in/blur at scene boundaries. Adjacent Series
// sequences overlap by TRANSITION_OVERLAP frames, so the outgoing fade-out and
// the incoming fade-in play together (~10 frames blends cleanly; 15+ garbles).
// The first scene does not fade in from black and the last one does not fade
// out, so the video opens and ends on a meaningful frame (poster / pause).
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

const T = 10;
const CL = { extrapolateLeft: "clamp", extrapolateRight: "clamp" };

export function TransitionWrapper({ children, durationInFrames, fadeIn = true, fadeOut = true }) {
  const frame = useCurrentFrame();
  const inP = fadeIn ? interpolate(frame, [0, T], [0, 1], CL) : 1;
  const outP = fadeOut ? interpolate(frame, [durationInFrames - T, durationInFrames], [1, 0], CL) : 1;
  const opacity = Math.min(inP, outP);
  const scale = frame < durationInFrames / 2 ? interpolate(inP, [0, 1], [1.06, 1]) : interpolate(outP, [0, 1], [1.06, 1]);
  const blur = Math.max(interpolate(inP, [0, 1], [6, 0]), interpolate(outP, [0, 1], [6, 0]));
  return <AbsoluteFill style={{ opacity, transform: `scale(${scale})`, filter: blur > 0.01 ? `blur(${blur}px)` : undefined }}>{children}</AbsoluteFill>;
}

export const TRANSITION_OVERLAP = T;
