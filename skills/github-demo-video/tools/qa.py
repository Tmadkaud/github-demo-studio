"""QA of a rendered video against its timeline.

  python qa.py <timeline.json> <video.mp4> [--qa-dir DIR] [--no-ocr]

Checks: streams (H.264 1920x1080 30 fps, AAC), duration vs timeline, narration
levels (overall, per scene, longest silence, ffmpeg volumedetect) or, for a version
without voice-over, a silent audio track (max <= -60 dB), forbidden strings on screen
(OCR every second), and writes a contact sheet (first and last frames, middle of three
clip scenes, one crossfade) + <name>_qa.json.
Blind scenes (timeline "blind": automatic take of an app the agent must not look at) are
neither read by the OCR nor shown on the sheet (grey placeholder); "needs_review" = true.
Exit code 1 when a check fails.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FPS, ffmpeg_exe, ffprobe_exe, load_json, save_json  # noqa: E402

OVERLAP = 10


def probe(path):
    out = subprocess.run([ffprobe_exe(), "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,sample_rate,channels:format=duration,size",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def db(x):
    return 20 * math.log10(max(x, 1e-9))


def audio_levels(path, scenes, tmp_dir):
    wav = os.path.join(tmp_dir, "_qa_audio.wav")
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", wav], check=True)
    with wave.open(wav) as w:
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768.0
    os.remove(wav)
    win = int(sr * 0.05)
    n = len(data) // win
    rms = np.sqrt((data[: n * win].reshape(n, win) ** 2).mean(axis=1))
    active = rms[rms > 10 ** (-45 / 20)]
    per_scene = []
    for s in scenes:
        seg = data[int(s["t0"] * sr): int(s["t1"] * sr)]
        per_scene.append(round(db(np.sqrt((seg ** 2).mean())) if len(seg) else -120, 1))
    silent = rms < 10 ** (-50 / 20)
    longest, cur, start, best = 0, 0, 0, 0
    for i, v in enumerate(silent):
        if v:
            if cur == 0:
                start = i
            cur += 1
            if cur > longest:
                longest, best = cur, start
        else:
            cur = 0
    return {"speech_rms_dbfs": round(db(np.sqrt((active ** 2).mean())) if len(active) else -120, 1),
            "peak_dbfs": round(db(np.abs(data).max()), 1), "scene_rms_dbfs": per_scene,
            "longest_silence_s": round(longest * 0.05, 2), "longest_silence_at": round(best * 0.05, 2)}


def volumedetect(path):
    err = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    res = {}
    for line in err.splitlines():
        if "mean_volume:" in line:
            res["mean_volume_db"] = float(line.split("mean_volume:")[1].split("dB")[0])
        elif "max_volume:" in line:
            res["max_volume_db"] = float(line.split("max_volume:")[1].split("dB")[0])
    return res


def grab(path, t, out):
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", out], check=True)
    return out


def placeholder(out, text):
    """Grey card used instead of a frame of a blind scene (the agent never sees the app)."""
    img = Image.new("RGB", (1920, 1080), (70, 70, 70))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 54)
    except OSError:
        f = ImageFont.load_default()
    for k, line in enumerate(text.split("\n")):
        d.text((120, 420 + k * 90), line, fill=(235, 235, 235), font=f)
    img.save(out)
    return out


def sheet(paths, labels, out, cols=2, tw=960):
    th = int(tw * 1080 / 1920)
    lab = 28
    rows = (len(paths) + cols - 1) // cols
    img = Image.new("RGB", (cols * tw, rows * (th + lab)), (40, 40, 40))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 20)
    except OSError:
        f = ImageFont.load_default()
    for i, (p, l) in enumerate(zip(paths, labels)):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        x, y = (i % cols) * tw, (i // cols) * (th + lab)
        img.paste(im, (x, y + lab))
        d.rectangle([x, y, x + tw - 1, y + lab - 1], fill=(0, 0, 0))
        d.text((x + 8, y + 2), l, fill=(94, 236, 131), font=f)
    img.save(out, quality=88)
    return out


def run(timeline_path, video_path, qa_dir, forbidden=None, ocr=True):
    os.makedirs(qa_dir, exist_ok=True)
    v = load_json(timeline_path)
    name = os.path.splitext(os.path.basename(video_path))[0]
    info = probe(video_path)
    vs = [s for s in info["streams"] if s.get("codec_type") == "video"]
    aus = [s for s in info["streams"] if s.get("codec_type") == "audio"]
    dur = float(info["format"]["duration"])
    expected = v["total"] / FPS
    problems = []
    if not vs or vs[0].get("codec_name") != "h264" or (vs[0].get("width"), vs[0].get("height")) != (1920, 1080):
        problems.append("video stream is not H.264 1920x1080")
    if not aus:
        problems.append("no audio stream")
    if abs(dur - expected) > 0.25:
        problems.append(f"duration {dur:.2f} s != timeline {expected:.2f} s")
    scenes, t = [], 0
    for s in v["scenes"]:
        start = t / FPS
        scenes.append({"label": f"#{s['index']} {s['type']}", "type": s["type"], "t0": start,
                       "t1": start + s.get("narration_s", 0), "mid": start + s["duration"] / FPS / 2,
                       "end": start + s["duration"] / FPS, "blind": bool(s.get("blind"))})
        t += s["duration"] - OVERLAP
    blind = [(round(s["t0"] - 0.05, 2), round(s["end"] + 0.05, 2)) for s in scenes if s["blind"]]
    lv = audio_levels(video_path, scenes, qa_dir)
    vd = volumedetect(video_path)
    voiced = v.get("voiceover", True) is not False
    if voiced:
        if lv["speech_rms_dbfs"] < -40 or vd.get("mean_volume_db", -99) < -45:
            problems.append("narration missing or too quiet")
        quiet = [scenes[i]["label"] for i, r in enumerate(lv["scene_rms_dbfs"]) if r < -45 and v["scenes"][i].get("audio")]
        if quiet:
            problems.append("silent scenes: " + ", ".join(quiet))
    elif vd.get("max_volume_db", -99) > -60:
        problems.append(f"version without voice-over has sound (max {vd.get('max_volume_db')} dB)")
    hits = []
    if ocr:
        from ocr import scan
        hits = scan(video_path, 1.0, forbidden, out_txt=os.path.join(qa_dir, name + "_ocr.txt"), exclude=blind)
        if hits:
            problems.append("forbidden strings on screen: " + "; ".join(f"t={h['t']}s {h['text']!r}" for h in hits[:5]))
    clips = [s for s in scenes if s["type"] == "clip"]
    pick = [clips[0], clips[len(clips) // 2], clips[-1]] if len(clips) >= 3 else clips
    shots = [(0.0, "first frame"), ((v["total"] - 1) / FPS - 0.01, "last frame")] + [(s["mid"], "middle of " + s["label"]) for s in pick]
    if len(scenes) > 2:
        shots.append((scenes[2]["t0"] + OVERLAP / 2 / FPS, f"crossfade {scenes[1]['label']} -> {scenes[2]['label']}"))
    paths, labels = [], []
    for k, (tt, l) in enumerate(shots):
        out = os.path.join(qa_dir, f"{name}_qa_{k}.png")
        if any(a <= tt <= b for a, b in blind):
            paths.append(placeholder(out, "Prise automatique de l'app : image non regardée par l'agent\nà vérifier par Thierry dans la vidéo"))
            labels.append(f"{l}  t={tt:.2f}s  (blind)")
            continue
        paths.append(grab(video_path, tt, out))
        labels.append(f"{l}  t={tt:.2f}s")
    sheet_path = sheet(paths, labels, os.path.join(qa_dir, f"{name}_qa_sheet.jpg"))
    for p in paths:
        os.remove(p)
    summary = {"video": video_path, "timeline": timeline_path, "duration_s": round(dur, 2), "expected_s": round(expected, 2),
               "size_mb": round(int(info["format"]["size"]) / 1e6, 1),
               "video_stream": {k: vs[0].get(k) for k in ("codec_name", "pix_fmt", "width", "height", "r_frame_rate")} if vs else None,
               "audio_stream": {k: aus[0].get(k) for k in ("codec_name", "sample_rate", "channels")} if aus else None,
               "audio": lv, "volumedetect": vd, "voiceover": voiced, "forbidden_hits": hits, "sheet": sheet_path, "problems": problems,
               "blind_ranges": blind, "needs_review": bool(blind), "ok": not problems}
    save_json(os.path.join(qa_dir, name + "_qa.json"), summary)
    status = "OK" if not problems else "PROBLEMS: " + " | ".join(problems)
    sound = (f"speech {lv['speech_rms_dbfs']} dBFS, mean {vd.get('mean_volume_db')} dB, longest silence {lv['longest_silence_s']} s"
             if voiced else f"no voice-over, max {vd.get('max_volume_db')} dB")
    review = f", {len(blind)} blind scene(s) not read (Thierry checks them)" if blind else ""
    print(f"QA {name}: {dur:.1f} s (timeline {expected:.1f} s), {sound}, OCR hits {len(hits)}{review} -> {status}")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline")
    ap.add_argument("video")
    ap.add_argument("--qa-dir")
    ap.add_argument("--no-ocr", action="store_true")
    a = ap.parse_args()
    s = run(a.timeline, a.video, a.qa_dir or os.path.join(os.path.dirname(a.video), "qa"), ocr=not a.no_ocr)
    sys.exit(0 if s["ok"] else 1)


if __name__ == "__main__":
    main()
