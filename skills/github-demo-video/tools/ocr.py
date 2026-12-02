"""Frames and OCR (Windows.Media.Ocr through winocr).

  python ocr.py <video.mp4> [--step 1] [--start S] [--end E] [--forbid REGEX ...] [--out file.txt]

Prints the frames that contain a forbidden string (internal GitHub UI, code names...).
Used by qa.py on every rendered video.
"""
import argparse
import os
import re
import subprocess
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DEFAULT_FORBIDDEN, FPS, ffmpeg_exe, video_size  # noqa: E402


def iter_frames(path, step=1.0, start=0.0, end=None, scale=1.0):
    """Yield (t_seconds, PIL.Image) every `step` seconds (rawvideo pipe, full ffmpeg build)."""
    w, h = video_size(path)
    W, H = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
    args = [ffmpeg_exe(), "-v", "error"]
    if start > 0:
        args += ["-ss", f"{start:.3f}"]
    args += ["-i", path]
    if end is not None:
        args += ["-t", f"{end - start:.3f}"]
    args += ["-vf", f"fps=1/{step},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(args, stdout=subprocess.PIPE)
    n = 0
    size = W * H * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield start + n * step, Image.fromarray(np.frombuffer(buf, np.uint8).reshape(H, W, 3))
        n += 1
    p.wait()


def ocr_image(img, up=1.0, lang="en-US"):
    import winocr
    if up != 1.0:
        img = img.resize((int(img.width * up), int(img.height * up)), Image.LANCZOS)
    r = winocr.recognize_pil_sync(img, lang)
    return [line["text"] for line in r["lines"]]


def scan(path, step=1.0, forbidden=None, start=0.0, end=None, out_txt=None, exclude=None):
    """exclude: [(t0, t1)] seconds not read at all (scenes of an app the agent must not look at)."""
    pats = [re.compile(p, re.I) for p in (forbidden or DEFAULT_FORBIDDEN)]
    hits, lines_out = [], []
    for t, img in iter_frames(path, step, start, end):
        if exclude and any(a <= t <= b for a, b in exclude):
            lines_out.append(f"=== t={t:.2f}s (not read: blind scene)")
            continue
        lines = ocr_image(img)
        lines_out.append(f"=== t={t:.2f}s")
        lines_out += lines
        for text in lines:
            for p in pats:
                if p.search(text):
                    hits.append({"t": round(t, 2), "pattern": p.pattern, "text": text})
    if out_txt:
        os.makedirs(os.path.dirname(out_txt), exist_ok=True)
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write("\n".join(lines_out))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--step", type=float, default=1.0)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--forbid", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args()
    if os.path.exists(a.video + ".blind.json"):
        raise SystemExit(f"{os.path.basename(a.video)} is a blind take (automatic recording of an app Computer Use refuses): "
                         "the agent does not read it; the user checks the video")
    hits = scan(a.video, a.step, a.forbid, a.start, a.end, a.out)
    if hits:
        print("FORBIDDEN strings in %s:" % os.path.basename(a.video))
        for h in hits:
            print("  t=%6.2fs  /%s/  %r" % (h["t"], h["pattern"], h["text"]))
        sys.exit(1)
    print("%s: no forbidden strings" % os.path.basename(a.video))


if __name__ == "__main__":
    main()
