"""Builds the Remotion timelines of a project from its storyboards, the TTS
manifests and the edit decisions.

  python build.py <project> [--lang fr en] [--sids S1 S2] [--quiet]

Writes build/timelines/<key>.<lang>.json (one per storyboard and language) and
syncs clips + fonts into public/.

Scene duration (frames, 30 fps):
  narration frames = ceil(narration seconds * 30) + 20 (tail, so the last word is never cut)
  clip scenes: footage = edit segments back to back.
    footage <= narration  -> scene = narration. If the hold would exceed 1 s, segments played faster than
                             x1 are slowed down (never below x1; "freeze" pauses keep their duration) so the
                             footage ends ~0.4 s before the scene; what remains is a held last frame
                             (>= 2.5 s: slow 7 % push-in).
    footage > narration   -> up to 1.5 s longer: scene = footage (the voice ends a little earlier);
                             beyond: playback rates are raised (max x2.5).
    "t" keyframes, highlights and masks are remapped to the same footage moment after any speed change.
    Opt out per scene in the edits: "no_relax": true, "no_push_in": true.
  data/text scenes: rows/bullets revealed when the narration reaches them; manual "reveal"
    seconds in the edits are rescaled by narration seconds / "ref_s" (narration at authoring time).
Without voice-over (project.json "voiceover": "without" | "both", or --voiceover): timeline
  build/timelines/<key>.<lang>.silent.json, no audio, file name suffixed (_sans-voice-over...):
  clip scenes: footage at its authored speed (no speed-up, no slow-down) + 1.2 s held, and at least the
    reading time of the on-screen text (1.5 s + 3 words/s), the end of the last highlight + 0.5 s and of
    the last camera move + 1 s, 4 s;
  data/text scenes: first row/bullet after the title (<= 2.5 s), each next one after the reading time of
    the previous one (>= 1.2 s); the scene ends 0.8 s after the last one is read;
  hook/outro: 1.5 s + 3.5 words/s (title, tagline; kicker and pills count half), between 4 and 8 s.
Edit lookup: edits/<SID>.json[scene "edit" or scene index], overridden scene by scene by edits/<SID>.<lang>.json
(takes recorded once per language, e.g. a desktop app whose conversation is in that language: desktop_take.py).
Clip scenes whose edit has "blind": true (automatic take of an app the agent must not look at) are flagged
"blind" in the timeline: qa.py skips them (no OCR, grey placeholders on the contact sheet), render.py --stills
refuses them, and the run ends "à valider" (the user checks the video). Clips named PENDING_* are skipped.
"""
import argparse
import math
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import FPS, SKILL, Project, count_frames, link_or_copy, load_json, save_json, silent_file, video_size  # noqa: E402

TAIL = 20
OVERLAP = 10
MAX_PAD = 45            # frames a clip may run past the narration before it is sped up
RELAX_MIN = 30          # hold (frames) above which sped-up segments are slowed down (never below x1)
HOLD_KEEP = 12          # frames of the final state kept on screen when segments are slowed down
PUSH_IN_MIN = 75        # holds at least this long get a slow push-in
PUSH_IN = 0.93
SRC_W, SRC_H = 1920, 1200
SKIP_KEYS = {"narration", "hint", "clip", "edit", "_note", "plan"}  # "plan": link to the coherence sheet (coherence.py)
READ_WPS = 3.0          # on-screen reading speed without voice-over (words per second)
SILENT_HOLD = 36        # frames held after the footage of a clip scene without voice-over
SILENT_MIN = 120        # shortest scene without voice-over
TEXT_KEYS = ("kicker", "title", "headline", "tagline", "caption", "footnote")


def words(*texts):
    return sum(len(re.findall(r"\w+", str(t or ""))) for t in texts)

_frames, _sizes = {}, {}


class Builder:
    def __init__(self, project, quiet=False):
        self.p = project
        self.quiet = quiet

    def log(self, *a):
        if not self.quiet:
            print(*a)

    def sync_fonts(self):
        src = os.path.join(SKILL, "engine", "public", "fonts")
        for f in os.listdir(src):
            link_or_copy(os.path.join(src, f), os.path.join(self.p.public, "fonts", f))

    def sync_clip(self, name):
        src = os.path.join(self.p.clips_dir, name)
        if not os.path.exists(src):
            raise SystemExit("missing clip " + src)
        dst = os.path.join(self.p.public, "clips", name)
        link_or_copy(src, dst)
        if dst not in _frames:
            _frames[dst] = count_frames(dst)
            _sizes[dst] = video_size(dst)
        return "clips/" + name, _frames[dst], _sizes[dst]

    # ---------- clip scenes ----------
    def plan(self, edit, main_src, main_total, main_size, k, sid, idx):
        segs, cursor = [], 0
        for spec in edit["segments"]:
            if isinstance(spec, dict):
                t = spec["freeze"]
                trim = int(round(t * FPS))
                n = max(1, int(round(spec["dur"] * FPS / max(k, 1.0))))  # authored pauses only shrink, never stretch
                seg_src, seg_total, _ = self.sync_clip(spec["clip"]) if spec.get("clip") else (main_src, main_total, main_size)
                if trim > seg_total - 1:
                    raise SystemExit(f"{sid} scene {idx}: freeze {spec} past the end of the clip")
                segs.append({"start": cursor, "len": n, "trimBefore": trim, "rate": 0.000001, "from": t, "to": t, "last": trim, "src": seg_src})
                cursor += n
                continue
            a, b, rate = spec[:3]
            seg_src, seg_total, seg_size = self.sync_clip(spec[3]) if len(spec) > 3 else (main_src, main_total, main_size)
            if seg_size != main_size:
                raise SystemExit(f"{sid} scene {idx}: chained clip {seg_src} is {seg_size}, main clip is {main_size}")
            if not (1.0 <= rate <= 2.5):
                raise SystemExit(f"{sid} scene {idx}: playback rate {rate} outside [1, 2.5]")
            rate = max(1.0, min(2.5, rate * k))
            trim = int(round(a * FPS))
            n = max(1, int(round((b - a) * FPS / rate)))
            last_src = trim + (n - 1) * rate
            if last_src > seg_total - 1:
                raise SystemExit(f"{sid} scene {idx}: segment {spec} goes past the end of the clip ({seg_total} frames)")
            segs.append({"start": cursor, "len": n, "trimBefore": trim, "rate": rate, "from": a, "to": b, "last": last_src, "src": seg_src})
            cursor += n
        return segs, cursor

    def build_clip(self, out, sc, edit, narr_frames, sid, idx):
        rel, total_src, size = self.sync_clip(sc["clip"])
        src_w, src_h = size
        out["src"] = rel
        if (src_w, src_h) != (SRC_W, SRC_H):
            out["srcW"], out["srcH"] = src_w, src_h
        segs0, natural = self.plan(edit, rel, total_src, size, 1.0, sid, idx)
        target = None
        if natural > narr_frames + MAX_PAD:
            target = narr_frames + MAX_PAD                      # footage too long: speed up (max x2.5)
        elif narr_frames - natural > RELAX_MIN and not edit.get("no_relax") and any(s["rate"] > 1.0001 for s in segs0):
            target = narr_frames - HOLD_KEEP                    # long hold: slow sped-up segments (never below x1)
        segs, cursor, k = segs0, natural, 1.0
        if target is not None:
            def frames_at(kk):
                return self.plan(edit, rel, total_src, size, kk, sid, idx)[1]
            lo, hi = 0.3, 3.0
            if frames_at(hi) > target:
                k = hi
            elif frames_at(lo) <= target:
                k = lo
            else:
                for _ in range(40):
                    mid = (lo + hi) / 2
                    if frames_at(mid) <= target:
                        hi = mid
                    else:
                        lo = mid
                k = hi
            segs, cursor = self.plan(edit, rel, total_src, size, k, sid, idx)
        dur = max(narr_frames, cursor)
        last = segs[-1]
        out["segments"] = [{k2: s[k2] for k2 in ("start", "len", "trimBefore", "rate", "src")} for s in segs]
        out["hold"] = {"start": cursor, "len": dur - cursor, "src": int(round(last["last"])), "clip": last["src"]}

        def remap(frame0):
            """Scene frame in the natural plan -> same footage moment in the final plan."""
            if frame0 >= natural:
                return cursor + (frame0 - natural)
            for j, s in enumerate(segs0):
                if s["start"] <= frame0 < s["start"] + s["len"]:
                    frac = (frame0 - s["start"]) / s["len"]
                    return int(round(segs[j]["start"] + frac * segs[j]["len"]))
            return frame0

        def to_frame(kf, key="st"):
            if "t" in kf and key == "st":
                return remap(int(round(kf["t"] * FPS)))
            st = kf[key]
            cands = [segs[kf["seg"]]] if "seg" in kf else [s for s in segs if s["from"] - 1e-6 <= st <= s["to"] + 1e-6]
            if not cands:
                raise SystemExit(f"{sid} scene {idx}: keyframe source time {st} not inside any segment")
            s = cands[0]
            if s["rate"] < 0.001:
                return s["start"]
            return int(round(s["start"] + (st - s["from"]) * FPS / s["rate"]))

        view = []
        for kf in edit.get("view", []):
            view.append({"f": to_frame(kf), "cx": kf.get("cx", src_w / 2), "cy": kf.get("cy", src_h / 2), "w": kf.get("w", src_w),
                         "ease": kf.get("ease", "inout")})
        view.sort(key=lambda v: v["f"])
        hold_len = dur - cursor
        if hold_len >= PUSH_IN_MIN and not edit.get("no_push_in") and not any(v["f"] > cursor for v in view):
            base = dict(view[-1]) if view else {"f": 0, "cx": src_w / 2, "cy": src_h / 2, "w": src_w, "ease": "inout"}
            view.append(dict(base, f=cursor))
            view.append(dict(base, f=dur, w=base["w"] * PUSH_IN, ease="linear"))
        out["view"] = view
        masks = []
        for m in edit.get("masks", []):
            mm = {k2: m[k2] for k2 in ("x", "y", "w", "h", "label", "bg") if k2 in m}
            if "t0" in m:
                mm["f0"] = remap(int(round(m["t0"] * FPS)))
            if "t1" in m:
                mm["f1"] = remap(int(round(m["t1"] * FPS)))
            masks.append(mm)
        out["masks"] = masks
        hls = []
        for h in edit.get("highlights", []):
            f0 = remap(int(round(h["t0"] * FPS))) if "t0" in h else to_frame({"st0": h["st0"], **({"seg": h["seg"]} if "seg" in h else {})}, "st0")
            f1 = remap(int(round(h["t1"] * FPS))) if "t1" in h else dur
            if f0 < dur:
                hls.append({"x": h["x"], "y": h["y"], "w": h["w"], "h": h["h"], "f0": f0, "f1": min(f1, dur)})
        out["highlights"] = hls
        return dur, {"footage_f": natural, "speed": round(k, 3), "hold_s": round(hold_len / FPS, 2),
                     "pad_s": round(max(0, cursor - narr_frames) / FPS, 2)}

    # ---------- data / text scenes ----------
    @staticmethod
    def _norm(s):
        s = unicodedata.normalize("NFKD", s.lower())
        return "".join(ch for ch in s if not unicodedata.combining(ch))

    STOP = {"avec", "dans", "pour", "les", "des", "une", "sur", "qui", "que", "par", "son", "ses", "leur", "leurs", "plus", "vous",
            "votre", "with", "that", "this", "your", "from", "they", "their", "para", "como", "pelo", "pela", "uma", "los", "las"}

    def reveal_times(self, items, narration, seconds, manual=None, ref_s=None):
        if manual:
            k = (seconds / ref_s) if ref_s else 1.0
            return [max(0, int(round(t * k * FPS))) for t in manual]
        text = self._norm(narration)
        n = max(1, len(text))
        pos, times = 0, []
        for item in items:
            cands = []
            if isinstance(item, dict):
                label = item.get("label", "")
                cands += [label.split(" · ")[0]] + [w for w in re.split(r"[\s·,:/()]+", label) if len(w) >= 4]
                cands += [item.get("value", "")]
            else:
                cands += [w for w in re.split(r"[\s·,:/()']+", item) if len(w) >= 4 and self._norm(w) not in self.STOP]
            found = None
            for cand in cands:
                c = self._norm(cand).strip()
                if len(c) < 3:
                    continue
                m = re.search(r"(?<![a-z0-9])" + re.escape(c), text[pos:])
                if m:
                    found = pos + m.start()
                    break
            prev = times[-1] if times else 0.6
            if found is not None:
                t = found / n * seconds - 0.25
                pos = found + 1
            else:
                t = prev + 1.4
            t = max(t, 0.8 if not times else prev + 0.45)
            times.append(t)
        return [int(round(t * FPS)) for t in times]

    # ---------- scenes without voice-over ----------
    def silent_scene(self, out, sc, edit, key, idx):
        """(frames, info) of a scene without narration; fills out like build_clip."""
        pause = int(round(float(sc.get("pause_after", 0)) * FPS))
        text_words = words(*(sc.get(k) for k in TEXT_KEYS), *(sc.get("pills") or []))
        kind = sc["type"]
        if kind == "clip":
            rel, total_src, size = self.sync_clip(sc["clip"])
            if not edit.get("segments"):
                edit = dict(edit, segments=[[0.0, round(min(total_src - 2, 10 * FPS) / FPS, 2), 1.0]])
                print(f"   ! {key} scene {idx}: no edit decision, start of the clip used")
            _, natural = self.plan(edit, rel, total_src, size, 1.0, key, idx)
            hl_end = 0
            for h in edit.get("highlights", []):
                if "t1" in h:
                    hl_end = max(hl_end, int(round(h["t1"] * FPS)))
                elif "t0" in h:
                    hl_end = max(hl_end, int(round(h["t0"] * FPS)) + FPS)
            for kf in edit.get("view", []):
                if "t" in kf:
                    hl_end = max(hl_end, int(round(kf["t"] * FPS)) + FPS // 2)
            target = max(natural + SILENT_HOLD, int(math.ceil((1.5 + text_words / READ_WPS) * FPS)), hl_end + 15, SILENT_MIN) + pause
            return self.build_clip(out, sc, dict(edit, no_relax=True), target, key, idx)
        if kind in ("data", "text"):
            items = (sc.get("rows") if kind == "data" else (sc.get("bullets") or sc.get("points"))) or []
            t = min(2.5, 0.6 + words(sc.get("kicker"), sc.get("title"), sc.get("headline")) / 5.0)
            reveal = []
            for it in items:
                reveal.append(int(round(t * FPS)))
                n = words(it.get("label"), it.get("value"), it.get("note")) if isinstance(it, dict) else words(it)
                t += max(1.2, n / READ_WPS + 0.3)
            t += words(sc.get("tagline"), sc.get("caption"), sc.get("footnote"), *(sc.get("pills") or [])) / READ_WPS + 0.8
            out["reveal"] = reveal
            return max(SILENT_MIN, int(math.ceil(t * FPS))) + pause, {"reveal_s": [round(f / FPS, 2) for f in reveal]}
        main = words(sc.get("title"), sc.get("headline"), sc.get("tagline"), sc.get("caption"), sc.get("footnote"))
        glance = words(sc.get("kicker"), *(sc.get("pills") or []))
        return int(round(min(8.0, max(4.0, 1.5 + (main + 0.5 * glance) / 3.5)) * FPS)) + pause, {}

    # ---------- one storyboard ----------
    def build(self, key, sb_path, lang, manifest, voiced=True):
        sb = load_json(sb_path)
        sid = sb.get("id") or key.split(".")[0]
        tts = {}
        if voiced:
            if key not in manifest:
                raise SystemExit(f"{lang}/{key}: no narration in the TTS manifest (run tts.py first)")
            tts = manifest[key]
        edits = dict(load_json(self.p.path("edits", sid + ".json"), {}))
        lang_edits = self.p.path("edits", f"{sid}.{lang}.json")
        if os.path.exists(lang_edits):
            edits.update(load_json(lang_edits))
        scenes, skipped, report = [], [], []
        for i, sc in enumerate(sb["scenes"]):
            if sc["type"] == "clip" and str(sc.get("clip", "")).startswith("PENDING_"):
                skipped.append({"index": i, "headline": sc.get("headline"), "clip": sc["clip"]})
                continue
            out = {k: v for k, v in sc.items() if k not in SKIP_KEYS}
            edit = edits.get(str(sc.get("edit", i))) or {}
            if sc["type"] == "clip" and edit.get("blind"):
                out["blind"] = True
            if not voiced:
                out.update({"index": i, "audio": None, "narration_s": 0})
                dur, info = self.silent_scene(out, sc, edit, key, i)
                out["duration"] = dur
                scenes.append(out)
                report.append((i, sc["type"], dur, 0.0, info, sc.get("headline") or sc.get("title")))
                continue
            narr = tts.get(str(i))
            if not narr:
                raise SystemExit(f"{lang}/{key} scene {i}: no narration audio")
            if narr["text"].strip() != (sc.get("narration") or "").strip():
                raise SystemExit(f"{lang}/{key} scene {i}: narration text changed, run tts.py again")
            narr_frames = int(math.ceil(narr["seconds"] * FPS)) + TAIL + int(round(float(sc.get("pause_after", 0)) * FPS))
            out.update({"index": i, "audio": narr["file"], "narration_s": narr["seconds"]})
            info, dur = {}, narr_frames
            if sc["type"] == "clip":
                if not edit.get("segments"):
                    _, total_src, _ = self.sync_clip(sc["clip"])
                    edit = dict(edit, segments=[[0.0, round(min(total_src - 2, narr_frames) / FPS, 2), 1.0]])
                    print(f"   ! {lang}/{key} scene {i}: no edit decision, start of the clip used")
                dur, info = self.build_clip(out, sc, edit, narr_frames, key, i)
            elif sc["type"] in ("data", "text"):
                items = sc.get("rows") if sc["type"] == "data" else (sc.get("bullets") or sc.get("points") or [])
                out["reveal"] = self.reveal_times(items or [], sc.get("narration", ""), narr["seconds"], edit.get("reveal"), edit.get("ref_s"))
                info = {"reveal_s": [round(f / FPS, 2) for f in out["reveal"]]}
            out["duration"] = dur
            scenes.append(out)
            report.append((i, sc["type"], dur, narr["seconds"], info, sc.get("headline") or sc.get("title")))
        total = sum(s["duration"] for s in scenes) - (len(scenes) - 1) * OVERLAP
        video = {"id": sid, "key": key, "lang": lang, "file": sb["file"] if voiced else silent_file(sb["file"], lang),
                 "title": sb.get("title", ""), "footer": sb.get("footer", ""), "voiceover": voiced,
                 "total": total, "skipped": skipped, "scenes": scenes}
        if any(s.get("blind") for s in scenes):
            video["blind"] = True
        self.log(f"{lang}/{key}{'' if voiced else ' (sans voice-over)'}  {video['file']}  {len(scenes)} scenes  {total} frames = {total / FPS:.2f} s")
        for i, t, dur, secs, info, label in report:
            extra = ""
            if "footage_f" in info:
                extra = f"  footage {info['footage_f']}f speed x{info['speed']} hold {info['hold_s']}s pad {info['pad_s']}s"
            elif "reveal_s" in info:
                extra = f"  reveal {info['reveal_s']}"
            self.log(f"   #{i} {t:5s} {dur:4d}f ({secs:6.2f}s narr){extra}  | {label}{'  [blind]' if scenes and any(s.get('index') == i and s.get('blind') for s in scenes) else ''}")
        for s in skipped:
            self.log(f"   #{s['index']} SKIPPED (pending footage {s['clip']}): {s['headline']}")
        path = self.p.path("build", "timelines", f"{key}.{lang}.json" if voiced else f"{key}.{lang}.silent.json")
        if not os.path.exists(path) or load_json(path) != video:  # unchanged timelines keep their date (render.py --resume)
            save_json(path, video)
        return path, video


def timeline_path(project, key, lang, voiced=True):
    return project.path("build", "timelines", f"{key}.{lang}.json" if voiced else f"{key}.{lang}.silent.json")


def run(project, langs=None, sids=None, quiet=False, voiceover=None):
    """voiceover: None = project.json setting, or "with" | "without" | "both"."""
    b = Builder(project, quiet)
    b.sync_fonts()
    out = []
    variants = project.voiced_variants(voiceover)
    for lang in langs or project.languages:
        manifest = load_json(project.path("build", "tts", lang, "manifest.json"), {}) if True in variants else {}
        for key, path in project.storyboards(lang, sids):
            for voiced in variants:
                out.append(b.build(key, path, lang, manifest, voiced))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--lang", nargs="*")
    ap.add_argument("--sids", nargs="*")
    ap.add_argument("--voiceover", choices=["with", "without", "both"], help="default: project.json voiceover (with)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    run(Project(a.project), a.lang, set(a.sids) if a.sids else None, a.quiet, a.voiceover)


if __name__ == "__main__":
    main()
