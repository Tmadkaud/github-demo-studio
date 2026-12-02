"""Azure Speech narration for every storyboard scene, per language, with the
technical lexicon (fr/es/pt: native voice all along the sentence, say_<lang>
respellings of the terms it mispronounces; en: "say" spoken forms).

  python tts.py <project> [--lang fr en] [--sids S1 S2] [--workers 4]

Not needed for versions without voice-over (render.py --voiceover without).
Writes public/tts/<lang>/<key>_<NN>_<hash>.mp3, build/tts/<lang>/manifest.json
({key: {scene_index: {file, seconds, text, voice, ssml}}}) and, for review,
build/tts/<lang>/<key>.ssml.txt. Cached by hash(voice + SSML): only changed
scenes are synthesized again. Durations come from ffprobe.
Auth: Azure AD token from `az account get-access-token` (Cognitive Services scope).
Endpoint: $env:AZURE_SPEECH_ENDPOINT, project.json "speech_endpoint", or the Studio settings
(settings.json, Réglages tab of the canvas). Without one, only versions without voice-over can be rendered.
"""
import argparse
import concurrent.futures as cf
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATA_ROOT, Project, load_json, media_duration, save_json, sha  # noqa: E402
from lexicon import Lexicon  # noqa: E402



def configured_endpoint():
    """AZURE_SPEECH_ENDPOINT, else the Azure Speech endpoint of the Studio settings (canvas, Réglages tab)."""
    try:
        saved = load_json(os.path.join(DATA_ROOT, "settings.json"), {}).get("speech_endpoint")
    except (OSError, ValueError, AttributeError):
        saved = ""
    return (os.environ.get("AZURE_SPEECH_ENDPOINT") or saved or "").rstrip("/")


DEFAULT_ENDPOINT = configured_endpoint()


def require_endpoint(ep):
    if not ep:
        raise SystemExit("No Azure Speech endpoint: set it in the Studio canvas (Réglages tab) or in AZURE_SPEECH_ENDPOINT, "
                         "or render the version without voice-over (render.py --voiceover without).")
    return ep.rstrip("/")

_tok = {"v": None, "at": 0.0}
_lock = threading.Lock()


def token(force=False):
    with _lock:
        if force or not _tok["v"] or time.time() - _tok["at"] > 40 * 60:
            out = subprocess.run("az account get-access-token --scope https://cognitiveservices.azure.com/.default "
                                 "--query accessToken -o tsv", shell=True, capture_output=True, text=True)
            if out.returncode or not out.stdout.strip():
                raise SystemExit("Azure token unavailable (run `az login`): " + out.stderr.strip()[:300])
            _tok["v"], _tok["at"] = out.stdout.strip(), time.time()
        return _tok["v"]


def endpoint(project):
    return require_endpoint(os.environ.get("AZURE_SPEECH_ENDPOINT") or project.cfg.get("speech_endpoint") or DEFAULT_ENDPOINT)


def synth(ep, ssml, out_path, fmt="audio-24khz-160kbitrate-mono-mp3"):
    body = ssml.encode("utf-8")
    last = None
    for attempt in range(6):
        req = urllib.request.Request(ep + "/tts/cognitiveservices/v1", data=body, method="POST", headers={
            "Authorization": "Bearer " + token(force=attempt > 0 and isinstance(last, urllib.error.HTTPError) and last.code == 401),
            "Content-Type": "application/ssml+xml; charset=utf-8",
            "X-Microsoft-OutputFormat": fmt,
            "User-Agent": "github-demo-video",
        })
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if len(data) < 4000:
                raise RuntimeError("suspiciously small audio (%d bytes)" % len(data))
            tmp = out_path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, out_path)
            return
        except urllib.error.HTTPError as e:
            last = e
            detail = e.read()[:300]
            if e.code == 400:
                raise SystemExit("TTS 400 (invalid SSML?) for %s: %s\n%s" % (out_path, detail, ssml))
            print("  retry %d after HTTP %s %s" % (attempt + 1, e.code, detail), flush=True)
        except (urllib.error.URLError, RuntimeError, TimeoutError) as e:
            last = e
            print("  retry %d after error: %s" % (attempt + 1, e), flush=True)
        time.sleep(3 * (attempt + 1))
    raise SystemExit("TTS failed for " + out_path)


def run(project, langs=None, sids=None, workers=4, quiet=False):
    lex = Lexicon()
    ep = endpoint(project)
    for lang in langs or project.languages:
        voice = project.voice(lang, lex)
        locale = project.locale(lang, lex)
        out_dir = project.path("public", "tts", lang)
        man_path = project.path("build", "tts", lang, "manifest.json")
        os.makedirs(out_dir, exist_ok=True)
        manifest = load_json(man_path, {})
        for key, sb_path in project.storyboards(lang, sids):
            sb = load_json(sb_path)
            jobs, entry, review = [], {}, []
            for i, sc in enumerate(sb["scenes"]):
                text = (sc.get("narration") or "").strip()
                if not text:
                    continue
                ssml = lex.ssml(text, lang, voice=voice, locale=locale)
                h = sha(voice, ssml)
                name = "%s_%02d_%s.mp3" % (key, i, h)
                path = os.path.join(out_dir, name)
                review.append("#%d\n%s\n" % (i, ssml))
                entry[str(i)] = {"file": "tts/%s/%s" % (lang, name), "text": text, "voice": voice, "ssml": h}
                if not os.path.exists(path) or os.path.getsize(path) < 4000:
                    jobs.append((i, ssml, path))
            if jobs:
                print("%s/%s: synthesizing %d scene(s) with %s" % (lang, key, len(jobs), voice), flush=True)
                with cf.ThreadPoolExecutor(max_workers=workers) as ex:
                    list(ex.map(lambda j: synth(ep, j[1], j[2]), jobs))
            for i, e in entry.items():
                e["seconds"] = round(media_duration(os.path.join(project.public, e["file"])), 3)
                if not quiet:
                    print("  %s/%s scene %s: %6.2f s  %s" % (lang, key, i, e["seconds"], os.path.basename(e["file"])))
            manifest[key] = entry
            save_json(man_path, manifest)
            with open(project.path("build", "tts", lang, key + ".ssml.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(review))
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--lang", nargs="*")
    ap.add_argument("--sids", nargs="*")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    run(Project(a.project), a.lang, set(a.sids) if a.sids else None, a.workers)


if __name__ == "__main__":
    main()
