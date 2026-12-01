// Assembly: one Series.Sequence per scene (overlapping by the transition),
// each with its narration track. The timeline comes from the render props
// (built by tools/build.py: duration = ceil(narration s * 30) + 20 frames,
// or the clip length when the footage is longer).
import { AbsoluteFill, Audio, Series, staticFile } from "remotion";
import { LangProvider } from "./i18n";
import { SCENE_TYPES } from "./scenes";
import { C } from "./theme";
import { TransitionWrapper, TRANSITION_OVERLAP } from "./TransitionWrapper";

export function Scene({ scene, footer, first }) {
  const Comp = SCENE_TYPES[scene.type];
  if (!Comp) throw new Error(`Unsupported scene type ${scene.type}`);
  return <Comp scene={scene} footer={footer} first={first} />;
}

export const Video = ({ video: v }) => {
  const n = v.scenes.length;
  return (
    <LangProvider lang={v.lang}>
      <AbsoluteFill style={{ backgroundColor: C.bgDeep }}>
        <Series>
          {v.scenes.map((s, i) => (
            <Series.Sequence key={i} durationInFrames={s.duration} offset={i === 0 ? 0 : -TRANSITION_OVERLAP}>
              <TransitionWrapper durationInFrames={s.duration} fadeIn={i > 0} fadeOut={i < n - 1}>
                <Scene scene={s} footer={v.footer} first={i === 0} />
              </TransitionWrapper>
              {s.audio ? <Audio src={staticFile(s.audio)} /> : null}
            </Series.Sequence>
          ))}
        </Series>
      </AbsoluteFill>
    </LangProvider>
  );
};

export const SceneStill = ({ video: v, sceneIdx }) => (
  <LangProvider lang={v.lang}>
    <Scene scene={v.scenes[sceneIdx]} footer={v.footer} first={sceneIdx === 0} />
  </LangProvider>
);
