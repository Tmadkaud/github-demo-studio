// Bundles the engine once, then renders every job of a jobs file.
//   node render.mjs <jobs.json>
// jobs.json: { "publicDir": "<project>/public", "concurrency": 6,
//   "jobs": [ { "kind": "video", "timeline": "<timeline.json>", "out": "<file.mp4>" },
//             { "kind": "still", "timeline": "<timeline.json>", "scene": 2, "frames": [30, 150], "outDir": "<dir>" } ] }
// Progress lines go to stdout ("PROGRESS <out> <pct>"), errors exit with code 1.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";

const here = path.dirname(fileURLToPath(import.meta.url));
const spec = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const publicDir = path.resolve(spec.publicDir);
const t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.join(here, "src", "index.jsx"), publicDir, onProgress: () => undefined });
console.log(`BUNDLED ${((Date.now() - t0) / 1000).toFixed(1)} s`);

for (const job of spec.jobs) {
  const video = JSON.parse(fs.readFileSync(job.timeline, "utf8"));
  if (job.kind === "still") {
    const inputProps = { video, sceneIdx: job.scene };
    const composition = await selectComposition({ serveUrl, id: "DemoScene", inputProps });
    fs.mkdirSync(job.outDir, { recursive: true });
    for (const f of job.frames) {
      const frame = Math.min(f, composition.durationInFrames - 1);
      const output = path.join(job.outDir, `${video.id}_${video.lang}_s${String(job.scene).padStart(2, "0")}_f${String(frame).padStart(4, "0")}.png`);
      await renderStill({ composition, serveUrl, output, frame, inputProps, overwrite: true });
      console.log(`STILL ${output}`);
    }
    continue;
  }
  const inputProps = { video };
  const composition = await selectComposition({ serveUrl, id: "Demo", inputProps });
  fs.mkdirSync(path.dirname(job.out), { recursive: true });
  const t1 = Date.now();
  let last = -1;
  await renderMedia({
    composition,
    serveUrl,
    codec: "h264",
    outputLocation: job.out,
    inputProps,
    concurrency: spec.concurrency ?? 6,
    pixelFormat: "yuv420p",
    colorSpace: "bt709",
    audioCodec: "aac",
    // versions without voice-over have no <Audio>: keep a (silent) audio track for players and editors
    enforceAudioTrack: true,
    jpegQuality: 95,
    overwrite: true,
    onProgress: ({ progress }) => {
      const pct = Math.floor(progress * 10) * 10;
      if (pct !== last) {
        last = pct;
        console.log(`PROGRESS ${path.basename(job.out)} ${pct}%`);
      }
    },
  });
  console.log(`RENDERED ${job.out} ${composition.durationInFrames} frames in ${((Date.now() - t1) / 1000).toFixed(0)} s`);
}
