// Loads the bundled Mona Sans files before any frame is captured, so renders
// never fall back to another face.
import { continueRender, delayRender, staticFile } from "remotion";

const FACES = [
  ["Mona Sans", "MonaSans-Regular.ttf", "400"],
  ["Mona Sans", "MonaSans-Medium.ttf", "500"],
  ["Mona Sans", "MonaSans-SemiBold.ttf", "600"],
  ["Mona Sans", "MonaSans-Bold.ttf", "700"],
  ["Mona Sans", "MonaSans-Black.ttf", "900"],
  ["Mona Sans Display", "MonaSansDisplay-SemiBold.ttf", "600"],
  ["Mona Sans Display", "MonaSansDisplay-Bold.ttf", "700"],
  ["Mona Sans Display", "MonaSansDisplay-ExtraBold.ttf", "800"],
  ["Mona Sans Display", "MonaSansDisplay-Black.ttf", "900"],
];

let started = false;

export function loadFonts() {
  if (started || typeof document === "undefined") return;
  started = true;
  const handle = delayRender("Loading Mona Sans");
  Promise.all(
    FACES.map(([family, file, weight]) => {
      const face = new FontFace(family, `url(${staticFile(`fonts/${file}`)})`, { weight, style: "normal" });
      return face.load().then((f) => document.fonts.add(f));
    })
  )
    .then(() => continueRender(handle))
    .catch((err) => {
      console.error("Font loading failed", err);
      continueRender(handle);
    });
}
