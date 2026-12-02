"""Creates (or completes) a project folder from a brief.

  python new_project.py --brief <brief.json>
  python new_project.py --title "Agents en parallèle" --languages fr en --tier 3 --slides yes --envs bassoon

brief.json (written by the « Studio démos GitHub » canvas):
  {"id", "title", "scenario", "audience", "languages": ["fr","en"], "voices": {lang: voice},
   "slides": true, "voiceover": "with|without|both", "duration_tier": "1|3|5|15|30|30+",
   "environments": ["bassoon", ...], "environment_details": [...], "notes", "output_dir"}
  optional, read by coherence.py init: "key_message", "features", "proofs", "narrative_sources".
The project goes to ~/.copilot/github-demo-studio/runs/<id>/ (the brief's folder when it is already
there); videos are published to output_dir (default ~/Downloads/<date>/<id>/). Idempotent.
Prints the project path.
"""
import argparse
import datetime as dt
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RUNS, load_json, norm_voiceover, now_iso, save_json  # noqa: E402
from lexicon import Lexicon  # noqa: E402

TIERS = {"1": "1 min", "3": "3 min", "5": "5 min", "15": "15 min", "30": "30 min", "30+": "plus de 30 min"}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48] or "demo"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief")
    ap.add_argument("--title")
    ap.add_argument("--scenario", default="")
    ap.add_argument("--languages", nargs="*", default=["fr"])
    ap.add_argument("--tier", default="3")
    ap.add_argument("--slides", default="yes")
    ap.add_argument("--voiceover", default="with", choices=["with", "without", "both"])
    ap.add_argument("--envs", nargs="*", default=[])
    a = ap.parse_args()
    if a.brief:
        brief = load_json(a.brief)
    else:
        if not a.title:
            raise SystemExit("--brief or --title is required")
        brief = {"title": a.title, "scenario": a.scenario, "languages": a.languages, "duration_tier": a.tier,
                 "slides": a.slides.lower() in ("1", "yes", "oui", "true"), "voiceover": a.voiceover, "environments": a.envs}
    brief["voiceover"] = norm_voiceover(brief.get("voiceover"))
    today = dt.date.today().isoformat()
    brief.setdefault("id", f"{today}-{slug(brief['title'])}")
    brief.setdefault("created", now_iso())
    lex = Lexicon()
    for lang in brief["languages"]:
        lex.lang(lang)
    if str(brief.get("duration_tier")) not in TIERS:
        raise SystemExit("duration_tier must be one of " + ", ".join(TIERS))
    if a.brief and os.path.basename(os.path.dirname(os.path.abspath(a.brief))) == brief["id"]:
        root = os.path.dirname(os.path.abspath(a.brief))
    else:
        root = os.path.join(RUNS, brief["id"])
    for d in ["edits", "clips", "tours", "build", "out", "shots"] + [f"storyboards/{l}" for l in brief["languages"]]:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    out_dir = brief.get("output_dir") or os.path.join(os.path.expanduser("~"), "Downloads", today, brief["id"])
    cfg_path = os.path.join(root, "project.json")
    cfg = load_json(cfg_path, {}) if os.path.exists(cfg_path) else {}
    voices = {l: (brief.get("voices") or {}).get(l) or lex.lang(l)["voice"] for l in brief["languages"]}
    cfg.update({"id": brief["id"], "title": brief["title"], "languages": brief["languages"], "slides": bool(brief.get("slides", True)),
                "voiceover": brief["voiceover"], "duration_tier": str(brief["duration_tier"]), "voices": voices,
                "clips_dir": cfg.get("clips_dir", "clips"), "output_dir": out_dir, "environments": brief.get("environments", [])})
    if brief.get("locales"):
        cfg["locales"] = brief["locales"]
    save_json(cfg_path, cfg)
    save_json(os.path.join(root, "brief.json"), brief)
    st_path = os.path.join(root, "status.json")
    if not os.path.exists(st_path):
        save_json(st_path, {"phase": "cadrage", "message": "Projet créé", "progress": 0, "created": now_iso(), "updated": now_iso()})
    print(root)


if __name__ == "__main__":
    main()
