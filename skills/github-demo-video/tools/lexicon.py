"""Technical lexicon: English technical terms inside fr/es/pt narration.

Rules (Thierry): technical terms are kept in English in writing (29/11/2026).
In fr/es/pt narration the voice keeps its native accent for the whole sentence
(terms_mode "native", 30/11/2026): switching to en-US for each term (<lang>,
terms_mode "switch", used on 29/11) made the words around the term sound odd.
Terms the native voice mispronounces get a respelling say_<lang> (read through
<sub alias>), chosen by measurement with tools/pron_tune.py. A multi-word term
without its own say_<lang> is composed from the respellings of its words
(« GitHub Copilot app » -> « Guite-heub Copilot app »); say_<lang> equal to the
term itself means « read as written » (blocks that composition).
English narration uses "say" (unchanged).

  python lexicon.py lint <storyboard.json | dir> [--lang fr]   # translations to avoid
  python lexicon.py ssml --lang fr "La GitHub Copilot app ouvre une pull request."
  python lexicon.py ssml --lang fr --mode switch "..."           # 29/11 behaviour (<lang> per term)
  python lexicon.py spoken --lang fr "texte"                     # text as read by the native voice
  python lexicon.py terms --lang fr "texte"                     # English terms found
  python lexicon.py markdown > LEXIQUE.md                        # human-readable glossary
  python lexicon.py add --term "Mission Control" --cat product [--say "..."] [--say-fr "..."] [--native]

User additions live in %USERPROFILE%\\.copilot\\github-demo-studio\\lexicon.user.json
(overlay merged on top of the skill lexicon; same JSON shape: terms, avoid).
"""
import argparse
import glob
import json
import os
import re
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
LEXICON = os.path.join(SKILL, "lexicon", "lexicon.json")
DATA_ROOT = os.environ.get("GITHUB_DEMO_STUDIO_HOME") or os.path.join(os.path.expanduser("~"), ".copilot", "github-demo-studio")
USER_LEXICON = os.path.join(DATA_ROOT, "lexicon.user.json")
B_BEFORE = r"(?<![\w-])"
B_AFTER = r"(?![\w-])"
TEXT_FIELDS = ("kicker", "title", "headline", "tagline", "caption", "footnote")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _squash(s):
    return re.sub(r"[\s-]+", "", s.lower())


def same_word(form, base):
    """form is base, a spelling variant (hyphen/space) or its plural."""
    f, b = _squash(form), _squash(base)
    return f in (b, b + "s", b + "es") or (b.endswith("y") and f == b[:-1] + "ies")


class Lexicon:
    def __init__(self, path=LEXICON, user_path=USER_LEXICON):
        base = _read(path)
        self.raw = base
        self.languages = base["languages"]
        self.english_locale = base.get("english_locale", "en-US")
        terms = {t["t"]: t for t in base["terms"]}
        avoid = {k: list(v) for k, v in base.get("avoid", {}).items()}
        self.user_terms = []
        if user_path and os.path.exists(user_path):
            user = _read(user_path)
            for t in user.get("terms", []):
                t = dict(t, user=True)
                terms[t["t"]] = t
                self.user_terms.append(t)
            for lang, rules in user.get("avoid", {}).items():
                avoid.setdefault(lang, []).extend(rules)
        self.terms = list(terms.values())
        self.avoid = avoid
        self.spoken_rules = [dict(r, _re=re.compile(r["re"])) for r in base.get("spoken_rules", [])]
        self._native = {}
        self._compile()

    @staticmethod
    def _matcher(terms, keep_form=None):
        alts, exact, lower, custom = [], {}, {}, []
        for t in terms:
            if t.get("re"):
                rx = re.compile(t["re"], 0 if t.get("case") else re.I)
                custom.append((rx, t))
                alts.append((10_000, t["re"] if t.get("case") else "(?i:%s)" % t["re"]))
                continue
            for form in [t["t"]] + list(t.get("forms", [])):
                if keep_form and not keep_form(form, t):
                    continue
                if t.get("case"):
                    exact[form] = t
                    alts.append((len(form), re.escape(form)))
                else:
                    lower[form.lower()] = t
                    alts.append((len(form), "(?i:%s)" % re.escape(form)))
        alts.sort(key=lambda a: -a[0])
        rx = re.compile(B_BEFORE + "(?:" + "|".join(a for _, a in alts) + ")" + B_AFTER) if alts else None
        return rx, exact, lower, custom

    def _compile(self):
        self.rx, self.exact, self.lower, self.custom = self._matcher(self.terms)
        self._native = {}

    def lang(self, code):
        if code not in self.languages:
            raise SystemExit("unknown language %r (known: %s)" % (code, ", ".join(self.languages)))
        return self.languages[code]

    def _term_for(self, text, m, exact=None, lower=None, custom=None):
        exact = self.exact if exact is None else exact
        lower = self.lower if lower is None else lower
        custom = self.custom if custom is None else custom
        s = m.group(0)
        if s in exact:
            return exact[s]
        if s.lower() in lower:
            return lower[s.lower()]
        for rx, t in custom:
            cm = rx.match(text, m.start())
            if cm and cm.end() == m.end():
                return t
        return None

    # ---------- native reading (fr/es/pt) ----------
    def terms_mode(self, lang):
        """"en" for English narration, else languages.<lang>.terms_mode ("native" by default, or "switch")."""
        if lang == "en":
            return "en"
        return self.lang(lang).get("terms_mode", "native")

    def native_matcher(self, lang):
        """Terms that have a say_<lang>; a respelling covers the term, its spelling variants and plural
        only (other forms, e.g. « Copilot app » for « GitHub Copilot app », are composed word by word)."""
        if lang not in self._native:
            key = "say_" + lang
            terms = [t for t in self.terms if t.get(key)]
            self._native[lang] = self._matcher(terms, lambda f, t: t.get("re") or same_word(f, t["t"]))
        return self._native[lang]

    def native_say(self, s, term, lang):
        """Respelling read by the native voice for the matched text s, None = read as written."""
        say = term.get("say_" + lang)
        if not say or _squash(say) == _squash(term["t"]):
            return None
        base = term["t"].lower()
        if s.lower() != base and s.lower().endswith("s") and not base.endswith("s") and not say.lower().endswith("s"):
            say += "s"
        return say

    def native_spans(self, text, lang):
        """[(start, end, matched_text, respelling)] of the respelled terms of text."""
        rx, exact, lower, custom = self.native_matcher(lang)
        out = []
        for m in (rx.finditer(text) if rx else []):
            t = self._term_for(text, m, exact, lower, custom)
            say = self.native_say(m.group(0), t, lang) if t else None
            if say:
                out.append((m.start(), m.end(), m.group(0), say))
        return out

    def spoken_text(self, text, lang):
        """Text as the native voice reads it (respellings applied)."""
        parts, pos = [], 0
        for a, b, _s, say in self.native_spans(text, lang):
            parts += [text[pos:a], say]
            pos = b
        return "".join(parts) + text[pos:]

    def _native_body(self, text, lang):
        parts, pos = [], 0
        for a, b, s, say in self.native_spans(text, lang):
            parts += [escape(text[pos:a]), '<sub alias="%s">%s</sub>' % (escape(say, {'"': "&quot;"}), escape(s))]
            pos = b
        return "".join(parts) + escape(text[pos:])

    def find(self, text):
        """[(start, end, matched_text, term)] for every lexicon term in text.
        Spoken rules (model IDs, file names) count as English terms."""
        out = []
        for r in self.spoken_rules:
            for m in r["_re"].finditer(text):
                out.append((m.start(), m.end(), m.group(0), {"t": m.group(0), "cat": "rule", "say": m.expand(r["say"])}))
        taken = [(a, b) for a, b, _, _ in out]
        for m in self.rx.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            t = self._term_for(text, m)
            if t:
                out.append((m.start(), m.end(), m.group(0), t))
        out.sort(key=lambda x: x[0])
        return out

    # ---------- SSML ----------
    def _spoken(self, s, term):
        say = term.get("say") if term else None
        return '<sub alias="%s">%s</sub>' % (escape(say, {'"': "&quot;"}), escape(s)) if say else escape(s)

    def segments(self, text, lang):
        """Split text into [(is_english, ssml_fragment)] for a narration language."""
        english = lang == "en"
        segs = []
        pos = 0
        for a, b, s, t in self.find(text):
            if a < pos:
                continue
            if a > pos:
                segs.append([False, escape(text[pos:a])])
            speak_en = english or t.get("en", True)
            segs.append([speak_en and not english, self._spoken(s, t) if speak_en else escape(s)])
            pos = b
        if pos < len(text):
            segs.append([False, escape(text[pos:])])
        # Merge English runs separated only by spaces (smoother prosody), then adjacent same-kind runs.
        merged = []
        for i, (is_en, frag) in enumerate(segs):
            if (not is_en and frag.strip() == "" and merged and merged[-1][0] and i + 1 < len(segs) and segs[i + 1][0]):
                merged[-1][1] += frag
                continue
            if merged and merged[-1][0] == is_en:
                merged[-1][1] += frag
            else:
                merged.append([is_en, frag])
        return merged

    def ssml(self, text, lang, voice=None, locale=None, rate=None, mode=None):
        """mode: None = terms_mode of the language; "native" (respellings, no language switch),
        "plain" (no respelling at all, measurement baseline), "switch" (<lang> per English term)."""
        info = self.lang(lang)
        voice = voice or info["voice"]
        locale = locale or info["locale"]
        voice_locale = "-".join(voice.split("-")[:2])
        native_wrap = voice_locale.lower() != locale.lower()
        mode = mode or self.terms_mode(lang)
        if mode in ("native", "plain") and lang != "en":
            body = self._native_body(text, lang) if mode == "native" else escape(text)
            if rate:
                body = '<prosody rate="%s">%s</prosody>' % (rate, body)
            if native_wrap:
                body = '<lang xml:lang="%s">%s</lang>' % (locale, body)
            return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
                    'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="%s"><voice name="%s">%s</voice></speak>'
                    % (voice_locale, voice, body))
        parts = []
        for is_en, frag in self.segments(text, lang):
            if is_en:
                # Keep leading/trailing spaces outside the English span.
                lead = frag[: len(frag) - len(frag.lstrip())]
                trail = frag[len(frag.rstrip()):]
                parts.append('%s<lang xml:lang="%s">%s</lang>%s' % (lead, self.english_locale, frag.strip(), trail))
            elif native_wrap and frag.strip():
                parts.append('<lang xml:lang="%s">%s</lang>' % (locale, frag))
            else:
                parts.append(frag)
        body = "".join(parts)
        if rate:
            # <prosody> cannot contain <lang>: only used when there is no English span.
            if "<lang" not in body:
                body = '<prosody rate="%s">%s</prosody>' % (rate, body)
        return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
                'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="%s"><voice name="%s">%s</voice></speak>'
                % (voice_locale, voice, body))

    # ---------- lint ----------
    def lint_text(self, text, lang):
        issues = []
        for rule in self.avoid.get(lang, []):
            flags = 0 if rule.get("case") else re.I
            for m in re.finditer(rule["re"], text, flags):
                issues.append({"match": m.group(0), "use": rule["use"], "at": m.start()})
        if re.search(r"(?<![\w&])#\d+", text):
            issues.append({"match": re.search(r"(?<![\w&])#\d+", text).group(0),
                           "use": "narration: write « issue 58 » / « pull request 64 » (the voice reads « # »)", "at": 0})
        return issues

    def lint_storyboard(self, sb, lang=None):
        lang = lang or sb.get("lang") or "fr"
        report = []
        for i, sc in enumerate(sb.get("scenes", [])):
            fields = [("narration", sc.get("narration") or "")]
            fields += [(k, sc.get(k) or "") for k in TEXT_FIELDS]
            fields += [("pill", p) for p in sc.get("pills") or []]
            fields += [("bullet", b) for b in (sc.get("bullets") or sc.get("points") or [])]
            for r in sc.get("rows") or []:
                fields += [("row." + k, r.get(k) or "") for k in ("label", "value", "note")]
            for field, text in fields:
                for iss in self.lint_text(text, lang):
                    if field != "narration" and iss["use"].startswith("narration:"):
                        continue
                    report.append({"scene": i, "field": field, **iss, "text": text})
        if sb.get("footer"):
            for iss in self.lint_text(sb["footer"], lang):
                if not iss["use"].startswith("narration:"):
                    report.append({"scene": "-", "field": "footer", **iss, "text": sb["footer"]})
        return report

    # ---------- docs ----------
    def markdown(self):
        L = ["# Lexique technique des démos GitHub", "",
             "Règle : les termes techniques restent en anglais à l'écrit. À l'oral, dans une narration fr/es/pt, la voix garde "
             "son accent natif d'un bout à l'autre de la phrase : pas de bascule vers une voix anglaise pour un terme (mode `native`, "
             "30/11/2026). Les termes que la voix native prononce mal ont une réécriture phonétique (« Lecture fr ») lue par la même "
             "voix, choisie par mesure (`tools/pron_tune.py`). « tel quel » : le terme est lu tel qu'il est écrit.", "",
             "Pourquoi : le 29/11, chaque terme était prononcé par la voix en anglais (balise SSML `<lang xml:lang=\"en-US\">`, "
             "mode `switch`) ; le terme isolé était plus juste, mais l'accent sautait avant et après le terme (retour de Thierry, 30/11).", "",
             "Fichier source : `lexicon/lexicon.json` ; ajouts personnels : `%s`." % USER_LEXICON.replace(os.path.expanduser("~"), "~"), "",
             "## Voix par langue", "", "| Langue | Locale | Voix par défaut | Débit (mots/min) | Termes anglais à l'oral |",
             "|---|---|---|---|---|"]
        for code, info in self.languages.items():
            mode = "voix anglaise" if code == "en" else {"native": "voix native + réécritures", "switch": "bascule en-US par terme"}.get(
                self.terms_mode(code), self.terms_mode(code))
            L.append("| %s (%s) | %s | %s | %s | %s |" % (info["name"], code, info["locale"], info["voice"], info["wpm"], mode))
        cats = {"product": "Produits et fonctionnalités", "jargon": "Vocabulaire du métier (anglais conservé)", "ui": "Libellés d'interface",
                "acronym": "Sigles"}
        langs = [c for c in self.languages if c != "en"]

        def reading(t, code):
            say = t.get("say_" + code)
            if say:
                return "tel quel" if _squash(say) == _squash(t["t"]) else "« %s »" % say
            composed = self.spoken_text(t["t"], code) if not t.get("re") else t["t"]
            return "« %s » (composé)" % composed if composed != t["t"] else "tel quel"

        for cat, title in cats.items():
            L += ["", "## " + title, "",
                  "| Terme | " + " | ".join("Lecture %s" % c for c in langs) + " | Forme orale (narration EN) | Genre fr | Remarque |",
                  "|---|" + "---|" * len(langs) + "---|---|---|"]
            for t in self.terms:
                if t.get("cat") != cat:
                    continue
                forms = ", ".join([t["t"]] + list(t.get("forms", [])))
                g = (t.get("g") or {}).get("fr", "")
                g = {"f": "féminin", "m": "masculin"}.get(g, "")
                L.append("| %s | %s | %s | %s | %s |" % (forms, " | ".join(reading(t, c) for c in langs), t.get("say", ""), g,
                                                     (t.get("note") or "").replace("|", "/")))
        for lang, rules in self.avoid.items():
            L += ["", "## Traductions à éviter (%s)" % lang, "", "| Motif | Écrire plutôt |", "|---|---|"]
            for r in rules:
                L.append("| `%s` | %s |" % (r["re"].replace("|", "\\|"), r["use"]))
        return "\n".join(L) + "\n"


def add_user_term(term, cat="jargon", say=None, native=False, note=None, case=False, says=None):
    """says: {"fr": "Guite-heub", ...} respellings read by the native voice (say_<lang>)."""
    os.makedirs(DATA_ROOT, exist_ok=True)
    data = _read(USER_LEXICON) if os.path.exists(USER_LEXICON) else {"terms": [], "avoid": {}}
    data["terms"] = [t for t in data.get("terms", []) if t["t"] != term]
    entry = {"t": term, "cat": cat}
    if say:
        entry["say"] = say
    for code, value in (says or {}).items():
        if value:
            entry["say_" + code] = value
    if native:
        entry["en"] = False
    if note:
        entry["note"] = note
    if case:
        entry["case"] = True
    data["terms"].append(entry)
    with open(USER_LEXICON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return entry


def _iter_storyboards(path):
    if os.path.isdir(path):
        yield from sorted(glob.glob(os.path.join(path, "**", "*.json"), recursive=True))
    else:
        yield path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lint"); p.add_argument("path"); p.add_argument("--lang")
    p = sub.add_parser("ssml"); p.add_argument("text"); p.add_argument("--lang", default="fr"); p.add_argument("--voice")
    p.add_argument("--mode", choices=["native", "plain", "switch"])
    p = sub.add_parser("spoken"); p.add_argument("text"); p.add_argument("--lang", default="fr")
    p = sub.add_parser("terms"); p.add_argument("text"); p.add_argument("--lang", default="fr")
    sub.add_parser("markdown")
    p = sub.add_parser("add"); p.add_argument("--term", required=True); p.add_argument("--cat", default="jargon")
    p.add_argument("--say"); p.add_argument("--native", action="store_true"); p.add_argument("--note"); p.add_argument("--case", action="store_true")
    for code in ("fr", "es", "pt"):
        p.add_argument("--say-" + code, help="respelling read by the %s voice (say_%s)" % (code, code))
    a = ap.parse_args(argv)
    if a.cmd == "add":
        says = {c: getattr(a, "say_" + c) for c in ("fr", "es", "pt")}
        print(json.dumps(add_user_term(a.term, a.cat, a.say, a.native, a.note, a.case, says), ensure_ascii=False))
        return 0
    lex = Lexicon()
    if a.cmd == "ssml":
        print(lex.ssml(a.text, a.lang, a.voice, mode=a.mode))
    elif a.cmd == "spoken":
        sys.stdout.reconfigure(encoding="utf-8")
        print(lex.spoken_text(a.text, a.lang))
    elif a.cmd == "terms":
        for s, e, m, t in lex.find(a.text):
            print("%4d-%-4d %-28s -> %s%s" % (s, e, m, t["t"], "" if t.get("en", True) else "  (native)"))
    elif a.cmd == "markdown":
        sys.stdout.reconfigure(encoding="utf-8")
        print(lex.markdown(), end="")
    elif a.cmd == "lint":
        total = 0
        for fp in _iter_storyboards(a.path):
            try:
                sb = _read(fp)
            except Exception:
                continue
            if "scenes" not in sb:
                continue
            rep = lex.lint_storyboard(sb, a.lang)
            total += len(rep)
            for r in rep:
                print("%s  scene %s %-10s « %s » -> %s" % (os.path.basename(fp), r["scene"], r["field"], r["match"], r["use"]))
        print("%d issue(s)" % total)
        return 1 if total else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
