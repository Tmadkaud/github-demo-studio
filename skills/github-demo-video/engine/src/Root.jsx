// Two compositions driven by input props (no project data is bundled):
//   Demo       {video}            -> the narrated video (duration from video.total)
//   DemoScene  {video, sceneIdx}  -> one scene, for still review
// tools/render.py passes the timeline JSON built by tools/build.py.
import { Composition } from "remotion";
import { loadFonts } from "./fonts";
import placeholder from "./placeholder.json";
import { FPS, H, W } from "./theme";
import { SceneStill, Video } from "./Video";

loadFonts();

export const RemotionRoot = () => (
  <>
    <Composition
      id="Demo"
      component={Video}
      fps={FPS}
      width={W}
      height={H}
      durationInFrames={placeholder.total}
      defaultProps={{ video: placeholder }}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.video.total) })}
    />
    <Composition
      id="DemoScene"
      component={SceneStill}
      fps={FPS}
      width={W}
      height={H}
      durationInFrames={placeholder.total}
      defaultProps={{ video: placeholder, sceneIdx: 0 }}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, props.video.scenes[props.sceneIdx]?.duration ?? 1) })}
    />
  </>
);
