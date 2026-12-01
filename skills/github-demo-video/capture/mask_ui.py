"""Detects and paints over GitHub internal UI that CSS could not hide (e.g. the
"Staff" badge, the staff footer) in recorded clips. Last resort: hide it with
capture.mjs HIDE_CSS first and re-film when possible.

  python mask_ui.py <project> scan   <clip> [<clip> ...]   # -> build/mask_scan.json
  python mask_ui.py <project> mask   <clip> [<clip> ...]   # rewrites clips/<clip>.mp4, original kept in clips/_orig/
  python mask_ui.py <project> verify <clip> [<clip> ...]

<clip> = file name without .mp4. Templates: capture/templates/{staff,footer,ink}_tpl.png
(normalised cross-correlation with FFT; recordings are 1920x1200).
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
from common import ffmpeg_exe  # noqa: E402

FF = ffmpeg_exe()
GRAYW = np.array([0.299, 0.587, 0.114])


def load_tpl(name):
    return np.asarray(Image.open(os.path.join(HERE, "templates", name)).convert("L"), dtype=np.float64)


TPL = {"staff": (load_tpl("staff_tpl.png"), 0.72), "footer": (load_tpl("footer_tpl.png"), 0.72), "ink": (load_tpl("ink_tpl.png"), 0.72)}


def smooth(n):
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0:
                m //= p
        if m == 1:
            return n
        n += 1


def ncc_map(S, T):
    th, tw = T.shape
    Tz = T - T.mean()
    Tn = np.sqrt((Tz ** 2).sum()) + 1e-9
    H, W = S.shape
    if H < th or W < tw:
        return np.full((1, 1), -1.0)
    fh, fw = smooth(H + th), smooth(W + tw)
    F = np.fft.rfft2(S, (fh, fw)) * np.conj(np.fft.rfft2(Tz, (fh, fw)))
    num = np.fft.irfft2(F, (fh, fw))[:H - th + 1, :W - tw + 1]
    ii = np.pad(S, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    ii2 = np.pad(S * S, ((1, 0), (1, 0))).cumsum(0).cumsum(1)

    def box(I):
        return I[th:, tw:] - I[:-th, tw:] - I[th:, :-tw] + I[:-th, :-tw]
    n = th * tw
    s1, s2 = box(ii), box(ii2)
    var = np.maximum(s2 - s1 * s1 / n, 0)
    out = num / (np.sqrt(np.maximum(var, 1e-9)) * Tn)
    out[var < n * 9.0] = 0.0
    return np.clip(out, -1, 1)


def best(gray, T, x0=0):
    m = ncc_map(gray, T)
    y, x = np.unravel_index(np.argmax(m), m.shape)
    return float(m[y, x]), int(y), int(x + x0)


def frames(path, fps=None, scale=1):
    w, h = 1920 // scale, 1200 // scale
    args = [FF, "-v", "error", "-i", path]
    vf = []
    if fps:
        vf.append(f"fps={fps}")
    if scale != 1:
        vf.append(f"scale={w}:{h}")
    if vf:
        args += ["-vf", ",".join(vf)]
    args += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(args, stdout=subprocess.PIPE)
    while True:
        buf = p.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        yield np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
    p.wait()


def scan(project, clip, orig=True):
    path = os.path.join(project, "clips", "_orig", clip + ".mp4")
    if not orig or not os.path.exists(path):
        path = os.path.join(project, "clips", clip + ".mp4")
    T2 = {k: (np.asarray(Image.fromarray(t.astype(np.uint8)).resize((t.shape[1] // 2, t.shape[0] // 2)), dtype=np.float64), thr)
          for k, (t, thr) in TPL.items()}
    res = {k: [] for k in TPL}
    for i, fr in enumerate(frames(path, fps=2, scale=2)):
        g = fr.astype(np.float64) @ GRAYW
        for k, (t, thr) in T2.items():
            s, y, x = best(g, t)
            if s >= thr:
                res[k].append((i / 2, round(s, 2), x * 2, y * 2))
    return res


def ranges_of(hits):
    out = []
    for t in sorted(h[0] for h in hits):
        if out and t - out[-1][1] <= 1.0:
            out[-1][1] = t
        else:
            out.append([t, t])
    return out


def mask(project, clip, xs, rng):
    src = os.path.join(project, "clips", clip + ".mp4")
    bak = os.path.join(project, "clips", "_orig", clip + ".mp4")
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    if not os.path.exists(bak):
        shutil.copy2(src, bak)
    tmp = src + ".tmp.mp4"
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1200", "-r", "30", "-i", "-",
                            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    n = 0
    cnt = {k: 0 for k in xs}
    for idx, fr in enumerate(frames(bak)):
        t = idx / 30.0
        H = fr.shape[0]
        tops, boxes = [], []
        for k, x in xs.items():
            if not any(a - 1.0 <= t <= b + 1.0 for a, b in rng[k]):
                continue
            T, thr = TPL[k]
            if k != "staff":
                thr = max(thr, 0.85)
            x0, x1 = max(0, x - 24), min(1920 - T.shape[1], x + 24)
            g = (fr[:, x0:x1 + T.shape[1]].astype(np.float32) @ GRAYW.astype(np.float32)).astype(np.float64)
            cands = [(best(g, T), 0), (best(g, T[:T.shape[0] // 2]), 1)]
            if k == "staff":
                cands.append((best(g, T[T.shape[0] // 2:]), 2))
            hit = None
            for (s, y, bx), kind in cands:
                lim = thr if kind == 0 else (0.80 if k == "staff" else 0.88)
                if s >= lim:
                    yy = y - (T.shape[0] // 2 if kind == 2 else 0)
                    if hit is None or s > hit[0]:
                        hit = (s, yy, bx + x0)
            if not hit:
                continue
            _, by, bx = hit
            if k == "staff":
                boxes.append((by, bx))
            else:
                tops.append(max(0, by - (78 if k == "footer" else 10)))
            cnt[k] += 1
        if boxes or tops:
            fr = fr.copy()
            for by, bx in boxes:
                y0, y1 = max(0, by + 1), min(H, by + 37)
                if y1 > y0:
                    col = np.median(fr[y0:y1, max(0, bx - 14):bx - 6].reshape(-1, 3), axis=0).astype(np.uint8)
                    fr[y0:y1, bx:bx + 92] = col
            if tops:
                top = min(tops)
                col = np.median(fr[top:min(H, top + 6), 0:24].reshape(-1, 3), axis=0).astype(np.uint8)
                fr[top:H, :] = col
        enc.stdin.write(np.ascontiguousarray(fr).tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    os.replace(tmp, src)
    print(f"{clip}: {n} frames, masked {cnt}", flush=True)


def main():
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    project, mode, clips = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:]
    scan_path = os.path.join(project, "build", "mask_scan.json")
    if mode == "verify":
        for c in clips:
            r = scan(project, c, orig=False)
            print("VERIFY", c, {k: [h for h in v if k == "staff" or h[1] >= 0.85][:3] for k, v in r.items()})
    elif mode == "scan":
        out = json.load(open(scan_path)) if os.path.exists(scan_path) else {}
        for c in clips:
            r = scan(project, c)
            out[c] = r
            print(c, {k: (len(v), v[0] if v else None) for k, v in r.items()})
        os.makedirs(os.path.dirname(scan_path), exist_ok=True)
        json.dump(out, open(scan_path, "w"), indent=1)
    elif mode == "mask":
        sc = json.load(open(scan_path))
        for c in clips:
            xs, rng = {}, {}
            for k, hits in sc.get(c, {}).items():
                hits = [h for h in hits if k == "staff" or h[1] >= 0.85]
                if hits:
                    xs[k] = int(np.median([h[2] for h in hits]))
                    rng[k] = ranges_of(hits)
            if xs:
                mask(project, c, xs, rng)
            else:
                print(c, ": nothing to mask")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
