"""Storyboard variants.

  python variants.py noslides <project> [--lang fr en] [--sids S1 S2]

noslides: writes storyboards/<lang>/<SID>.noslides.json from <SID>.json: title
slides (hook, text, data, outro) are removed and their narration is carried by
the neighbouring clip scene (hook -> next clip, text/data -> previous clip,
outro -> last clip). Clip scenes keep their edit decisions ("edit": original
index). Read the result: when a merged narration is much longer than its
footage, film more footage or rewrite the narration (build.py slows sped-up
segments and adds a slow push-in on long holds, but a 15 s freeze stays a freeze).
"""
import argparse
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Project, load_json, save_json  # noqa: E402

SLIDES = {"hook", "text", "data", "outro"}
SUFFIX = {"fr": "_sans-slides", "en": "_no-slides", "es": "_sin-diapositivas", "pt": "_sem-slides"}


def noslides(sb, lang):
    scenes = sb["scenes"]
    clips = [i for i, s in enumerate(scenes) if s["type"] == "clip"]
    if not clips:
        raise SystemExit(f"{sb.get('id')}: no clip scene, a no-slides version is impossible")
    before, after = {i: [] for i in clips}, {i: [] for i in clips}
    for i, s in enumerate(scenes):
        if s["type"] not in SLIDES or not (s.get("narration") or "").strip():
            continue
        prev = [c for c in clips if c < i]
        nxt = [c for c in clips if c > i]
        if s["type"] == "hook" or not prev:
            before[nxt[0]].append(s["narration"].strip())
        elif s["type"] == "outro" or not nxt:
            after[clips[-1]].append(s["narration"].strip())
        else:
            after[prev[-1]].append(s["narration"].strip())
    out = copy.deepcopy(sb)
    out["variant"] = "noslides"
    root, ext = os.path.splitext(sb["file"])
    out["file"] = root + SUFFIX.get(lang, "_noslides") + ext
    new_scenes = []
    for i in clips:
        sc = copy.deepcopy(scenes[i])
        sc["edit"] = str(sc.get("edit", i))
        sc["narration"] = " ".join(before[i] + [sc.get("narration", "").strip()] + after[i]).strip()
        new_scenes.append(sc)
    out["scenes"] = new_scenes
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["noslides"])
    ap.add_argument("project")
    ap.add_argument("--lang", nargs="*")
    ap.add_argument("--sids", nargs="*")
    a = ap.parse_args()
    p = Project(a.project)
    for lang in a.lang or p.languages:
        for key, path in p.storyboards(lang, set(a.sids) if a.sids else None, variants={""}):
            sb = load_json(path)
            out = noslides(sb, lang)
            dst = os.path.join(os.path.dirname(path), key + ".noslides.json")
            save_json(dst, out)
            print(f"{lang}/{key}: {len(sb['scenes'])} -> {len(out['scenes'])} scenes  -> {os.path.basename(dst)} ({out['file']})")


if __name__ == "__main__":
    main()
