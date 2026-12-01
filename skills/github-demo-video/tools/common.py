"""Shared paths and helpers for the github-demo-video tools.

A *project* (one demo run) is a folder:
  project.json            config (languages, voices, slides, output_dir, forbidden OCR strings...)
  brief.json              the brief from the canvas (scenario, tier, environments...)
  status.json             progress, read by the GitHub demo studio canvas
  storyboards/<lang>/<SID>[.<variant>].json
  edits/<SID>.json        edit decisions, shared by every language (keys = scene index or scene "edit")
  clips/*.mp4             screen recordings (1920x1200 by default)
  tours/*.json            filming scripts (capture/tour.mjs)
  public/                 generated: clips/, tts/<lang>/, fonts/ (Remotion public dir)
  build/                  tts manifests, timelines, renders, qa, sheets, stills
  out/<lang>/*.mp4        final videos (copied to output_dir by render.py --publish); versions without
                          voice-over end with _sans-voice-over / _no-voice-over / _sin-voice-over / _sem-voice-over
"""
import datetime as _dt
import filecmp
import hashlib
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CACHE = os.environ.get("GITHUB_DEMO_ENGINE_HOME") or os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "github-demo-studio")
ENGINE_HOME = os.path.join(CACHE, "engine")  # shared install of the engine dependencies (tools/setup.ps1)
# Engine sources of *this* checkout, rendered with the shared node_modules: sessions working on different
# branches (worktrees) render at the same time without overwriting each other's sources.
ENGINE = os.path.join(CACHE, "engines", hashlib.sha1(os.path.normcase(os.path.realpath(SKILL)).encode("utf-8")).hexdigest()[:12])
DATA_ROOT = os.environ.get("GITHUB_DEMO_STUDIO_HOME") or os.path.join(os.path.expanduser("~"), ".copilot", "github-demo-studio")
RUNS = os.path.join(DATA_ROOT, "runs")
FPS = 30
DEFAULT_FORBIDDEN = [r"\bstaff\b", r"site\s*admin", r"ui\s*service", r"ink.?ognito", r"internal\s*only", r"stafftools",
                     r"devportal", r"hydra"]
VOICEOVER = ("with", "without", "both")
SILENT_SUFFIX = {"fr": "_sans-voice-over", "en": "_no-voice-over", "es": "_sin-voice-over", "pt": "_sem-voice-over"}


def norm_voiceover(value):
    """"with" | "without" | "both" (also accepts booleans and the canvas labels)."""
    if value is None or value is True:
        return "with"
    if value is False:
        return "without"
    v = str(value).strip().lower()
    v = {"avec": "with", "oui": "with", "yes": "with", "true": "with", "sans": "without", "non": "without", "no": "without",
         "false": "without", "les deux": "both", "deux": "both"}.get(v, v)
    if v not in VOICEOVER:
        raise SystemExit("voiceover must be one of %s (got %r)" % (", ".join(VOICEOVER), value))
    return v


def silent_file(name, lang):
    """Video file name of the version without voice-over: S1_FR.mp4 -> S1_FR_sans-voice-over.mp4."""
    base, ext = os.path.splitext(name)
    return base + SILENT_SUFFIX.get(lang.split("-")[0], "_no-voice-over") + (ext or ".mp4")

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load_json(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def now_iso():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def ffprobe_exe():
    p = os.path.join(ENGINE_HOME, "node_modules", "@remotion", "compositor-win32-x64-msvc", "ffprobe.exe")
    if os.path.exists(p):
        return p
    w = shutil.which("ffprobe")
    if w:
        return w
    raise SystemExit("ffprobe not found: run tools/setup.ps1")


def ffmpeg_exe():
    """Full ffmpeg build (rawvideo, volumedetect, filters): imageio-ffmpeg."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        w = shutil.which("ffmpeg")
        if w:
            return w
        raise SystemExit("ffmpeg not found: pip install imageio-ffmpeg")


def media_duration(path):
    out = subprocess.run([ffprobe_exe(), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def video_size(path):
    out = subprocess.run([ffprobe_exe(), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return int(s["width"]), int(s["height"])


def count_frames(path):
    out = subprocess.run([ffprobe_exe(), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return int(out.stdout.strip())


def sync_tree(src, dst, skip=("node_modules",)):
    """Copy src into dst when files differ (no deletion)."""
    changed = 0
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip]
        rel = os.path.relpath(root, src)
        out = os.path.join(dst, rel) if rel != "." else dst
        os.makedirs(out, exist_ok=True)
        for f in files:
            a, b = os.path.join(root, f), os.path.join(out, f)
            if not os.path.exists(b) or not filecmp.cmp(a, b, shallow=False):
                shutil.copy2(a, b)
                changed += 1
    return changed


def sync_engine():
    """Copies this checkout's engine sources to ENGINE and links ENGINE/node_modules to the shared install."""
    shared = os.path.join(ENGINE_HOME, "node_modules")
    if not os.path.isdir(shared):
        raise SystemExit("Engine not installed in %s: run tools/setup.ps1" % ENGINE_HOME)
    os.makedirs(ENGINE, exist_ok=True)
    link = os.path.join(ENGINE, "node_modules")
    if not os.path.exists(link):
        r = subprocess.run(["cmd", "/c", "mklink", "/J", link, shared], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("cannot link %s to %s: %s" % (link, shared, (r.stderr or r.stdout).strip()))
    mine, theirs = os.path.join(SKILL, "engine", "package.json"), os.path.join(ENGINE_HOME, "package.json")
    if os.path.exists(theirs) and not filecmp.cmp(mine, theirs, shallow=False):
        print("warning: engine/package.json of this checkout differs from the shared install (%s): "
              "dependencies may not match; run tools/setup.ps1 from this checkout if they changed" % ENGINE_HOME)
    return sync_tree(os.path.join(SKILL, "engine"), ENGINE)


def link_or_copy(src, dst):
    """Hard link when possible (same volume), else copy. Refreshes stale copies."""
    if os.path.exists(dst):
        s, d = os.stat(src), os.stat(dst)
        if s.st_size == d.st_size and (getattr(s, "st_ino", 0) == getattr(d, "st_ino", -1) or int(s.st_mtime) == int(d.st_mtime)):
            return False
        os.remove(dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return True


class Project:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        cfg_path = os.path.join(self.root, "project.json")
        if not os.path.exists(cfg_path):
            raise SystemExit("not a project folder (no project.json): " + self.root)
        self.cfg = load_json(cfg_path)
        self.id = self.cfg.get("id") or os.path.basename(self.root)

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    @property
    def clips_dir(self):
        d = self.cfg.get("clips_dir", "clips")
        return d if os.path.isabs(d) else self.path(d)

    @property
    def public(self):
        return self.path("public")

    @property
    def languages(self):
        return self.cfg.get("languages") or ["fr"]

    def storyboards(self, lang, sids=None, variants=None):
        """[(key, path)] where key = file stem (e.g. S1 or S1.noslides)."""
        d = self.path("storyboards", lang)
        if not os.path.isdir(d):
            return []
        out = []
        for f in sorted(os.listdir(d)):
            if not f.endswith(".json"):
                continue
            key = f[:-5]
            base, _, variant = key.partition(".")
            if sids and base not in sids and key not in sids:
                continue
            if variants is not None and (variant or "") not in variants:
                continue
            out.append((key, os.path.join(d, f)))
        return out

    def voice(self, lang, lexicon):
        return (self.cfg.get("voices") or {}).get(lang) or lexicon.lang(lang)["voice"]

    @property
    def voiceover(self):
        """project.json "voiceover": "with" (default), "without" or "both"."""
        return norm_voiceover(self.cfg.get("voiceover"))

    def voiced_variants(self, override=None):
        """[True] narrated, [False] without voice-over, [True, False] both."""
        v = norm_voiceover(override) if override else self.voiceover
        return {"with": [True], "without": [False], "both": [True, False]}[v]

    def locale(self, lang, lexicon):
        return (self.cfg.get("locales") or {}).get(lang) or lexicon.lang(lang)["locale"]

    def forbidden(self):
        return self.cfg.get("forbidden") or DEFAULT_FORBIDDEN

    def status(self, **fields):
        p = self.path("status.json")
        st = load_json(p, {}) if os.path.exists(p) else {}
        st.update(fields)
        st["updated"] = now_iso()
        save_json(p, st)
        return st


def sha(*parts):
    h = hashlib.sha1()
    for p in parts:
        h.update(str(p).encode("utf-8"))
        h.update(b"|")
    return h.hexdigest()[:10]
