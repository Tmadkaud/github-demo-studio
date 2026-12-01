"""Updates the status of a project (read by the « Studio démos GitHub » canvas).

  python status.py <project> --phase tournage --message "Clip s1_trigger filmé" [--progress 0.4]
  python status.py <project> --show

Phases: cadrage, environnement, tournage, storyboard, narration, montage, rendu, contrôle, terminé, à vérifier, bloqué.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Project, load_json, now_iso, save_json  # noqa: E402


class _BriefOnly:
    """Project created by the canvas (brief.json + status.json) before new_project.py ran."""

    def __init__(self, root):
        self.root = os.path.abspath(root)

    def status(self, **fields):
        p = os.path.join(self.root, "status.json")
        st = load_json(p, {})
        st.update(fields)
        st["updated"] = now_iso()
        save_json(p, st)
        return st


def open_project(root):
    if os.path.exists(os.path.join(root, "project.json")):
        return Project(root)
    if os.path.exists(os.path.join(root, "brief.json")):
        return _BriefOnly(root)
    raise SystemExit("not a project folder (no project.json nor brief.json): " + root)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--phase")
    ap.add_argument("--message")
    ap.add_argument("--progress", type=float)
    ap.add_argument("--session", help="app session id or ghapp:// link of the producing session")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    p = open_project(a.project)
    if a.show:
        print(json.dumps(load_json(os.path.join(a.project, "status.json"), {}), ensure_ascii=False, indent=1))
        return
    fields = {k: v for k, v in (("phase", a.phase), ("message", a.message), ("progress", a.progress), ("session", a.session)) if v is not None}
    st = p.status(**fields)
    log = st.get("log", [])
    if a.message:
        log.append({"at": st["updated"], "phase": st.get("phase"), "message": a.message})
        st = p.status(log=log[-50:])
    print(json.dumps({k: st[k] for k in ("phase", "message", "progress", "updated") if k in st}, ensure_ascii=False))


if __name__ == "__main__":
    main()
