"""Compares ways of voicing the narrations of a project, on whole sentences.

Each variant is "name=mode[@voice]", mode = plain (native voice, no respelling), native
(native voice + say_<lang> respellings), switch (<lang xml:lang="en-US"> on each English
term). For every scene narration and variant: synthesis, then
  - Azure pronunciation assessment in the narration locale (reference = narration text,
    Granularity Word): accuracy of the native words (term words excluded), of the words
    right before/after a term (neighbours: where the 29/11 accent jumps were heard), and
    the fluency score;
  - speech recognition in the narration locale: share of the term occurrences written
    back (a local listener understands the term).

  python voice_eval.py --project <projet> --lang fr --out eval.json \
      --variants A=plain B=switch C=native "D=plain@fr-FR-Vivienne:DragonHDLatestNeural"
"""
import argparse
import concurrent.futures as cf
import difflib
import glob
import io
import json
import os
import re
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json, save_json  # noqa: E402
from lexicon import Lexicon  # noqa: E402
from pron_tune import STT_LOCALE, assess, norm, recognize, synth  # noqa: E402
from tts import DEFAULT_ENDPOINT, require_endpoint  # noqa: E402

PUNCT = "«»“”\"()[]{}.,;:!?…"


def tokens(text):
    """[(start, end, word)] split on spaces, outer punctuation removed."""
    out = []
    for m in re.finditer(r"\S+", text):
        w, a = m.group(0), m.start()
        lead = len(w) - len(w.lstrip(PUNCT))
        w2 = w.strip(PUNCT)
        if w2:
            out.append((a + lead, a + lead + len(w2), w2))
    return out


def seconds(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes)) as w:
        return w.getnframes() / float(w.getframerate())


def loose(s):
    s = norm(s)
    return s[:-1] if s.endswith("s") else s


def score_scene(lex, text, pa, heard):
    toks = tokens(text)
    spans = [(a, b, t) for a, b, _s, t in lex.find(text) if t.get("cat") != "rule"]
    kind = []
    for a, b, _w in toks:
        kind.append("term" if any(a < e and s < b for s, e, _t in spans) else "fr")
    for i, k in enumerate(kind):
        if k == "fr" and ((i > 0 and kind[i - 1] == "term") or (i + 1 < len(kind) and kind[i + 1] == "term")):
            kind[i] = "neigh"
    nb = (pa.get("NBest") or [{}])[0]
    words = nb.get("Words") or []
    ref = [norm(w) for _a, _b, w in toks]
    got = [norm(w.get("Word", "")) for w in words]
    acc = [None] * len(toks)
    for blk in difflib.SequenceMatcher(None, ref, got, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            w = words[blk.b + k]
            acc[blk.a + k] = (w.get("PronunciationAssessment") or w).get("AccuracyScore")
    sums = {"fr": [], "neigh": []}
    for k, a in zip(kind, acc):
        if a is None or k == "term":
            continue
        sums[k].append(a)
    h = norm(heard)
    terms_ok = []
    for s, e, t in spans:
        forms = [text[s:e], t["t"]] + list(t.get("forms", []))
        terms_ok.append((t["t"], any(loose(f) and loose(f) in h for f in forms)))
    # native words written back by the recognizer (word level, terms excluded)
    heard_toks = [norm(w) for _a, _b, w in tokens(heard)]
    rec = [False] * len(toks)
    for blk in difflib.SequenceMatcher(None, ref, heard_toks, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            rec[blk.a + k] = True
    pas = nb.get("PronunciationAssessment") or nb
    return {"far": sums["fr"], "neigh": sums["neigh"], "fluency": pas.get("FluencyScore"), "terms": terms_ok,
            "rec_far": [r for k, r in zip(kind, rec) if k == "fr"], "rec_neigh": [r for k, r in zip(kind, rec) if k == "neigh"],
            "aligned": sum(1 for a in acc if a is not None), "words": len(toks)}


def mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(sum(xs) / len(xs), 1) if xs else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True)
    ap.add_argument("--lang", default="fr")
    ap.add_argument("--variants", nargs="+", required=True)
    ap.add_argument("--keys", nargs="*", help="storyboards to use (default: all)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--save-audio", help="folder for the WAV of each scene and variant")
    ap.add_argument("--out")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    a = ap.parse_args()
    a.endpoint = require_endpoint(a.endpoint)
    lex = Lexicon()
    info = lex.lang(a.lang)
    locale = STT_LOCALE.get(a.lang, info["locale"])
    variants = []
    for spec in a.variants:
        name, _, rest = spec.partition("=")
        mode, _, voice = rest.partition("@")
        variants.append((name, mode, voice or info["voice"]))
    scenes = []
    for f in sorted(glob.glob(os.path.join(a.project, "storyboards", a.lang, "*.json"))):
        key = os.path.splitext(os.path.basename(f))[0]
        if "." in key or (a.keys and key not in a.keys):
            continue
        for i, sc in enumerate(load_json(f).get("scenes", [])):
            if (sc.get("narration") or "").strip():
                scenes.append((key, i, sc["narration"].strip()))

    def job(scene, var):
        key, i, text = scene
        name, mode, voice = var
        ssml = lex.ssml(text, a.lang, voice=voice, mode=mode)
        wav = synth(a.endpoint, ssml)
        if a.save_audio:
            os.makedirs(a.save_audio, exist_ok=True)
            with open(os.path.join(a.save_audio, "%s_%02d_%s.wav" % (key, i, name)), "wb") as fh:
                fh.write(wav)
        pa = assess(a.endpoint, wav, text, locale=locale, granularity="Word", miscue=False)
        heard = recognize(a.endpoint, wav, locale)
        r = score_scene(lex, text, pa, heard)
        r.update(scene="%s/%d" % (key, i), variant=name, seconds=round(seconds(wav), 2), heard=heard)
        return r

    results = []
    with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(job, sc, v) for sc in scenes for v in variants]
        for f in cf.as_completed(futs):
            try:
                results.append(f.result())
            except Exception as e:  # report, keep going
                results.append({"error": str(e)[:300]})
    errors = [r for r in results if "error" in r]
    summary = []
    for name, mode, voice in variants:
        rs = [r for r in results if r.get("variant") == name]
        terms = [ok for r in rs for _t, ok in r["terms"]]
        rec_far = [x for r in rs for x in r["rec_far"]]
        rec_neigh = [x for r in rs for x in r["rec_neigh"]]
        summary.append({
            "variant": name, "mode": mode, "voice": voice, "scenes": len(rs),
            "acc_native_words": mean([x for r in rs for x in r["far"] + r["neigh"]]),
            "acc_neighbours": mean([x for r in rs for x in r["neigh"]]),
            "acc_other_words": mean([x for r in rs for x in r["far"]]),
            "fluency": mean([r["fluency"] for r in rs]),
            "neighbours_heard_pct": round(100.0 * sum(rec_neigh) / len(rec_neigh), 1) if rec_neigh else None,
            "other_words_heard_pct": round(100.0 * sum(rec_far) / len(rec_far), 1) if rec_far else None,
            "terms_understood_pct": round(100.0 * sum(terms) / len(terms), 1) if terms else None,
            "term_occurrences": len(terms),
            "seconds": round(sum(r["seconds"] for r in rs), 1),
            "aligned_words_pct": round(100.0 * sum(r["aligned"] for r in rs) / max(1, sum(r["words"] for r in rs)), 1),
        })
    print("%-3s %-7s %-38s %7s %7s %7s %8s %8s %7s %7s" % ("", "mode", "voix", "voisins", "autres", "fluid.", "voisins%", "autres%",
                                                          "termes%", "durée"))
    for s in summary:
        print("%-3s %-7s %-38s %7s %7s %7s %8s %8s %7s %7s" % (s["variant"], s["mode"], s["voice"][:38], s["acc_neighbours"],
                                                              s["acc_other_words"], s["fluency"], s["neighbours_heard_pct"],
                                                              s["other_words_heard_pct"], s["terms_understood_pct"], s["seconds"]))
    if errors:
        print("%d error(s), first: %s" % (len(errors), errors[0]["error"]))
    if a.out:
        save_json(a.out, {"project": a.project, "lang": a.lang, "locale": locale, "summary": summary,
                          "scenes": sorted([r for r in results if "error" not in r], key=lambda r: (r["scene"], r["variant"])),
                          "errors": errors})
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
