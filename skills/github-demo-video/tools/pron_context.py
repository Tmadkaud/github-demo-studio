"""In-context check of how technical terms are read (fr/es/pt narration, native voice).

pron_tune.py tests a term in one short neutral sentence. In real narration, a respelling can turn
into words of the language (fr: « poule ri-kouest » heard « poule request », « l'ichiou » heard
« les chiots ») and a plain reading can be understood thanks to the context. This tool voices
each candidate reading of a term inside every narration of the project that contains it (the
other terms keep their lexicon reading), then:
  - understood: share of the occurrences of the term (and of the terms built on it, e.g. GitHub in
    « GitHub Copilot app ») that the speech recognizer of the language writes back;
  - fluency: Azure pronunciation assessment of the whole scene (reference = narration text).

  python pron_context.py --project <projet> --lang fr [--terms "pull request" issue]
         [--tune tune.json ...] [--extra "pull request=poul-ri-kouest,pool ri-kouest"]
         [--apply skill|user] [--out result.json]

Candidates: as written, the lexicon reading (say_<lang>), the --tune readings (pron_tune --out
files: recognized ones and the 2 best English scores) and --extra. Default terms: every term of
the narrations with a say_<lang>.
Choice: most occurrences understood; on a tie, the best English closeness (--tune, isolated
term), the current lexicon reading being kept when it is within 2 points; a reading whose mean
fluency is more than 3 points below the written form's is left out.
--from <result.json> recomputes the choice (and --apply) from an earlier --out file, without synthesis.
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json, save_json  # noqa: E402
from lexicon import LEXICON, USER_LEXICON, Lexicon, _squash  # noqa: E402
from pron_tune import STT_LOCALE, assess, norm, recognize, synth  # noqa: E402
from tts import DEFAULT_ENDPOINT, require_endpoint  # noqa: E402

FLUENCY_DROP = 3.0


def loose(s):
    s = norm(s)
    return s[:-1] if s.endswith("s") else s


def word_rx(term):
    return re.compile(r"(?<![\w-])" + re.escape(term) + r"(?:e?s)?(?![\w-])", re.I)


def tune_scores(paths, lang):
    """{term: {alias or None: {"en", "recognized"}}} averaged over pron_tune --out files."""
    acc = {}
    for p in paths or []:
        d = load_json(p)
        if d.get("lang") != lang:
            continue
        for r in d["report"]:
            for v in r["variants"]:
                acc.setdefault(r["term"], {}).setdefault(v["alias"], []).append(v)
    out = {}
    for t, by in acc.items():
        out[t] = {}
        for alias, vs in by.items():
            ens = [v["en"] for v in vs if isinstance(v.get("en"), (int, float))]
            out[t][alias] = {"en": round(statistics.mean(ens), 1) if ens else None,
                             "recognized": 2 * sum(1 for v in vs if v.get("recognized")) >= len(vs)}
    return out


def decide(rows, current):
    """rows[0] = written form; current = lexicon reading (None = as written)."""
    plain = rows[0]
    pool = [r for r in rows if r["of"] and (plain["fluency"] is None or r["fluency"] is None
                                            or r["fluency"] >= plain["fluency"] - FLUENCY_DROP)] or rows
    top = max(r["understood"] for r in pool)
    tied = [r for r in pool if r["understood"] == top]
    best = max(tied, key=lambda r: (r["en"] or 0, r["alias"] is None))
    cur = next((r for r in tied if r["alias"] == current), None)
    if cur and (cur["en"] or 0) >= (best["en"] or 0) - 2:
        return cur
    return best


def apply(decisions, by_name, key, target):
    path = LEXICON if target == "skill" else USER_LEXICON
    data = load_json(path, {"terms": [], "avoid": {}})
    tb = {t["t"]: t for t in data["terms"]}
    for name, al in decisions.items():
        entry = tb.get(name)
        if entry is None:
            if target == "skill":
                continue
            entry = {k: v for k, v in by_name[name].items() if k not in ("user",)}
            data["terms"].append(entry)
        if al:
            entry[key] = al
        else:
            entry.pop(key, None)
    save_json(path, data)
    print("appliqué à", path)


def show(report, by_name, key):
    for r in report:
        cur = by_name[r["term"]].get(key)
        cur = cur if cur and _squash(cur) != _squash(r["term"]) else None
        change = "" if (r["pick"] or None) == cur else "   <- changement"
        print(f"{r['term']:20s} -> {r['pick'] or '(tel quel)'}{change}")
        for x in r["readings"]:
            print(f"    {(x['alias'] or '(tel quel)'):24s} compris {x['understood']}/{x['of']}  fluidité {x['fluency']}  anglais {x['en']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--lang", default="fr", choices=sorted(STT_LOCALE))
    ap.add_argument("--voice")
    ap.add_argument("--terms", nargs="*")
    ap.add_argument("--tune", nargs="*", help="pron_tune.py --out files (English closeness, extra candidates)")
    ap.add_argument("--extra", nargs="*", default=[], help='"term=cand1,cand2"')
    ap.add_argument("--keys", nargs="*", help="storyboards to use (default: all, variants excluded)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--apply", choices=["skill", "user"])
    ap.add_argument("--from", dest="from_file", help="earlier --out file: recompute the choice without synthesis")
    ap.add_argument("--out")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    a = ap.parse_args()
    a.endpoint = require_endpoint(a.endpoint)
    lex = Lexicon()
    by_name = {t["t"]: t for t in lex.terms}
    if a.from_file:
        prev = load_json(a.from_file)
        key = "say_" + prev["lang"]
        decisions = {}
        for r in prev["report"]:
            cur = by_name[r["term"]].get(key)
            cur = cur if cur and _squash(cur) != _squash(r["term"]) else None
            r["pick"] = decide(r["readings"], cur)["alias"]
            decisions[r["term"]] = r["pick"]
        show(prev["report"], by_name, key)
        if a.out:
            save_json(a.out, prev)
        if a.apply:
            apply(decisions, by_name, key, a.apply)
        return 0
    key = "say_" + a.lang
    voice = a.voice or lex.lang(a.lang)["voice"]
    locale = STT_LOCALE[a.lang]
    scenes = []
    for f in sorted(glob.glob(os.path.join(a.project, "storyboards", a.lang, "*.json"))):
        k = os.path.splitext(os.path.basename(f))[0]
        if "." in k or (a.keys and k not in a.keys):
            continue
        for i, sc in enumerate(load_json(f).get("scenes", [])):
            if (sc.get("narration") or "").strip():
                scenes.append((f"{k}/{i}", sc["narration"].strip()))
    tuned = tune_scores(a.tune, a.lang)
    extra = {}
    for spec in a.extra:
        name, _, cs = spec.partition("=")
        extra[name.strip()] = [c.strip() for c in cs.split(",") if c.strip()]
    names = a.terms or sorted({t["t"] for _s, text in scenes for _a, _b, _m, t in lex.find(text)
                               if t.get(key) and _squash(t[key]) != _squash(t["t"])})
    jobs, plan = [], {}
    for name in names:
        t = by_name.get(name)
        if not t:
            raise SystemExit("unknown term: " + name)
        rx = word_rx(t["t"])
        where = []
        for sid, text in scenes:
            occ = [(s, tt, tt["t"] == name) for _a, _b, s, tt in lex.find(text)
                   if tt.get("cat") != "rule" and (tt["t"] == name or (not t.get("re") and rx.search(s)))]
            if occ:
                where.append((sid, text, occ))
        if not where:
            continue
        cands = [None]
        cur = t.get(key)
        if cur and _squash(cur) != _squash(t["t"]):
            cands.append(cur)
        ranked = sorted(((al, v) for al, v in tuned.get(name, {}).items() if al), key=lambda x: -(x[1]["en"] or 0))
        for al, v in ranked[:2] + [x for x in ranked if x[1]["recognized"]]:
            if al not in cands:
                cands.append(al)
        for al in extra.get(name, []):
            if al not in cands:
                cands.append(al)
        plan[name] = {"cands": cands, "scenes": [w[0] for w in where], "occurrences": sum(len(w[2]) for w in where)}
        saved = t.get(key)
        for al in cands:
            t[key] = al if al else t["t"]
            lex._native = {}
            for sid, text, occ in where:
                jobs.append((name, al, sid, text, occ, lex.ssml(text, a.lang, voice=voice, mode="native")))
        if saved is None:
            t.pop(key, None)
        else:
            t[key] = saved
        lex._native = {}

    def run(job):
        name, al, sid, text, occ, ssml = job
        wav = synth(a.endpoint, ssml)
        heard = recognize(a.endpoint, wav, locale)
        pa = assess(a.endpoint, wav, text, locale=locale, granularity="Word", miscue=False)
        nb = (pa.get("NBest") or [{}])[0]
        fl = (nb.get("PronunciationAssessment") or nb).get("FluencyScore")
        h = norm(heard)
        # a term built on this one (GitHub in « GitHub Copilot app ») counts when written back in full
        ok = [any(loose(f) and loose(f) in h for f in ([s, tt["t"]] + list(tt.get("forms", [])) if direct else [s]))
              for s, tt, direct in occ]
        return {"term": name, "alias": al, "scene": sid, "understood": ok, "fluency": fl, "heard": heard}

    results = []
    print(f"{len(jobs)} synthèses ({len(plan)} termes, {a.lang}, {voice})", flush=True)
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for f in cf.as_completed([ex.submit(run, j) for j in jobs]):
            try:
                results.append(f.result())
            except Exception as e:  # report, keep going
                results.append({"error": str(e)[:300]})
    errors = [r for r in results if "error" in r]
    report, decisions = [], {}
    for name, p in plan.items():
        rows = []
        for al in p["cands"]:
            rs = [r for r in results if r.get("term") == name and r.get("alias") == al]
            oks = [x for r in rs for x in r["understood"]]
            fls = [r["fluency"] for r in rs if isinstance(r.get("fluency"), (int, float))]
            iso = (tuned.get(name) or {}).get(al) or {}
            rows.append({"alias": al, "understood": sum(oks), "of": len(oks), "fluency": round(statistics.mean(fls), 1) if fls else None,
                         "en": iso.get("en"), "heard": [r["heard"] for r in rs][:2]})
        cur = by_name[name].get(key)
        cur = cur if cur and _squash(cur) != _squash(name) else None
        best = decide(rows, cur)
        decisions[name] = best["alias"]
        report.append({"term": name, "scenes": p["scenes"], "occurrences": p["occurrences"], "pick": best["alias"], "readings": rows})
    show(report, by_name, key)
    if errors:
        print(f"{len(errors)} erreur(s), première : {errors[0]['error']}")
    if a.out:
        save_json(a.out, {"lang": a.lang, "voice": voice, "report": report, "errors": errors})
    if a.apply and not errors:
        apply(decisions, by_name, key, a.apply)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
