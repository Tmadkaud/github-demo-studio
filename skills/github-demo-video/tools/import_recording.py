"""Imports a screen recording made by the user into the project's clips, ready for the edit.

Use it for what the agent cannot film itself and the automatic off-browser take (desktop_take.py,
references/hors-navigateur.md) cannot cover: menus, settings or the model picker of the GitHub Copilot app (no app
tool opens them), or a Clipchamp picker that does not respond. Computer Use refuses the app (built-in safety policy,
verified on 25/11 and 30/11/2026) and the PC locks after 15 min without activity (Intune). Those scenes are recorded
by the user while following a click-by-click run sheet ("tournage à deux", references/tournage.md), then imported here.

  python import_recording.py <projet> <recording.mp4> --name app_sessions.mp4
         [--start 2.5] [--end 48] [--crop x,y,w,h] [--max-width 2560] [--overwrite] [--no-ocr]

Output:
  clips/<name>        H.264, yuv420p, constant 30 fps, no sound (the recording's sound,
                      microphone or notifications, is dropped), at most --max-width pixels wide;
  build/sheets/       a time-stamped contact sheet of the whole clip (sheets.py);
  build/ocr/<name>.txt  OCR text of every second; forbidden strings (internal UI, code names,
                      project.json "forbidden") are listed with their time: cut them, or mask them
                      with capture/mask_ui.py before the edit. Exit code 2 when there are any.
Clips of any size work: build.py passes srcW/srcH to the engine; the view, mask and highlight
coordinates of the edits are pixels of this clip (read them on the contact sheet).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FPS, Project, count_frames, ffmpeg_exe, media_duration, video_size  # noqa: E402


def clip_name(name, src):
    base = name or os.path.splitext(os.path.basename(src))[0]
    base = re.sub(r"[^A-Za-z0-9_-]+", "_", os.path.splitext(base)[0]).strip("_") or "app_clip"
    return base + ".mp4"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("recording")
    ap.add_argument("--name", help="clip file name (default: from the recording)")
    ap.add_argument("--start", type=float, default=0.0, help="seconds to skip at the start")
    ap.add_argument("--end", type=float, help="end time in the recording (seconds)")
    ap.add_argument("--crop", help="x,y,w,h in recording pixels (e.g. the app window without the taskbar)")
    ap.add_argument("--max-width", type=int, default=2560)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--no-ocr", action="store_true")
    a = ap.parse_args()
    p = Project(a.project)
    src = os.path.abspath(a.recording)
    if not os.path.exists(src):
        raise SystemExit("recording not found: " + src)
    name = clip_name(a.name, src)
    dst = os.path.join(p.clips_dir, name)
    if os.path.exists(dst) and not a.overwrite:
        raise SystemExit(f"{dst} exists (use --overwrite)")
    w, h = video_size(src)
    filters = []
    if a.crop:
        try:
            x, y, cw, ch = [int(round(float(v))) for v in a.crop.split(",")]
        except ValueError:
            raise SystemExit("--crop must be x,y,w,h")
        if cw <= 0 or ch <= 0 or x < 0 or y < 0 or x + cw > w or y + ch > h:
            raise SystemExit(f"--crop {a.crop} is outside the recording ({w}x{h})")
        filters.append(f"crop={cw}:{ch}:{x}:{y}")
        w, h = cw, ch
    if w > a.max_width:
        h = int(round(h * a.max_width / w))
        w = a.max_width
    w, h = w // 2 * 2, h // 2 * 2
    filters += [f"scale={w}:{h}:flags=lanczos:out_range=tv", f"fps={FPS}", "format=yuv420p"]
    os.makedirs(p.clips_dir, exist_ok=True)
    tmp = dst + ".part.mp4"
    args = [ffmpeg_exe(), "-v", "error", "-y"]
    if a.start > 0:
        args += ["-ss", f"{a.start:.3f}"]
    args += ["-i", src]
    if a.end is not None:
        if a.end <= a.start:
            raise SystemExit("--end must be after --start")
        args += ["-t", f"{a.end - a.start:.3f}"]
    args += ["-vf", ",".join(filters), "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
             "-pix_fmt", "yuv420p", "-color_range", "tv", "-r", str(FPS), "-movflags", "+faststart", tmp]
    subprocess.run(args, check=True)
    os.replace(tmp, dst)
    dur, frames = media_duration(dst), count_frames(dst)
    print(f"clip: {dst}  {w}x{h}  {dur:.2f} s  {frames} frames  (source {os.path.basename(src)})")
    step = max(1.0, round(dur / 16 + 0.05, 1))
    rows = max(1, -(-min(16, int(dur / step) + 1) // 4))
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sheets.py"), p.root, "sheet", name,
                    "--step", str(step), "--rows", str(rows)], check=False)
    if a.no_ocr:
        return 0
    from ocr import scan
    report = p.path("build", "ocr", os.path.splitext(name)[0] + ".txt")
    hits = scan(dst, 1.0, p.forbidden(), out_txt=report)
    if hits:
        print(f"FORBIDDEN on screen ({len(hits)}), cut or mask before the edit (capture/mask_ui.py):")
        for hit in hits[:20]:
            print(f"   t={hit['t']:>6.2f}s  {hit['text']!r}  ({hit['pattern']})")
        return 2
    print(f"OCR: no forbidden string ({report})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
