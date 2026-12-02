"""Pronunciation test of technical terms inside a sentence of the narration language
(« Studio démos GitHub » canvas, Lexique tab). Three readings of each term:
  plain   the native voice reads the term as written;
  native  the native voice reads its respelling (say_<lang> of the lexicon, or --say): the
          method of the videos since 30/11/2026, no change of accent;
  switch  the term is spoken in English (<lang xml:lang="en-US">), method of 29/11/2026: more
          English in isolation, but the accent jumps before and after the term.
Scores: Azure en-US pronunciation assessment of the term alone (0-100) and whether the speech
recognizer of the narration language writes the term back in the sentence (« compris »).
The saved WAVs are the whole sentence, to hear the words around the term.

  python pron_check.py --lang fr --terms "GitHub" "canvas"
  python pron_check.py --lang fr --terms "Mission Control" --say "Michène Contrôle" --save-audio <dir>
  python pron_check.py --lang fr --all          # every term with a say_fr respelling (slow)

Last line: RESULT {json} (read by the canvas).
"""
import argparse
import json
import os
import statistics
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lexicon import Lexicon  # noqa: E402
from pron_tune import CARRIER, STT_LOCALE, assess, norm, recognize, speak, synth, tail_after_first_gap  # noqa: E402
from tts import DEFAULT_ENDPOINT, require_endpoint  # noqa: E402


def variants(lex, lang, term, say):
    t = next((x for x in lex.terms if x["t"].lower() == term.lower()), {"t": term})
    if say is None:
        say = lex.spoken_text(term, lang) if lang != "en" else None
        if say and norm(say) == norm(term):
            say = None
    out = [("plain", escape(term))]
    if say:
        out.append(("native", f'<sub alias="{escape(say, {chr(34): "&quot;"})}">{escape(term)}</sub>'))
    en_say = t.get("say")
    inner = f'<sub alias="{escape(en_say, {chr(34): "&quot;"})}">{escape(term)}</sub>' if en_say else escape(term)
    out.append(("switch", f'<lang xml:lang="{lex.english_locale}">{inner}</lang>'))
    return t, say, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", default="fr", choices=sorted(CARRIER))
    ap.add_argument("--voice")
    ap.add_argument("--terms", nargs="*")
    ap.add_argument("--say", help="respelling to test (one term), instead of the lexicon's say_<lang>")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--save-audio")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    a = ap.parse_args()
    a.endpoint = require_endpoint(a.endpoint)
    lex = Lexicon()
    info = lex.lang(a.lang)
    voice = a.voice or info["voice"]
    locale = STT_LOCALE.get(a.lang, info["locale"])
    terms = list(a.terms or [])
    if a.all:
        terms = [t["t"] for t in lex.terms if t.get("say_" + a.lang) and not t.get("re")]
    if not terms:
        raise SystemExit("give --terms or --all")
    carrier, lead = CARRIER[a.lang]
    results = []
    for term in terms:
        t, say, vs = variants(lex, a.lang, term, a.say if len(terms) == 1 else None)
        forms = [t["t"]] + list(t.get("forms", []))
        row = {"term": term, "say": say}
        for name, inner in vs:
            sentence = synth(a.endpoint, speak(voice, locale, escape(carrier).replace("{x}", inner)))
            heard = recognize(a.endpoint, sentence, locale)
            alone = synth(a.endpoint, speak(voice, locale, f"{escape(lead)} <break time='600ms'/> {inner}."))
            j = assess(a.endpoint, tail_after_first_gap(alone), t.get("say") or term)
            nb = (j.get("NBest") or [{}])[0]
            score = (nb.get("PronunciationAssessment") or nb).get("AccuracyScore")
            row[name] = {"en": score, "understood": any(norm(f) in norm(heard) for f in forms if norm(f)), "heard": heard}
            if a.save_audio:
                os.makedirs(a.save_audio, exist_ok=True)
                safe = "".join(c if c.isalnum() else "_" for c in term)
                with open(os.path.join(a.save_audio, f"{a.lang}_{safe}_{name}.wav"), "wb") as fh:
                    fh.write(sentence)
        results.append(row)
        cells = "   ".join(f"{n} {row[n]['en']!s:>5}{' compris' if row[n]['understood'] else '        '}" for n, _ in vs)
        print(f"{term:24s} {cells}   réécriture: {say or '-'}", flush=True)
    for n in ("plain", "native", "switch"):
        xs = [r[n]["en"] for r in results if n in r and isinstance(r[n]["en"], (int, float))]
        if xs:
            print(f"MEAN {n} {statistics.mean(xs):.1f} ({len(xs)} terms, {a.lang}, {voice})")
    print("RESULT " + json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False))


if __name__ == "__main__":
    main()
