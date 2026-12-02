"""Chooses how a narration voice pronounces technical terms WITHOUT switching language.

No <lang> tag: the voice keeps its native accent all along the sentence (switching to
en-US for a term makes the words around it sound odd: Thierry's feedback, 30/11/2026).
For each term, the written form and candidate respellings (read by the native voice
through <sub alias>) are synthesized inside a sentence of the narration language, then:
  - recognized: the speech recognizer of that language (fr-FR, es-ES, pt-BR) writes the
    term back, i.e. a local listener understands it;
  - en: Azure pronunciation assessment (en-US) of the term alone, i.e. closeness to the
    English word.
Pick: the written form when it is recognized and its en score is within 5 points of the
best candidate; otherwise the recognized candidate with the best en score (within 10 points of
the best); when nothing usable is recognized, the best en score if it beats the written form by
8 points and is not heard further from the term than the written form. Homographs (the term
is also a word of the language): best en score, 10 points above the written form.

  python pron_tune.py --lang fr --terms "GitHub=Guite-heub,Guit-Heub" "canvas=kanvasse"
  python pron_tune.py --lang fr --project <projet>      # every lexicon term of the narrations,
                                                         # candidates from lexicon/candidates.json
  python pron_tune.py ... --voice fr-FR-Vivienne:DragonHDLatestNeural --plain-only
  python pron_tune.py ... --apply                        # write the picks to lexicon.user.json (say_<lang>)
  python pron_tune.py ... --out results.json
Next step, always: pron_context.py replays the picks in the real narrations of the project (a
respelling understood in the test sentence can become a word of the language in a real one).
"""
import argparse
import base64
import concurrent.futures as cf
import difflib
import glob
import io
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
import wave
from xml.sax.saxutils import escape

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SKILL, load_json, save_json  # noqa: E402
from lexicon import USER_LEXICON, Lexicon  # noqa: E402
from tts import DEFAULT_ENDPOINT, require_endpoint, token  # noqa: E402

CANDIDATES = os.path.join(SKILL, "lexicon", "candidates.json")
CARRIER = {
    "fr": ("Ici, on voit {x} dans la démonstration.", "Dans cette démonstration, on ouvre maintenant"),
    "es": ("Aquí vemos {x} en la demostración.", "En esta demostración, abrimos ahora"),
    "pt": ("Aqui vemos {x} na demonstração.", "Nesta demonstração, abrimos agora"),
}
STT_LOCALE = {"fr": "fr-FR", "es": "es-ES", "pt": "pt-BR"}


def post(url, body, headers, retries=4):
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=body, method="POST", headers={**headers, "Authorization": "Bearer " + token(force=attempt > 1)})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 404):
                raise
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
        import time
        time.sleep(2 * (attempt + 1))
    raise last


def speak(voice, locale, inner):
    vloc = "-".join(voice.split(":")[0].split("-")[:2])
    body = inner if vloc.lower() == locale.lower() else f'<lang xml:lang="{locale}">{inner}</lang>'
    return (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="https://www.w3.org/2001/mstts" '
            f'xml:lang="{vloc}"><voice name="{voice}">{body}</voice></speak>')


def synth(ep, ssml):
    return post(ep + "/tts/cognitiveservices/v1", ssml.encode("utf-8"), {
        "Content-Type": "application/ssml+xml; charset=utf-8", "X-Microsoft-OutputFormat": "riff-16khz-16bit-mono-pcm",
        "User-Agent": "github-demo-video-tune"})


def recognize(ep, wav, locale):
    j = json.loads(post(ep + f"/stt/speech/recognition/conversation/cognitiveservices/v1?language={locale}&format=detailed", wav, {
        "Accept": "application/json", "Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000"}))
    nb = (j.get("NBest") or [{}])[0]
    return nb.get("Display") or j.get("DisplayText") or ""


def assess(ep, wav, ref, locale="en-US", granularity="Phoneme", miscue=False):
    cfg = {"ReferenceText": ref, "GradingSystem": "HundredMark", "Granularity": granularity, "Dimension": "Comprehensive",
           "EnableMiscue": miscue}
    j = json.loads(post(ep + f"/stt/speech/recognition/conversation/cognitiveservices/v1?language={locale}&format=detailed", wav, {
        "Accept": "application/json", "Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000",
        "Pronunciation-Assessment": base64.b64encode(json.dumps(cfg).encode()).decode()}))
    return j


def tail_after_first_gap(wav_bytes, min_gap=0.25):
    with wave.open(io.BytesIO(wav_bytes)) as w:
        sr = w.getframerate()
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    win = int(sr * 0.02)
    n = len(data) // win
    rms = np.sqrt((data[:n * win].astype(np.float64).reshape(n, win) ** 2).mean(axis=1))
    quiet = rms < 300
    i = 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if (j - i) * 0.02 >= min_gap and i > 5 and j < n - 3:
                cut = data[max(0, j * win - int(0.05 * sr)):]
                buf = io.BytesIO()
                with wave.open(buf, "wb") as o:
                    o.setnchannels(1)
                    o.setsampwidth(2)
                    o.setframerate(sr)
                    o.writeframes(cut.tobytes())
                return buf.getvalue()
            i = j
        else:
            i += 1
    return wav_bytes


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", s)


def spoken(term, alias):
    return f'<sub alias="{escape(alias, {chr(34): "&quot;"})}">{escape(term)}</sub>' if alias else escape(term)


def test_variant(ep, voice, lang, term, forms, alias):
    rec_tpl, lead = CARRIER[lang]
    locale = STT_LOCALE[lang]
    a = synth(ep, speak(voice, locale, escape(rec_tpl).replace("{x}", spoken(term, alias))))
    heard = recognize(ep, a, locale)
    ok = any(norm(f) in norm(heard) for f in forms if norm(f))
    b = synth(ep, speak(voice, locale, f"{escape(lead)} <break time='600ms'/> {spoken(term, alias)}."))
    j = assess(ep, tail_after_first_gap(b), term)
    nb = (j.get("NBest") or [{}])[0]
    pa = nb.get("PronunciationAssessment") or nb
    return {"alias": alias, "recognized": ok, "heard": heard, "en": pa.get("AccuracyScore"), "en_heard": nb.get("Display")}


def similarity(forms, heard):
    """0..1: how close the recognizer's text comes to the term (best window, any written form)."""
    h = norm(heard)
    best = 0.0
    for f in forms:
        t = norm(f)
        if not t or not h:
            continue
        if t in h:
            return 1.0
        for size in range(max(1, len(t) - 3), len(t) + 4):
            for i in range(0, max(1, len(h) - size + 1)):
                best = max(best, difflib.SequenceMatcher(None, t, h[i:i + size], autojunk=False).ratio())
    return round(best, 3)


def pick(results, homograph=False, forms=None):
    """results[0] = written form. homograph: the written term is also a word of the language
    (fr « main », « issue »): the recognizer writes it back whatever the pronunciation, so only the
    en score decides (a respelling must gain 10 points). forms: written forms of the term; when
    given, a respelling picked for its en score only must not be heard further from the term than
    the written form (similarity of the recognized text, 0.1 tolerance)."""
    def num(r):
        return isinstance(r.get("en"), (int, float))
    plain = results[0]
    scored = [r for r in results if num(r)]
    if not scored or not num(plain):
        return None
    best = max(scored, key=lambda r: r["en"])
    if homograph:
        return best["alias"] if best["alias"] and best["en"] >= plain["en"] + 10 else None
    if plain["recognized"] and plain["en"] >= best["en"] - 5:
        return None
    # understood by a local listener and close to the best English score
    rec = [r for r in scored if r["recognized"] and r["en"] >= best["en"] - 10]
    if rec:
        return max(rec, key=lambda r: r["en"])["alias"]
    # nothing usable recognized: a respelling must clearly beat the written form, without being
    # heard further from the term
    pool = [r for r in scored if r["alias"] and r["en"] >= plain["en"] + 8]
    if forms:
        floor = similarity(forms, plain.get("heard", "")) - 0.1
        pool = [r for r in pool if similarity(forms, r.get("heard", "")) >= floor]
    return max(pool, key=lambda r: r["en"])["alias"] if pool else None


def compose(lex, name, lang, picks):
    """Spoken form of a multi-word term built from the respellings of its words (picks override
    the lexicon); the term's own say_<lang> is ignored."""
    key = "say_" + lang
    saved = {}
    for t in lex.terms:
        if t["t"] in picks or t["t"] == name:
            saved[t["t"]] = (t, t.get(key))
            value = None if t["t"] == name else picks[t["t"]]
            if value:
                t[key] = value
            else:
                t.pop(key, None)
    lex._native = {}
    try:
        return lex.spoken_text(name, lang)
    finally:
        for t, old in saved.values():
            if old is None:
                t.pop(key, None)
            else:
                t[key] = old
        lex._native = {}


def decision(name, choice, composed):
    """Value to store as say_<lang>: None removes it (read as written, or composed automatically)."""
    if composed and choice == composed:
        return None
    if composed and choice is None:
        return name  # read as written: blocks the word-by-word composition
    return choice


def project_terms(lex, project, lang):
    found = {}
    for f in glob.glob(os.path.join(project, "storyboards", lang, "*.json")):
        sb = load_json(f)
        for sc in sb.get("scenes", []):
            for _a, _b, s, t in lex.find(sc.get("narration") or ""):
                if t.get("cat") == "rule":
                    continue
                found.setdefault(t["t"], {"term": t, "forms": set()})["forms"].add(s)
    return found


def measure(ep, voice, lang, tasks, jobs, workers):
    out = {}
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(test_variant, ep, voice, lang, jobs[n]["written"], jobs[n]["forms"], al): (n, al) for n, al in tasks}
        for f in cf.as_completed(futs):
            n, al = futs[f]
            try:
                out[(n, al)] = f.result()
            except Exception as e:  # keep going, report the failure
                out[(n, al)] = {"alias": al, "recognized": False, "heard": f"ERROR {e}", "en": None, "en_heard": None}
    return out


def merged_rows(paths):
    """Mean en score and majority recognition of several --out files."""
    runs = [load_json(p) for p in paths]
    agg = {}
    for run in runs:
        for r in run["report"]:
            e = agg.setdefault(r["term"], {"written": r["written"], "rows": {}})
            for v in r["variants"]:
                e["rows"].setdefault(v["alias"], []).append(v)
    rows = {}
    for name, e in agg.items():
        lst = []
        for alias, vs in e["rows"].items():
            ens = [v["en"] for v in vs if isinstance(v.get("en"), (int, float))]
            lst.append({"alias": alias, "en": round(sum(ens) / len(ens), 1) if ens else None,
                        "recognized": 2 * sum(1 for v in vs if v.get("recognized")) >= len(vs),
                        "heard": vs[-1].get("heard", ""), "runs": len(vs), "composed": any(v.get("composed") for v in vs)})
        lst.sort(key=lambda r: r["alias"] is not None)
        rows[name] = {"written": e["written"], "rows": lst}
    return runs[0]["lang"], runs[0]["voice"], rows


def apply_picks(lex, lang, decisions, target):
    key = "say_" + lang
    if target == "skill":
        from lexicon import LEXICON
        data = load_json(LEXICON)
        by = {t["t"]: t for t in data["terms"]}
        missing = []
        for name, value in decisions.items():
            t = by.get(name)
            if not t:
                missing.append(name)
                continue
            if value:
                t[key] = value
            else:
                t.pop(key, None)
        data["updated"] = __import__("datetime").date.today().isoformat()
        save_json(LEXICON, data)
        print("applied to", LEXICON, "(not in the skill lexicon: %s)" % ", ".join(missing) if missing else "")
        return
    user = load_json(USER_LEXICON, {"terms": [], "avoid": {}})
    by = {t["t"]: t for t in user.get("terms", [])}
    for name, value in decisions.items():
        entry = by.get(name)
        if not value and not entry:
            continue
        if not entry:
            base = next((x for x in lex.terms if x["t"] == name), {"t": name, "cat": "jargon"})
            entry = {k: v for k, v in base.items() if k in ("t", "forms", "cat", "case", "en", "say", "note", "re")}
        if value:
            entry[key] = value
        else:
            entry.pop(key, None)
        by[name] = entry
    user["terms"] = list(by.values())
    save_json(USER_LEXICON, user)
    print("applied to", USER_LEXICON)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", default="fr", choices=sorted(CARRIER))
    ap.add_argument("--voice")
    ap.add_argument("--terms", nargs="*", help='"Term=cand1,cand2" (candidates optional)')
    ap.add_argument("--project")
    ap.add_argument("--merge", nargs="+", help="reuse earlier --out files (mean of the runs) instead of measuring again")
    ap.add_argument("--plain-only", action="store_true")
    ap.add_argument("--no-compose", action="store_true", help="do not measure word-by-word compositions of multi-word terms")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--apply", nargs="?", const="user", choices=["user", "skill"],
                    help="write the picks as say_<lang>: lexicon.user.json (default) or the skill lexicon")
    ap.add_argument("--out")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    a = ap.parse_args()
    a.endpoint = require_endpoint(a.endpoint)
    lex = Lexicon()
    cands_db = load_json(CANDIDATES, {})
    if a.merge:
        a.lang, voice, merged = merged_rows(a.merge)
    else:
        voice = a.voice or lex.lang(a.lang)["voice"]
    cands_all = cands_db.get(a.lang, {})
    homographs = set(cands_db.get("homographs", {}).get(a.lang, []))
    jobs, rows = {}, {}
    if a.merge:
        for name, e in merged.items():
            t = next((x for x in lex.terms if x["t"] == name), {"t": name})
            jobs[name] = {"forms": [t["t"]] + list(t.get("forms", [])), "cands": [r["alias"] for r in e["rows"][1:]], "written": e["written"]}
            rows[name] = e["rows"]
    if a.project:
        for name, info in project_terms(lex, a.project, a.lang).items():
            if name in jobs:
                continue
            t = info["term"]
            forms = [t["t"]] + list(t.get("forms", []))
            cands = list(cands_all.get(name, []))
            cur = t.get("say_" + a.lang)
            if cur and cur not in cands and _norm(cur) != _norm(name):
                cands.insert(0, cur)
            jobs[name] = {"forms": forms, "cands": cands, "written": sorted(info["forms"], key=len)[0]}
    for spec in a.terms or []:
        name, _, cs = spec.partition("=")
        t = next((x for x in lex.terms if x["t"].lower() == name.lower()), {"t": name})
        forms = [t["t"]] + list(t.get("forms", []))
        cands = [c.strip() for c in cs.split(",") if c.strip()] or list(cands_all.get(t["t"], []))
        jobs[t["t"]] = {"forms": forms, "cands": cands, "written": name}
    if not jobs:
        raise SystemExit("give --terms, --project or --merge")
    # phase 1: written form + candidates
    todo = [(n, al) for n, j in jobs.items() if n not in rows for al in [None] + ([] if a.plain_only else j["cands"])]
    got = measure(a.endpoint, voice, a.lang, todo, jobs, a.workers) if todo else {}
    for n, j in jobs.items():
        if n not in rows:
            rows[n] = [got[(n, None)]] + [got[(n, c)] for c in ([] if a.plain_only else j["cands"])]
    picks = {n: pick(rows[n], homograph=n in homographs, forms=jobs[n]["forms"]) for n in jobs}
    # phase 2: multi-word terms read word by word with the picks of their words
    composed = {}
    if not a.plain_only and not a.no_compose:
        for n, j in jobs.items():
            c = compose(lex, n, a.lang, picks)
            if _norm(c) != _norm(n):
                composed[n] = c
        todo = [(n, c) for n, c in composed.items() if c not in [r["alias"] for r in rows[n]]]
        got = measure(a.endpoint, voice, a.lang, todo, jobs, a.workers) if todo else {}
        for n, c in todo:
            rows[n].append(dict(got[(n, c)], composed=True))
        for n in composed:
            picks[n] = pick(rows[n], homograph=n in homographs, forms=jobs[n]["forms"])
    report, decisions = [], {}
    for name, j in jobs.items():
        choice = picks[name]
        decisions[name] = decision(name, choice, composed.get(name))
        report.append({"term": name, "written": j["written"], "pick": choice, "composed": composed.get(name),
                       "store": decisions[name], "variants": rows[name]})
        shown = choice or "(tel quel)"
        if composed.get(name) and choice == composed[name]:
            shown += "  [composé mot à mot]"
        print(f"{name:22s} pick: {shown}")
        for r in rows[name]:
            mark = "OK " if r["recognized"] else "-- "
            runs = f" x{r['runs']}" if r.get("runs", 1) > 1 else ""
            print(f"    {mark}{(r['alias'] or '(tel quel)'):26s} en {str(r['en']):>5}{runs}  dictée: {str(r.get('heard'))[:70]}")
    if a.out:
        save_json(a.out, {"lang": a.lang, "voice": voice, "date": __import__("datetime").date.today().isoformat(),
                          "merged_from": [os.path.basename(p) for p in a.merge or []], "report": report})
    if a.apply:
        apply_picks(lex, a.lang, decisions, a.apply)


def _norm(s):
    return norm(s)


if __name__ == "__main__":
    main()
