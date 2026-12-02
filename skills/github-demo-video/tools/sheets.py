"""Contact sheets and frames to choose cut points (time-stamped thumbnails).

  python sheets.py <project> sheet <clip.mp4> [--start 0] [--end E] [--step 1.0] [--cols 4] [--rows 4] [--tw 480]
  python sheets.py <project> frame <clip.mp4> T1 [T2 ...]      # full-resolution PNGs (seconds)

Output: build/sheets/<clip>_<start>-<end>_<n>.jpg, build/frames/<clip>_<t>.png.
The time stamp printed on each thumbnail is the source time in the clip.
Prefer sheets to single frames: one image shows 16 moments.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Project, ffmpeg_exe, media_duration  # noqa: E402

FONT = r"C\\:/Windows/Fonts/segoeuib.ttf"  # unquoted, colon escaped twice (ffmpeg filter syntax)


def refuse_blind(path):
    if os.path.exists(path + ".blind.json"):
        raise SystemExit(f"{os.path.basename(path)} is a blind take (automatic recording of an app Computer Use refuses): "
                         "no sheet or frame for the agent; the edit comes from desktop_take.py cut, the user checks the video")


def sheet(p, a):
    path = a.clip if os.path.isabs(a.clip) else os.path.join(p.clips_dir, a.clip)
    refuse_blind(path)
    end = a.end if a.end is not None else media_duration(path)
    per = a.cols * a.rows
    span = per * a.step
    base = os.path.splitext(os.path.basename(path))[0]
    out_dir = p.path("build", "sheets")
    os.makedirs(out_dir, exist_ok=True)
    t, n = a.start, 1
    while t < end - 1e-3:
        out = os.path.join(out_dir, f"{base}_{a.start:g}-{end:g}_{n:02d}.jpg")
        vf = (f"fps=1/{a.step},scale={a.tw}:-1,drawtext=fontfile={FONT}:text='%{{pts\\:hms}}':x=6:y=6:fontsize=20:"
              f"fontcolor=lime:box=1:boxcolor=black@0.7,tile={a.cols}x{a.rows}")
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-ss", f"{t:.3f}", "-to", f"{min(end, t + span):.3f}", "-copyts", "-i", path,
                        "-vf", vf, "-frames:v", "1", out], check=True)
        print(out)
        t += span
        n += 1


def frame(p, a):
    path = a.clip if os.path.isabs(a.clip) else os.path.join(p.clips_dir, a.clip)
    refuse_blind(path)
    base = os.path.splitext(os.path.basename(path))[0]
    out_dir = p.path("build", "frames")
    os.makedirs(out_dir, exist_ok=True)
    for t in a.times:
        out = os.path.join(out_dir, f"{base}_{float(t):07.2f}.png")
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-ss", str(t), "-i", path, "-frames:v", "1", out], check=True)
        print(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet")
    s.add_argument("clip")
    s.add_argument("--start", type=float, default=0.0)
    s.add_argument("--end", type=float)
    s.add_argument("--step", type=float, default=1.0)
    s.add_argument("--cols", type=int, default=4)
    s.add_argument("--rows", type=int, default=4)
    s.add_argument("--tw", type=int, default=480)
    f = sub.add_parser("frame")
    f.add_argument("clip")
    f.add_argument("times", nargs="+")
    a = ap.parse_args()
    p = Project(a.project)
    (sheet if a.cmd == "sheet" else frame)(p, a)


if __name__ == "__main__":
    main()
