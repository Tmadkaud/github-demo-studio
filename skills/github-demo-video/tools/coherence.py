"""Coherence sheet of a production: scenario <-> scenes <-> GitHub feature <-> sales message.

  python coherence.py init <project> [--force]
  python coherence.py lint <project> [--stage plan|storyboard|final] [--json]
  python coherence.py table <project> [--write]
  python coherence.py frames <project> [--scenes ID ...] [--lang en fr] [--step 2] [--dry-run]
  python coherence.py verdict <project> <scene id> ok|ko [--note "..."] [--by agent|user]
  python coherence.py verdict <project> --list

coherence.json (project root) is written at the framing stage (cadrage), before any real action
(references/coherence.md; example: templates/coherence.example.json): audience, key_message, sales arc
(angle, problem, capability, value, question + link to the key message), features (status GA/preview... with
a dated source), steps (verbatim quotes of the scenario and of the brief's proofs), scenes (planned scenes:
step, feature, pitch, proof, expect, action, env, claims), claims (planned -> verified, with a source),
deviations (staging, strong actions, omissions, substitutions: approval, disclosure, undo),
narrative_sources (local sales material of the user: referenced, never copied), review (written by verdict).
Storyboard scenes point to their planned scene with "plan": "<scene id>" (ignored by the render).

init     creates the sheet from brief.json (key_message, features, proofs, narrative_sources when the canvas
         filled them; what is missing is deduced by the agent: origin "deduced"). Never overwrites
         (--force: rewrites it, the old one is kept as coherence.json.bak).
lint     checks the sheet at a stage, each stage including the previous ones; exit code 1 on an error:
         plan        key message, sales arc for the audience, features with a sourced status, every sentence of
                     the scenario quoted by a step, every step shown by a filmed scene (or a declared deviation),
                     filmed scenes with a proof, an action and an environment of the brief, feature claims sourced,
                     deviations declared (kind, why, approval, disclosure, undo);
         storyboard  every storyboard scene points to a planned scene, same scenes in every language, claims
                     said by a scene verified (nothing asserted before it is true), no placeholder (TBD...),
                     status pills = sourced status, staging said in the video, the customer question last;
         final       every planned scene filmed (no PENDING_ clip), every filmed scene reviewed (frames, then
                     verdict) and unchanged since, temporary actions undone.
         The result also goes to status.json ("coherence"), read by the canvas.
table    the sheet as Markdown (French); --write puts it in plan.md between <!-- coherence:start --> and
         <!-- coherence:end --> (in plan mode, it is part of the plan to approve).
frames   after filming and editing: for each filmed scene, frames of its edited segments and their OCR, the
         expected strings ("expect") found or not, next to the narration of every language, the expected proof
         and the claims: build/coherence/frames.md, frames.json, review_NN.jpg (contact sheets to look at).
         Blind takes (GitHub Copilot app) get no frame and no OCR: the take report (tools called, messages of the
         scene) is listed instead. --dry-run prints the plan and writes nothing.
verdict  records the review of one scene (ok / ko + note); refused when the scene changed since frames.
render.py ends « à vérifier » while lint --stage final fails, and writes a summary of the sheet in the README.
"""
import argparse
import datetime as dt
import difflib
import hashlib
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Project, load_json, now_iso, save_json  # noqa: E402

if hasattr(sys.stderr, "reconfigure"):  # French error messages (SystemExit) are printed on stderr
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass

SHEET = "coherence.json"
STAGES = ("plan", "storyboard", "final")
FEATURE_STATUS = ("GA", "public preview", "private preview", "beta", "deprecated", "retired", "unknown")
STATUS_ALIASES = {"ga": "GA", "generally available": "GA", "general availability": "GA", "disponible": "GA",
                  "public preview": "public preview", "preview": "public preview", "aperçu public": "public preview",
                  "private preview": "private preview", "beta": "beta", "bêta": "beta", "public beta": "beta",
                  "deprecated": "deprecated", "retired": "retired", "unknown": "unknown"}
CLAIM_KINDS = ("feature", "run", "figure", "context")
CLAIM_STATUS = ("planned", "verified", "rejected")
DEVIATION_KINDS = ("staging", "action", "omission", "substitution")
APPROVALS = ("brief", "user", "thierry", "autopilot", "pending")  # "thierry": former name of "user", still read
ACTION_STATES = ("planned", "done", "reverted")
PITCH = ("problem", "capability", "proof", "value", "question")
SCENE_TYPES = ("hook", "clip", "text", "data", "outro")
SLIDES = {"hook", "text", "data", "outro"}
STEP_KINDS = ("show", "context")
ORIGINS = ("brief", "deduced", "user", "thierry", "narrative")  # "thierry": former name of "user", still read
DISCLOSE_WHERE = ("footer", "caption", "headline", "narration", "any")
TEXT_FIELDS = ("kicker", "title", "headline", "tagline", "caption", "footnote")
SCENE_KEYS = ("type", "clip", "narration") + TEXT_FIELDS
GITHUB_HOSTS = ("docs.github.com", "github.blog", "blog.github.com", "github.com", "resources.github.com", "githubnext.com",
                "gh.io")
PLACEHOLDER = re.compile(r"\b(?:TBD|TBC|TODO|FIXME|XXX)\b|\?\?\?|(?i:à compléter|à définir|lorem ipsum)")
COVERAGE_MIN = 0.8
MARK_START, MARK_END = "<!-- coherence:start -->", "<!-- coherence:end -->"
FRAMES_DIR = ("build", "coherence")

PITCH_FR = {"problem": "problème", "capability": "capacité", "proof": "preuve", "value": "valeur", "question": "question"}
KIND_FR = {"staging": "mise en scène", "action": "action forte", "omission": "omission", "substitution": "substitution"}
CLAIM_KIND_FR = {"feature": "feature", "run": "fait de la démo", "figure": "chiffre", "context": "contexte"}
CLAIM_STATUS_FR = {"planned": "prévue", "verified": "vérifiée", "rejected": "rejetée"}
APPROVAL_FR = {"brief": "demandé dans le brief", "user": "validé par l'utilisateur", "thierry": "validé par l'utilisateur", "autopilot": "décidé en autopilot",
               "pending": "à valider par l'utilisateur"}
ORIGIN_FR = {"brief": "brief", "deduced": "déduit du scénario", "user": "utilisateur", "thierry": "utilisateur", "narrative": "sources de l'utilisateur"}

_QUOTES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'", "\u00b4": "'", "`": "'", "\u201c": '"', "\u201d": '"',
                         "\u00ab": '"', "\u00bb": '"'})
_SENTENCE = re.compile(r"(?<=[.!?;])\s+|\s*[\r\n]+\s*")
_CONNECTOR = re.compile(r",?\s+(?:puis|ensuite|et enfin|enfin|then|and then|after that|luego|y luego|después|depois|"
                        r"em seguida)\s+", re.I)
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_URL = re.compile(r"^https?://[^\s/]+\S*$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


# ---------- small helpers ----------
def norm(s):
    """Lower case, NFKC, straight quotes, single spaces: for verbatim comparisons that ignore typography."""
    s = unicodedata.normalize("NFKC", str(s or "")).translate(_QUOTES)
    return re.sub(r"\s+", " ", s).strip().lower()


def as_list(v):
    if v is None or v == "":
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def text_list(v, sep=r"[\r\n]+"):
    """Brief field filled by the canvas: a list, or a text with one item per line."""
    if v is None:
        return []
    if isinstance(v, str):
        return [x.strip(" -•\t") for x in re.split(sep, v) if x.strip(" -•\t")]
    return [x for x in v if x not in (None, "")]


def field_text(v):
    return str((v.get("text") if isinstance(v, dict) else v) or "").strip()


def field_origin(v):
    return v.get("origin") if isinstance(v, dict) else None


def slug(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:32]


def date_fr(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(iso or ""))
    return f"{m.group(3)}/{m.group(2)}/{m.group(1)}" if m else str(iso or "")


def canon_status(s):
    return STATUS_ALIASES.get(norm(s))


def split_scenario(text):
    """Steps proposed by init: sentences, split again on « puis » / « then »... (verbatim pieces)."""
    out = []
    for sentence in sentences(text):
        for piece in _CONNECTOR.split(sentence):
            piece = piece.strip()
            if re.search(r"\w", piece):
                out.append(piece)
    return out


def sentences(text):
    out = []
    for s in _SENTENCE.split(text or ""):
        s = _BULLET.sub("", s).strip()
        if re.search(r"\w", s):
            out.append(s)
    return out


def coverage(sentence, quotes):
    """Share of the letters and digits of sentence that belong to one of the quotes (verbatim, typography ignored)."""
    s = norm(sentence)
    mask = [False] * len(s)
    for q in quotes:
        q = norm(q).strip(" .;:,!?")
        if len(q) < 3:
            continue
        start = s.find(q)
        while start >= 0:
            for i in range(start, start + len(q)):
                mask[i] = True
            start = s.find(q, start + 1)
    alnum = [i for i, ch in enumerate(s) if ch.isalnum()]
    return sum(1 for i in alnum if mask[i]) / len(alnum) if alnum else 1.0


def expect_match(expected, ocr_lines):
    """(found, score): expected on-screen text in the OCR of a scene; exact, else a close window of words."""
    joined = norm(" ".join(ocr_lines))
    target_words = re.findall(r"[^\W_]+", norm(expected))
    if not target_words:
        return True, 1.0
    if norm(expected) in joined:
        return True, 1.0
    tokens = re.findall(r"[^\W_]+", joined)
    target, n, best = " ".join(target_words), len(target_words), 0.0
    for size in sorted({max(1, n - 1), n, n + 1}):
        for i in range(0, max(1, len(tokens) - size + 1)):
            sm = difflib.SequenceMatcher(None, target, " ".join(tokens[i:i + size]))
            if sm.real_quick_ratio() > best and sm.quick_ratio() > best:
                best = max(best, sm.ratio())
    return best >= 0.85, round(best, 2)


def sheet_path(root):
    return os.path.join(os.path.abspath(root), SHEET)


def load_sheet(root):
    """The sheet, or None when the project has none (ValueError when the JSON is malformed)."""
    path = sheet_path(root)
    return load_json(path) if os.path.exists(path) else None


# ---------- init ----------
def new_sheet(brief):
    scenario = brief.get("scenario") or ""
    proofs = [str(x) for x in text_list(brief.get("proofs"))]
    steps = [{"id": f"E{i}", "quote": q, "origin": "scenario", "kind": "show"} for i, q in enumerate(split_scenario(scenario), 1)]
    steps += [{"id": f"P{i}", "quote": q, "origin": "proofs", "kind": "show"} for i, q in enumerate(proofs, 1)]
    features, seen = [], set()
    for i, f in enumerate(text_list(brief.get("features"), r"[\r\n,;]+"), 1):
        name = str((f.get("name") if isinstance(f, dict) else f) or "").strip()
        fid = slug(name) or f"f{i}"
        while fid in seen:
            fid += "_2"
        seen.add(fid)
        url = (f.get("url") if isinstance(f, dict) else "") or ""
        features.append({"id": fid, "name": name, "origin": "brief", "status": "", "source": {"url": url, "date": "", "quote": ""}})
    narrative = []
    for i, n in enumerate(text_list(brief.get("narrative_sources")), 1):
        ref = n.get("ref") if isinstance(n, dict) else n
        narrative.append({"id": f"N{i}", "ref": str(ref), "public": bool(n.get("public")) if isinstance(n, dict) else False,
                          "use": (n.get("use") if isinstance(n, dict) else "") or ""})
    km, aud = str(brief.get("key_message") or "").strip(), str(brief.get("audience") or "").strip()
    return {
        "_doc": "Fiche de cohérence (skill github-demo-video, references/coherence.md) : écrite au cadrage, avant toute action "
                "réelle ; contrôlée par python tools/coherence.py lint <projet> --stage plan|storyboard|final.",
        "version": 1, "created": now_iso(), "updated": now_iso(),
        "brief": {"title": brief.get("title", ""), "scenario": scenario, "proofs": proofs,
                  "environments": brief.get("environments") or [], "languages": brief.get("languages") or []},
        "audience": {"text": aud, "origin": "brief" if aud else "deduced"},
        "key_message": {"text": km, "origin": "brief" if km else "deduced"},
        "sales": {"origin": "narrative" if narrative else "deduced", "angle": "", "problem": "", "capability": "", "value": "",
                  "question": "", "link": ""},
        "features": features,
        "steps": steps,
        "scenes": [],
        "claims": [],
        "deviations": [],
        "narrative_sources": narrative,
        "review": {},
    }


def cmd_init(root, force=False):
    brief_path = os.path.join(root, "brief.json")
    if not os.path.exists(brief_path):
        raise SystemExit("no brief.json in " + root)
    path = sheet_path(root)
    if os.path.exists(path) and not force:
        print(f"{path} existe déjà : rien n'est changé (lint signale les écarts avec le brief ; --force pour la recréer)")
        return 0
    if os.path.exists(path):
        os.replace(path, path + ".bak")
    sheet = new_sheet(load_json(brief_path))
    save_json(path, sheet)
    todo = [k for k, v in (("audience", sheet["audience"]), ("key_message", sheet["key_message"])) if not field_text(v)]
    print(f"{path} : {len(sheet['steps'])} étape(s) tirée(s) du brief, {len(sheet['features'])} feature(s) du brief"
          f"{', à déduire : ' + ', '.join(todo) if todo else ''}. À compléter au cadrage (references/coherence.md), puis : "
          f"python coherence.py lint <projet> --stage plan")
    return 0


# ---------- storyboards ----------
class Impl:
    """One storyboard scene (a language, a storyboard key, an index) and the planned scene it implements."""

    def __init__(self, lang, key, index, scene, sb):
        self.lang, self.key, self.index, self.sc, self.sb = lang, key, index, scene, sb
        self.sid = sb.get("id") or key.split(".")[0]
        self.variant = sb.get("variant") or key.partition(".")[2] or None
        self.plan = scene.get("plan")

    @property
    def ref(self):
        return f"{self.lang}/{self.key}#{self.index}"


def storyboard_scenes(p, langs=None):
    """([Impl], [(lang, key, sb)], [problem]) for every storyboard of the project."""
    impls, boards, problems = [], [], []
    for lang in langs or p.languages:
        for key, path in p.storyboards(lang):
            try:
                sb = load_json(path)
            except ValueError as e:
                problems.append(f"{lang}/{key} : storyboard illisible ({e})")
                continue
            boards.append((lang, key, sb))
            for i, sc in enumerate(sb.get("scenes") or []):
                impls.append(Impl(lang, key, i, sc, sb))
    return impls, boards, problems


def by_plan(impls):
    out = {}
    for im in impls:
        if im.plan:
            out.setdefault(im.plan, []).append(im)
    return out


_edits_cache = {}


def edit_for(p, im):
    """Edit decision of a storyboard scene, looked up like build.py (edits/<SID>.json then edits/<SID>.<lang>.json)."""
    key = (p.root, im.sid, im.lang)
    if key not in _edits_cache:
        edits = dict(load_json(p.path("edits", im.sid + ".json"), {}))
        lang_path = p.path("edits", f"{im.sid}.{im.lang}.json")
        if os.path.exists(lang_path):
            edits.update(load_json(lang_path))
        _edits_cache[key] = edits
    return _edits_cache[key].get(str(im.sc.get("edit", im.index))) or {}


def clip_names(sc, edit):
    names = [sc["clip"]] if sc.get("clip") else []
    for seg in edit.get("segments") or []:
        name = seg.get("clip") if isinstance(seg, dict) else (seg[3] if len(seg) > 3 else None)
        if name and name not in names:
            names.append(name)
    return names


def file_sig(path):
    try:
        st = os.stat(path)
        return [st.st_size, int(st.st_mtime)]
    except OSError:
        return None


def is_blind(p, im):
    edit = edit_for(p, im)
    return bool(edit.get("blind")) or any(os.path.exists(os.path.join(p.clips_dir, n) + ".blind.json") for n in clip_names(im.sc, edit))


def scene_fp(p, sheet, pid, impls):
    """Fingerprint of what a review covers: expected proof, expect, claims, and for every implementation the texts,
    the edit decision and the clip files. A verdict whose fingerprint differs is stale."""
    _edits_cache.clear()
    planned = next((s for s in sheet.get("scenes") or [] if s.get("id") == pid), {})
    claims = {c.get("id"): c for c in sheet.get("claims") or []}
    base = {"proof": planned.get("proof"), "expect": as_list(planned.get("expect")), "step": as_list(planned.get("step")),
            "claims": [[cid, (claims.get(cid) or {}).get("text")] for cid in as_list(planned.get("claims"))]}
    rows = []
    for im in sorted(impls, key=lambda m: (m.lang, m.key, m.index)):
        edit = {k: v for k, v in edit_for(p, im).items() if not k.startswith("_")}
        rows.append([im.lang, im.key, im.index, {k: im.sc.get(k) for k in SCENE_KEYS}, edit,
                     {n: file_sig(os.path.join(p.clips_dir, n)) for n in clip_names(im.sc, edit)}])
    return hashlib.sha1(json.dumps([base, rows], sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


# ---------- lint ----------
class Report:
    def __init__(self, stage):
        self.stage, self.errors, self.warnings, self.info = stage, [], [], []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    @property
    def ok(self):
        return not self.errors

    def as_dict(self):
        return {"stage": self.stage, "ok": self.ok, "errors": self.errors, "warnings": self.warnings, "info": self.info,
                "checked": now_iso()}


def source_problems(src, kind):
    """kind: status / feature / context (url + date + quote), run (url or evidence + date), figure (measured: evidence;
    published: url + quote) + date."""
    if not isinstance(src, dict):
        return ["source absente"]
    url, ev, date, quote = (str(src.get(k) or "").strip() for k in ("url", "evidence", "date", "quote"))
    out = []
    if url and not _URL.match(url):
        out.append(f"url invalide « {url} »")
    if not _DATE.match(date):
        out.append("date (AAAA-MM-JJ) manquante")
    elif date[:10] > dt.date.today().isoformat():
        out.append(f"date dans le futur ({date})")
    if kind in ("status", "feature", "context"):
        if not url:
            out.append("url manquante (documentation, changelog)")
        if len(quote) < 10:
            out.append("citation (quote) manquante")
    elif kind == "run" and not (url or ev):
        out.append("preuve manquante (url ou evidence)")
    elif kind == "figure" and not (ev or (url and len(quote) >= 10)):
        out.append("chiffre ni mesuré (evidence) ni publié (url + quote)")
    return out


def github_host(url):
    host = re.sub(r"^https?://", "", str(url or "")).split("/")[0].lower()
    return any(host == h or host.endswith("." + h) for h in GITHUB_HOSTS)


def lexicon_warnings(sheet, rep):
    """Technical terms in English in the French texts of the sheet (warnings: the sheet is not shown in the video)."""
    try:
        from lexicon import Lexicon
        lex = Lexicon()
    except Exception:  # noqa: BLE001 - the lexicon is a convenience here
        return
    texts = [("key_message", field_text(sheet.get("key_message")))]
    texts += [(f"sales.{k}", str(v)) for k, v in (sheet.get("sales") or {}).items() if k != "origin"]
    for sc in sheet.get("scenes") or []:
        texts += [(f"scène {sc.get('id')}.{k}", str(sc.get(k) or "")) for k in ("label", "proof", "action")]
    texts += [(f"affirmation {c.get('id')}", str(c.get("text") or "")) for c in sheet.get("claims") or []]
    for d in sheet.get("deviations") or []:
        texts += [(f"écart {d.get('id')}.{k}", str(d.get(k) or "")) for k in ("what", "why", "undo")]
    for where, text in texts:
        for iss in lex.lint_text(text, "fr"):
            if not iss["use"].startswith("narration:"):
                rep.warn(f"{where} : « {iss['match']} » -> {iss['use']} (lexique)")


def languages(p, sheet, brief):
    if p is not None:
        return p.languages
    return brief.get("languages") or (sheet.get("brief") or {}).get("languages") or ["fr"]


def lint_plan(sheet, brief, rep, langs):
    later = STAGES.index(rep.stage) > 0
    sb_brief = sheet.get("brief") or {}
    scenario = brief.get("scenario") if brief else sb_brief.get("scenario")
    scenario = scenario or sb_brief.get("scenario") or ""
    if brief and norm(brief.get("scenario")) != norm(sb_brief.get("scenario")):
        rep.warn("le scénario du brief a changé depuis la création de la fiche : revoir les étapes")
    proofs = [str(x) for x in (text_list(brief.get("proofs")) if brief else sb_brief.get("proofs") or [])]
    envs = set(brief.get("environments") or sb_brief.get("environments") or [])
    blind_envs = {e.get("id") for e in brief.get("environment_details") or []
                  if e.get("kind") == "app" and e.get("observe", "blind") == "blind"}

    if not field_text(sheet.get("audience")):
        rep.err("public (audience) vide")
    if not field_text(sheet.get("key_message")):
        rep.err("message clé (key_message) vide : le déduire du scénario (origin « deduced ») ou le demander à l'utilisateur")
    for name in ("audience", "key_message"):
        o = field_origin(sheet.get(name))
        if o and o not in ORIGINS:
            rep.err(f"{name}.origin « {o} » (attendu : {', '.join(ORIGINS)})")
    sales = sheet.get("sales") or {}
    for k, label in (("angle", "angle pour ce public"), ("problem", "problème du client"), ("capability", "capacité GitHub"),
                     ("value", "valeur pour le client"), ("question", "question au client"),
                     ("link", "lien entre la question et le message clé")):
        if not str(sales.get(k) or "").strip():
            rep.err(f"arc de vente : {label} (sales.{k}) vide")
    if sales.get("question") and "?" not in str(sales["question"]):
        rep.warn("sales.question n'est pas une question (pas de « ? »)")
    for k in ("key_message",):
        if PLACEHOLDER.search(field_text(sheet.get(k))):
            rep.err(f"{k} : texte provisoire")

    narrative = {}
    for n in sheet.get("narrative_sources") or []:
        if not n.get("id") or not n.get("ref"):
            rep.err("narrative_sources : chaque source a un id et une référence (ref : chemin local ou URL)")
            continue
        narrative[n["id"]] = n

    features = {}
    for f in sheet.get("features") or []:
        fid = f.get("id")
        if not fid or fid in features:
            rep.err(f"feature sans id ou id en double ({fid!r})")
            continue
        features[fid] = f
        if not str(f.get("name") or "").strip():
            rep.err(f"feature {fid} : nom vide")
        status = canon_status(f.get("status"))
        if status is None:
            rep.err(f"feature {fid} : statut « {f.get('status') or ''} » (attendu : {', '.join(FEATURE_STATUS)}, avec sa source datée)")
        elif status == "unknown":
            if not str(f.get("note") or "").strip():
                rep.err(f"feature {fid} : statut inconnu : écrire pourquoi (note) ; aucune pastille de statut ne sera possible")
            else:
                rep.warn(f"feature {fid} : statut inconnu (« je ne sais pas ») : aucune pastille de statut à l'écran")
        else:
            for pr in source_problems(f.get("source"), "status"):
                rep.err(f"feature {fid} : source du statut : {pr}")
            if (f.get("source") or {}).get("url") and not github_host(f["source"]["url"]):
                rep.warn(f"feature {fid} : source du statut hors de GitHub ({f['source']['url']})")
        if f.get("shown") is False and not str(f.get("why") or "").strip():
            rep.err(f"feature {fid} : « shown »: false sans raison (why)")

    claims = {}
    for c in sheet.get("claims") or []:
        cid = c.get("id")
        if not cid or cid in claims:
            rep.err(f"affirmation sans id ou id en double ({cid!r})")
            continue
        claims[cid] = c
        kind, status = c.get("kind"), c.get("status")
        if not str(c.get("text") or "").strip():
            rep.err(f"affirmation {cid} : texte vide")
        if kind not in CLAIM_KINDS:
            rep.err(f"affirmation {cid} : nature « {kind} » (attendu : {', '.join(CLAIM_KINDS)})")
            continue
        if status not in CLAIM_STATUS:
            rep.err(f"affirmation {cid} : statut « {status} » (attendu : {', '.join(CLAIM_STATUS)})")
            continue
        if c.get("feature") and c["feature"] not in features:
            rep.err(f"affirmation {cid} : feature « {c['feature']} » absente de la fiche")
        src = c.get("source") or {}
        if src.get("narrative") and src["narrative"] not in narrative:
            rep.err(f"affirmation {cid} : source de discours « {src['narrative']} » absente de narrative_sources")
        if status == "verified":
            if src.get("narrative") and not src.get("url") and not src.get("evidence"):
                if not (narrative.get(src["narrative"]) or {}).get("public"):
                    rep.warn(f"affirmation {cid} : seulement une source interne ({src['narrative']}) : ne pas la dire dans la vidéo")
                continue
            for pr in source_problems(src, kind):
                rep.err(f"affirmation {cid} ({CLAIM_KIND_FR[kind]}) : {pr}")
            if kind == "feature" and src.get("url") and not github_host(src["url"]):
                rep.warn(f"affirmation {cid} : source hors de GitHub pour une feature GitHub ({src['url']})")
        elif status == "planned":
            if kind in ("feature", "context"):
                rep.err(f"affirmation {cid} ({CLAIM_KIND_FR[kind]}) : à sourcer dès le cadrage (url, date, citation)")
            elif not str(c.get("expected") or "").strip():
                rep.err(f"affirmation {cid} : preuve attendue (expected) manquante")

    deviations = {}
    for d in sheet.get("deviations") or []:
        did, kind = d.get("id"), d.get("kind")
        if not did or did in deviations:
            rep.err(f"écart sans id ou id en double ({did!r})")
            continue
        deviations[did] = d
        if kind not in DEVIATION_KINDS:
            rep.err(f"écart {did} : nature « {kind} » (attendu : {', '.join(DEVIATION_KINDS)})")
            continue
        for k, label in (("what", "quoi"), ("why", "pourquoi")):
            if not str(d.get(k) or "").strip():
                rep.err(f"écart {did} : « {label} » ({k}) vide")
        approval = d.get("approval")
        if approval not in APPROVALS:
            rep.err(f"écart {did} : décision « {approval} » (attendu : {', '.join(APPROVALS)})")
        elif approval == "pending":
            (rep.err if later else rep.warn)(
                f"écart {did} ({KIND_FR[kind]}) à valider par l'utilisateur (mode plan) ; en autopilot : approval « autopilot », à signaler")
        disclose = d.get("disclose") or {}
        texts = disclose.get("text") or {}
        if kind == "staging":
            missing = [lang for lang in langs if not str(texts.get(lang) or "").strip()]
            if missing:
                rep.err(f"écart {did} (mise en scène) : à dire dans la vidéo : disclose.text manquant pour {', '.join(missing)}")
        for w in as_list(disclose.get("where")):
            if w not in DISCLOSE_WHERE:
                rep.err(f"écart {did} : disclose.where « {w} » (attendu : {', '.join(DISCLOSE_WHERE)})")
        if kind == "action":
            if not isinstance(d.get("reversible"), bool):
                rep.err(f"écart {did} (action forte) : reversible (true/false) manquant")
            elif d["reversible"] and not str(d.get("undo") or "").strip():
                rep.err(f"écart {did} (action forte temporaire) : comment l'annuler (undo) manquant")
            if d.get("state", "planned") not in ACTION_STATES:
                rep.err(f"écart {did} : state « {d.get('state')} » (attendu : {', '.join(ACTION_STATES)})")
        for cid in as_list(d.get("claims")):
            if cid not in claims:
                rep.err(f"écart {did} : affirmation {cid} absente")

    steps = {}
    scen_n, proofs_n = norm(scenario), [norm(x) for x in proofs]
    for s in sheet.get("steps") or []:
        sid = s.get("id")
        if not sid or sid in steps:
            rep.err(f"étape sans id ou id en double ({sid!r})")
            continue
        steps[sid] = s
        q = norm(s.get("quote")).strip(" .;:,!?")
        origin = s.get("origin", "scenario")
        if not q:
            rep.err(f"étape {sid} : citation (quote) vide")
        elif origin == "proofs":
            if not any(q in x for x in proofs_n):
                rep.err(f"étape {sid} : citation introuvable dans les preuves du brief (proofs) : « {s.get('quote')} »")
        elif q not in scen_n:
            rep.err(f"étape {sid} : citation introuvable dans le scénario (à copier mot pour mot) : « {s.get('quote')} »")
        if s.get("kind", "show") not in STEP_KINDS:
            rep.err(f"étape {sid} : kind « {s.get('kind')} » (attendu : {', '.join(STEP_KINDS)})")
        if s.get("deviation") and s["deviation"] not in deviations:
            rep.err(f"étape {sid} : écart « {s['deviation']} » absent de deviations")
    quotes = [s.get("quote") for s in steps.values() if s.get("origin", "scenario") == "scenario"]
    for sentence in sentences(scenario):
        cov = coverage(sentence, quotes)
        if cov < COVERAGE_MIN:
            rep.err(f"scénario : phrase sans étape ({int(cov * 100)} % citée) : « {sentence} »")
    pquotes = [s.get("quote") for s in steps.values() if s.get("origin") == "proofs"]
    for proof in proofs:
        if coverage(proof, pquotes) < COVERAGE_MIN:
            rep.err(f"preuve demandée dans le brief sans étape : « {proof} »")

    planned = {}
    for sc in sheet.get("scenes") or []:
        pid, typ = sc.get("id"), sc.get("type")
        if not pid or pid in planned:
            rep.err(f"scène prévue sans id ou id en double ({pid!r})")
            continue
        planned[pid] = sc
        if typ not in SCENE_TYPES:
            rep.err(f"scène {pid} : type « {typ} » (attendu : {', '.join(SCENE_TYPES)})")
        pitch = as_list(sc.get("pitch"))
        if not pitch:
            rep.err(f"scène {pid} : rôle dans l'arc de vente (pitch) manquant ({', '.join(PITCH)})")
        for x in pitch:
            if x not in PITCH:
                rep.err(f"scène {pid} : pitch « {x} » (attendu : {', '.join(PITCH)})")
        for x in as_list(sc.get("step")):
            if x not in steps:
                rep.err(f"scène {pid} : étape « {x} » absente de steps")
        for x in as_list(sc.get("feature")):
            if x not in features:
                rep.err(f"scène {pid} : feature « {x} » absente de features")
        for x in as_list(sc.get("claims")):
            if x not in claims:
                rep.err(f"scène {pid} : affirmation « {x} » absente de claims")
        if sc.get("dropped"):
            d = deviations.get(sc["dropped"])
            if not d or d.get("kind") not in ("omission", "substitution"):
                rep.err(f"scène {pid} : dropped doit renvoyer à un écart de nature omission ou substitution")
        if typ == "clip":
            for k, label in (("proof", "preuve visible attendue"), ("action", "action réelle qui la produit")):
                if not str(sc.get(k) or "").strip():
                    rep.err(f"scène {pid} : {label} ({k}) vide")
            env = sc.get("env")
            if not env:
                rep.err(f"scène {pid} : environnement (env) vide")
            elif envs and env not in envs:
                rep.err(f"scène {pid} : environnement « {env} » hors du brief ({', '.join(sorted(envs))})")
            if not as_list(sc.get("expect")) and env not in blind_envs:
                rep.warn(f"scène {pid} : aucun texte attendu à l'écran (expect) : la relecture n'aura pas de contrôle OCR")
            if not as_list(sc.get("step")) and not sc.get("dropped"):
                rep.warn(f"scène {pid} : scène filmée sans étape du scénario (ajoutée : la relier à l'arc de vente)")
        if typ == "data" and not any((claims.get(c) or {}).get("kind") == "figure" for c in as_list(sc.get("claims"))):
            rep.err(f"scène {pid} : scène de chiffres sans affirmation de nature « figure »")
    if not planned:
        rep.err("aucune scène prévue (scenes)")
    if not features:
        rep.err("aucune feature GitHub dans la fiche (features)")

    live = [sc for sc in planned.values() if not sc.get("dropped")]
    for sid, s in steps.items():
        shown = [sc for sc in live if sid in as_list(sc.get("step"))]
        if s.get("kind", "show") == "show":
            shown = [sc for sc in shown if sc.get("type") == "clip"]
        if not shown and not s.get("deviation"):
            what = "aucune scène filmée ne la montre" if s.get("kind", "show") == "show" else "aucune scène ne la porte"
            rep.err(f"étape {sid} : {what} (« {s.get('quote')} ») ; sinon déclarer l'écart (deviation)")
    for fid, f in features.items():
        if f.get("shown", True) is not False and not any(fid in as_list(sc.get("feature")) for sc in live if sc.get("type") == "clip"):
            rep.err(f"feature {fid} : aucune scène filmée ne la montre (ou « shown »: false + why)")
    roles = {x for sc in live for x in as_list(sc.get("pitch"))}
    for r in PITCH:
        if r not in roles:
            rep.err(f"arc de vente : aucune scène ne porte « {PITCH_FR[r]} » (pitch {r})")
    used = {c for sc in live for c in as_list(sc.get("claims"))} | {c for d in deviations.values() for c in as_list(d.get("claims"))}
    for cid in claims:
        if cid not in used:
            rep.warn(f"affirmation {cid} : utilisée par aucune scène ni aucun écart")
    rep.info.append(f"{len(steps)} étape(s), {len(planned)} scène(s) prévue(s), {len(claims)} affirmation(s) "
                    f"({sum(1 for c in claims.values() if c.get('status') == 'verified')} vérifiée(s)), {len(deviations)} écart(s)")
    return {"features": features, "claims": claims, "steps": steps, "planned": planned, "deviations": deviations,
            "narrative": narrative}


def scene_texts(sc):
    out = [("narration", sc.get("narration") or "")] + [(k, sc.get(k) or "") for k in TEXT_FIELDS]
    out += [("pill", x) for x in sc.get("pills") or []]
    out += [("bullet", x) for x in (sc.get("bullets") or sc.get("points") or [])]
    for r in sc.get("rows") or []:
        out += [("row." + k, str(r.get(k) or "")) for k in ("label", "value", "note")]
    return out


def feature_by_name(features, name):
    n = norm(name)
    for f in features.values():
        if n == norm(f.get("name")) or n in (norm(a) for a in as_list(f.get("aliases"))):
            return f
    return None


def disclosed(sb, where, text):
    t = norm(text).strip(" .")
    wh = as_list(where) or ["any"]
    fields = [sb.get("footer")] if ("footer" in wh or "any" in wh) else []
    for sc in sb.get("scenes") or []:
        keys = ("narration",) + TEXT_FIELDS if "any" in wh else [w for w in wh if w != "footer"]
        fields += [sc.get(k) for k in keys]
    return bool(t) and any(t in norm(f) for f in fields if f)


def lint_storyboards(p, sheet, ctx, rep):
    planned, claims, features, narrative = ctx["planned"], ctx["claims"], ctx["features"], ctx["narrative"]
    impls, boards, problems = storyboard_scenes(p)
    for pr in problems:
        rep.err(pr)
    langs = p.languages
    for lang in langs:
        if not any(b[0] == lang for b in boards):
            rep.err(f"aucun storyboard {lang} (storyboards/{lang}/)")
    structure = {}
    for lang, key, sb in boards:
        structure.setdefault(key, {})[lang] = [sc.get("plan") for sc in sb.get("scenes") or []]
        if PLACEHOLDER.search(sb.get("footer") or ""):
            rep.err(f"{lang}/{key} : texte provisoire dans le footer")
    for im in impls:
        sc, where = im.sc, im.ref
        if not im.plan:
            rep.err(f"{where} : pas de champ « plan » (id de la scène prévue dans la fiche)")
            continue
        ps = planned.get(im.plan)
        if not ps:
            rep.err(f"{where} : plan « {im.plan} » absent de la fiche")
            continue
        if ps.get("type") != sc.get("type"):
            rep.err(f"{where} : type {sc.get('type')} ≠ {ps.get('type')} prévu pour « {im.plan} »")
        for field, text in scene_texts(sc):
            m = PLACEHOLDER.search(text)
            if m:
                rep.err(f"{where} : texte provisoire dans {field} : « {m.group(0)} »")
        for cid in as_list(ps.get("claims")):
            c = claims.get(cid)
            if not c:
                continue
            if c.get("status") != "verified":
                rep.err(f"{where} ({im.plan}) : affirmation {cid} {CLAIM_STATUS_FR.get(c.get('status'), c.get('status'))} : « {c.get('text')} » ; "
                        "la dire seulement une fois vraie et sourcée (ou la retirer de la scène)")
            else:
                src = c.get("source") or {}
                internal = src.get("narrative") and not (narrative.get(src["narrative"]) or {}).get("public")
                if internal and not src.get("url") and not src.get("evidence"):
                    rep.err(f"{where} ({im.plan}) : affirmation {cid} sourcée seulement par une source interne ({src['narrative']})")
        for pill in sc.get("pills") or []:
            i = pill.find(" · ")
            if i < 0:
                continue
            name, shown_status = pill[:i], pill[i + 3:]
            status = canon_status(shown_status)
            if status is None:
                rep.warn(f"{where} : pastille « {pill} » : « {shown_status} » n'est pas un statut connu")
                continue
            f = feature_by_name(features, name)
            if not f:
                rep.err(f"{where} : pastille de statut « {pill} » : feature « {name} » absente de la fiche (features)")
            elif canon_status(f.get("status")) in (None, "unknown"):
                rep.err(f"{where} : pastille « {pill} » : statut de « {name} » non sourcé dans la fiche")
            elif canon_status(f.get("status")) != status:
                rep.err(f"{where} : pastille « {pill} » : la fiche donne « {f.get('status')} » (source datée)")
        if sc.get("type") == "data" and not str(sc.get("footnote") or "").strip():
            rep.err(f"{where} : scène de chiffres sans source à l'écran (footnote)")
    for key, by_lang in structure.items():
        if len({tuple(v) for v in by_lang.values()}) > 1:
            rep.err(f"{key} : scènes différentes selon la langue ({' ; '.join(f'{l} : {len(v)} scènes' for l, v in by_lang.items())})")
        absent = [lang for lang in langs if lang not in by_lang]
        if absent:
            rep.err(f"{key} : storyboard absent en {', '.join(absent)}")
    for lang, key, sb in boards:
        if sb.get("variant") or "." in key:
            continue
        ids = [sc.get("plan") for sc in sb.get("scenes") or []]
        if not ids:
            continue
        roles = {x for pid in ids if pid in planned for x in as_list(planned[pid].get("pitch"))}
        for r in PITCH:
            if r not in roles:
                rep.err(f"{lang}/{key} : aucune scène ne porte « {PITCH_FR[r]} » (arc de vente)")
        if ids[-1] in planned and "question" not in as_list(planned[ids[-1]].get("pitch")):
            rep.err(f"{lang}/{key} : la vidéo ne finit pas sur la question au client (pitch « question » de la dernière scène)")
        if ids[0] in planned and "problem" not in as_list(planned[ids[0]].get("pitch")):
            rep.warn(f"{lang}/{key} : la vidéo ne s'ouvre pas sur le problème du client")
        last = (sb.get("scenes") or [{}])[-1]
        if "?" not in (last.get("narration") or "") + (last.get("title") or ""):
            rep.warn(f"{lang}/{key} : la dernière scène ne pose pas de question (« ? »)")
    groups = by_plan(impls)
    for pid, ps in planned.items():
        if ps.get("dropped"):
            continue
        present = {im.lang for im in groups.get(pid, [])}
        for lang in langs:
            if lang not in present and not (ps.get("type") in SLIDES and p.cfg.get("slides") is False):
                rep.err(f"scène prévue « {pid} » absente des storyboards {lang} (ou écart déclaré : dropped)")
    for did, d in ctx["deviations"].items():
        disclose = d.get("disclose") or {}
        texts = disclose.get("text") or {}
        for lang in langs:
            if not texts.get(lang):
                continue
            for blang, key, sb in boards:
                if blang != lang or sb.get("variant") or "." in key:
                    continue
                if disclose.get("sids") and (sb.get("id") or key) not in as_list(disclose.get("sids")):
                    continue
                if not disclosed(sb, disclose.get("where"), texts[lang]):
                    rep.err(f"écart {did} ({KIND_FR.get(d.get('kind'), d.get('kind'))}) : « {texts[lang]} » absent de "
                            f"{lang}/{key} ({', '.join(as_list(disclose.get('where')) or ['any'])})")
    return impls


def lint_final(p, sheet, ctx, impls, rep):
    groups = by_plan(impls)
    review = sheet.get("review") or {}
    reviewed = blind = 0
    for pid, ps in ctx["planned"].items():
        if ps.get("type") != "clip" or ps.get("dropped"):
            continue
        ims = groups.get(pid, [])
        if not ims:
            continue
        pending = [im for im in ims if str(im.sc.get("clip") or "").startswith("PENDING_") or not im.sc.get("clip")]
        if pending:
            rep.err(f"scène {pid} non filmée ({pending[0].ref} : clip {pending[0].sc.get('clip')!r})")
            continue
        missing = sorted({n for im in ims for n in clip_names(im.sc, edit_for(p, im)) if not os.path.exists(os.path.join(p.clips_dir, n))})
        if missing:
            rep.err(f"scène {pid} : clip(s) absent(s) : {', '.join(missing)}")
            continue
        rv, fp = review.get(pid), scene_fp(p, sheet, pid, ims)
        if not rv:
            rep.err(f"scène {pid} : pas de relecture (coherence.py frames, regarder la planche, puis coherence.py verdict <projet> {pid} ok|ko)")
        elif rv.get("verdict") != "ok":
            rep.err(f"scène {pid} : relecture KO ({rv.get('note') or 'sans note'})")
        elif rv.get("fp") != fp:
            rep.err(f"scène {pid} : relecture périmée (narration, texte, preuve, montage ou clip modifiés depuis le verdict du "
                    f"{date_fr(rv.get('at'))}) : relancer frames, puis verdict")
        else:
            reviewed += 1
            blind += rv.get("basis") == "logs"
    for did, d in ctx["deviations"].items():
        if d.get("kind") != "action":
            continue
        if d.get("reversible") and d.get("state") != "reverted" and not str(d.get("keep") or "").strip():
            rep.err(f"écart {did} : action temporaire non annulée ({d.get('undo') or 'undo ?'}) ; state « reverted » une fois "
                    "fait (ou keep + raison)")
        elif d.get("state", "planned") == "planned":
            rep.warn(f"écart {did} : action forte encore « planned » : state « done » si elle a eu lieu")
    rep.info.append(f"{reviewed} scène(s) filmée(s) relue(s) à jour, dont {blind} d'après les logs (prise aveugle)")


def check(root, stage="final"):
    """Report of the sheet of a project at a stage (render.py uses stage "final")."""
    rep = Report(stage)
    root = os.path.abspath(root)
    try:
        sheet = load_sheet(root)
    except ValueError as e:
        rep.err(f"{SHEET} illisible : {e}")
        return rep
    if sheet is None:
        rep.err(f"pas de fiche de cohérence ({SHEET}) : python coherence.py init <projet>, puis la compléter au cadrage")
        return rep
    brief_path = os.path.join(root, "brief.json")
    brief = load_json(brief_path) if os.path.exists(brief_path) else {}
    p = Project(root) if os.path.exists(os.path.join(root, "project.json")) else None
    if STAGES.index(stage) > 0 and p is None:
        rep.err("project.json absent : lancer new_project.py")
        return rep
    ctx = lint_plan(sheet, brief, rep, languages(p, sheet, brief))
    lexicon_warnings(sheet, rep)
    if STAGES.index(stage) > 0:
        _edits_cache.clear()
        impls = lint_storyboards(p, sheet, ctx, rep)
        if stage == "final":
            lint_final(p, sheet, ctx, impls, rep)
    return rep


def summary(report):
    """What render.py and lint write into status.json ("coherence")."""
    d = report if isinstance(report, dict) else report.as_dict()
    return {"ok": d["ok"], "stage": d.get("stage"), "errors": len(d.get("errors", [])), "warnings": len(d.get("warnings", [])),
            "problems": d.get("errors", [])[:12], "checked": d.get("checked") or now_iso()}


def write_status(root, report):
    path = os.path.join(root, "status.json")
    if os.path.exists(path):
        st = load_json(path, {})
        st["coherence"] = summary(report)
        st["updated"] = now_iso()
        save_json(path, st)


def cmd_lint(root, stage, as_json=False):
    rep = check(root, stage)
    write_status(root, rep)
    if as_json:
        print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=1))
    else:
        for e in rep.errors:
            print("ERREUR    " + e)
        for w in rep.warnings:
            print("attention " + w)
        for i in rep.info:
            print("info      " + i)
        print(f"cohérence ({stage}) : {'OK' if rep.ok else str(len(rep.errors)) + ' erreur(s)'}, {len(rep.warnings)} avertissement(s)")
    return 0 if rep.ok else 1


# ---------- table (plan.md) ----------
def cell(s):
    s = " ".join(str(x) for x in s) if isinstance(s, (list, tuple)) else str(s if s is not None else "")
    return s.replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip() or "—"


def source_text(src):
    src = src or {}
    bits = [src.get("url") or src.get("evidence") or (f"source interne {src['narrative']}" if src.get("narrative") else "")]
    if src.get("date"):
        bits.append(f"consultée le {date_fr(src['date'])}" if src.get("url") else date_fr(src["date"]))
    return " · ".join(b for b in bits if b)


def table(root):
    sheet = load_sheet(root) or {}
    rep = check(root, "plan")
    L = ["## Fiche de cohérence", "", f"Contrôle (`coherence.py lint --stage plan`) : "
         f"{'OK' if rep.ok else str(len(rep.errors)) + ' erreur(s)'}, {len(rep.warnings)} avertissement(s).", ""]
    aud, km, sales = sheet.get("audience"), sheet.get("key_message"), sheet.get("sales") or {}
    L.append(f"- **Public** ({ORIGIN_FR.get(field_origin(aud), field_origin(aud) or '?')}) : {field_text(aud) or '—'}")
    L.append(f"- **Message clé** ({ORIGIN_FR.get(field_origin(km), field_origin(km) or '?')}) : {field_text(km) or '—'}")
    L.append(f"- **Angle pour ce public** : {sales.get('angle') or '—'}")
    proof_scenes = [s.get("id") for s in sheet.get("scenes") or [] if "proof" in as_list(s.get("pitch"))]
    L.append(f"- **Arc de vente** ({ORIGIN_FR.get(sales.get('origin'), sales.get('origin') or '?')}) : problème : {sales.get('problem') or '—'} → "
             f"capacité : {sales.get('capability') or '—'} → preuve : scènes {', '.join(proof_scenes) or '—'} → "
             f"valeur : {sales.get('value') or '—'} → question : {sales.get('question') or '—'}")
    L.append(f"- **Lien question ↔ message clé** : {sales.get('link') or '—'}")
    if sheet.get("narrative_sources"):
        L.append("- **Sources du discours** (locales, jamais copiées dans le repository) : "
                 + " ; ".join(f"{n.get('id')} {n.get('ref')}{' (publique)' if n.get('public') else ' (interne)'}" for n in sheet["narrative_sources"]))
    L += ["", "### Features", "", "| Feature | Statut | Source | Montrée |", "|---|---|---|---|"]
    for f in sheet.get("features") or []:
        shown = "oui" if f.get("shown", True) is not False else f"non : {f.get('why') or '?'}"
        status = f.get("status") or "?"
        src = source_text(f.get("source")) if canon_status(status) not in (None, "unknown") else (f.get("note") or "")
        L.append(f"| {cell(f.get('name'))} | {cell(status)} | {cell(src)} | {cell(shown)} |")
    scenes = sheet.get("scenes") or []
    L += ["", "### Étapes du scénario → scènes", "", "| Étape | Citation | Nature | Scènes | Écart |", "|---|---|---|---|---|"]
    for s in sheet.get("steps") or []:
        sc_ids = [x.get("id") for x in scenes if s.get("id") in as_list(x.get("step")) and not x.get("dropped")]
        kind = "à montrer" if s.get("kind", "show") == "show" else "contexte"
        L.append(f"| {cell(s.get('id'))} | {cell(s.get('quote'))} | {kind} | {cell(', '.join(sc_ids))} | {cell(s.get('deviation'))} |")
    L += ["", "### Scènes prévues", "", "| Scène | Type | Étapes | Feature | Arc | Preuve visible attendue | Action réelle | Env. | Affirmations |",
          "|---|---|---|---|---|---|---|---|---|"]
    for x in scenes:
        arc = ", ".join(PITCH_FR.get(r, r) for r in as_list(x.get("pitch")))
        name = f"{x.get('id')}{' (' + x['label'] + ')' if x.get('label') else ''}{' — retirée : ' + x['dropped'] if x.get('dropped') else ''}"
        L.append(f"| {cell(name)} | {cell(x.get('type'))} | {cell(', '.join(as_list(x.get('step'))))} | "
                 f"{cell(', '.join(as_list(x.get('feature'))))} | {cell(arc)} | {cell(x.get('proof'))} | {cell(x.get('action'))} | "
                 f"{cell(x.get('env'))} | {cell(', '.join(as_list(x.get('claims'))))} |")
    L += ["", "### Affirmations", "", "| Id | Affirmation | Nature | Statut | Source, ou preuve attendue |", "|---|---|---|---|---|"]
    for c in sheet.get("claims") or []:
        src = source_text(c.get("source")) if c.get("status") == "verified" else (c.get("expected") or source_text(c.get("source")))
        L.append(f"| {cell(c.get('id'))} | {cell(c.get('text'))} | {cell(CLAIM_KIND_FR.get(c.get('kind'), c.get('kind')))} | "
                 f"{cell(CLAIM_STATUS_FR.get(c.get('status'), c.get('status')))} | {cell(src)} |")
    L += ["", "### Écarts au scénario, mises en scène et actions fortes", "",
          "| Id | Nature | Quoi | Pourquoi | Décision | Dit dans la vidéo | Annulation |", "|---|---|---|---|---|---|---|"]
    for d in sheet.get("deviations") or []:
        disc = d.get("disclose") or {}
        said = "; ".join(f"{lang} : « {t} »" for lang, t in (disc.get("text") or {}).items())
        if said:
            said += f" ({', '.join(as_list(disc.get('where')) or ['any'])})"
        undo = (d.get("undo") or "") + (f" — {d.get('state')}" if d.get("kind") == "action" else "")
        L.append(f"| {cell(d.get('id'))} | {cell(KIND_FR.get(d.get('kind'), d.get('kind')))} | {cell(d.get('what'))} | {cell(d.get('why'))} | "
                 f"{cell(APPROVAL_FR.get(d.get('approval'), d.get('approval')))} | {cell(said)} | {cell(undo if d.get('kind') == 'action' else '')} |")
    review = sheet.get("review") or {}
    if review:
        L += ["", "### Relecture", "", "| Scène | Verdict | Base | Note | Date |", "|---|---|---|---|---|"]
        for pid, rv in review.items():
            base = "logs (prise aveugle)" if rv.get("basis") == "logs" else "images + OCR"
            L.append(f"| {cell(pid)} | {cell(rv.get('verdict'))} | {base} | {cell(rv.get('note'))} | {cell(date_fr(rv.get('at')))} |")
    return "\n".join(L) + "\n"


def cmd_table(root, write=False):
    md = table(root)
    if not write:
        print(md, end="")
        return 0
    path = os.path.join(root, "plan.md")
    block = f"{MARK_START}\n{md}{MARK_END}\n"
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    else:
        text = f"# Cadrage — {((load_sheet(root) or {}).get('brief') or {}).get('title', '')}\n\n"
    if MARK_START in text and MARK_END in text:
        a, b = text.index(MARK_START), text.index(MARK_END) + len(MARK_END)
        text = text[:a] + block.rstrip("\n") + text[b:]
    else:
        text = text.rstrip("\n") + "\n\n" + block
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"{path} : fiche de cohérence écrite entre {MARK_START} et {MARK_END}")
    return 0


# ---------- frames (review material) ----------
def media_groups(p, ims):
    """Implementations sharing the same footage (clip + segments) are reviewed once."""
    groups = {}
    for im in ims:
        edit = edit_for(p, im)
        clip, segs = im.sc.get("clip"), edit.get("segments")
        blind = is_blind(p, im)
        key = json.dumps([clip, segs, blind], sort_keys=True)
        g = groups.setdefault(key, {"clip": clip, "segments": segs, "blind": blind, "impl": [],
                                    "pending": not clip or str(clip).startswith("PENDING_")})
        g["impl"].append(im)
    return list(groups.values())


def source_ranges(p, clip, segments):
    """[(clip file, from_s, to_s)] shown by a scene (the whole clip when there is no edit decision)."""
    if not segments:
        from common import media_duration
        path = os.path.join(p.clips_dir, clip)
        return [(path, 0.0, media_duration(path))]
    out = []
    for seg in segments:
        if isinstance(seg, dict):
            out.append((os.path.join(p.clips_dir, seg.get("clip") or clip), float(seg["freeze"]), float(seg["freeze"])))
        else:
            out.append((os.path.join(p.clips_dir, seg[3] if len(seg) > 3 else clip), float(seg[0]), float(seg[1])))
    return out


def display_times(ranges):
    """The first and the last moment shown (one frame when they are close)."""
    (p0, a0, b0), (p1, a1, b1) = ranges[0], ranges[-1]
    first = (p0, a0 + min(0.5, (b0 - a0) / 3))
    last = (p1, max(a1, b1 - min(0.3, (b1 - a1) / 3)))
    return [last] if first[0] == last[0] and abs(first[1] - last[1]) < 1.0 else [first, last]


def take_info(p, clip, sid, index):
    """What the logs say about a blind scene: the take report written by desktop_take.py cut."""
    d = p.path("takes")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not f.endswith(".report.json"):
            continue
        r = load_json(os.path.join(d, f), {})
        if os.path.basename((r.get("clip") or {}).get("file") or "") != clip:
            continue
        steps = [s for s in r.get("steps") or [] if s.get("storyboard") == sid and str(s.get("scene")) == str(index)]
        if not steps:
            continue
        spans = [(s.get("rec_from", 0), s.get("rec_to", 0)) for s in steps]
        msgs = [m.get("text") for m in r.get("messages") or [] if any(a - 1 <= m.get("rec_s", -99) <= b + 1 for a, b in spans)]
        return {"report": os.path.join("takes", f), "take": r.get("take"), "lang": r.get("lang"),
                "prompt": (r.get("prompt") or {}).get("text"),
                "steps": [{"label": s.get("label"), "anchor": s.get("anchor"), "seconds": s.get("seconds")} for s in steps],
                "messages": msgs[:8], "warnings": r.get("warnings") or []}
    return None


def analyze_group(p, group, out_dir, pid, n, step):
    """Frames (PNG) and OCR lines of the footage of a non-blind group (ffmpeg + Windows OCR)."""
    import subprocess
    from common import ffmpeg_exe
    from ocr import iter_frames, ocr_image
    ranges = source_ranges(p, group["clip"], group["segments"])
    total = sum(max(0.1, b - a) for _, a, b in ranges)
    step = max(step, total / 40.0)
    lines, seen = [], set()
    for path, a, b in ranges:
        for _, img in iter_frames(path, step, a, max(b, a + 0.1)):
            for line in ocr_image(img):
                k = norm(line)
                if k and k not in seen:
                    seen.add(k)
                    lines.append(line)
    frames = []
    for k, (path, t) in enumerate(display_times(ranges), 1):
        out = os.path.join(out_dir, f"{pid}_{n}_{k}.png")
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", out], check=True)
        frames.append(out)
    return {"frames": frames, "ocr": lines}


def draw_sheets(entries, out_dir, prefix="review_"):
    """Contact sheets: frames of each filmed scene above its texts, 2 scenes per image. entries: [(scene id, entry)];
    returns [(path, [scene ids])]."""
    from PIL import Image, ImageDraw, ImageFont

    def font(name, size):
        try:
            return ImageFont.truetype(os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", name), size)
        except OSError:
            return ImageFont.load_default()

    regular, bold = font("segoeui.ttf", 22), font("segoeuib.ttf", 24)
    W, GREEN, TEXT, WARN = 1920, (94, 236, 131), (232, 232, 232), (255, 166, 87)
    scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    def wrap(text, f, width):
        out, line = [], ""
        for word in str(text).split(" "):
            cand = (line + " " + word).strip()
            if scratch.textlength(cand, font=f) <= width or not line:
                line = cand
            else:
                out.append(line)
                line = word
        return out + ([line] if line else [])

    blocks = []
    for pid, e in entries:
        imgs = [Image.open(f).convert("RGB") for g in e["groups"] for f in g.get("frames", [])][:2]
        thumbs = [im.resize((950, int(im.height * 950 / im.width)), Image.LANCZOS) for im in imgs]
        fh = max((t.height for t in thumbs), default=0)
        lines = []
        for text, color, f in e["lines"]:
            fobj = bold if f == "bold" else regular
            lines += [(x, color, fobj) for x in wrap(text, fobj, W - 40)]
        h = fh + 16 + 32 * len(lines) + 24
        block = Image.new("RGB", (W, h), (24, 26, 30))
        for k, t in enumerate(thumbs):
            block.paste(t, (k * 970, 8))
        d = ImageDraw.Draw(block)
        y = fh + 16
        for text, color, fobj in lines:
            d.text((20, y), text, fill={"green": GREEN, "warn": WARN}.get(color, TEXT), font=fobj)
            y += 32
        blocks.append((pid, block))
    out = []
    for n in range(0, len(blocks), 2):
        pair = blocks[n:n + 2]
        sheet = Image.new("RGB", (W, sum(b.height for _, b in pair) + 12 * (len(pair) - 1)), (60, 60, 60))
        y = 0
        for _, b in pair:
            sheet.paste(b, (0, y))
            y += b.height + 12
        path = os.path.join(out_dir, f"{prefix}{n // 2 + 1:02d}.jpg")
        sheet.save(path, quality=88)
        out.append((path, [pid for pid, _ in pair]))
    return out


def ranges_text(g):
    spans = ", ".join(f"{a:g} s (pause)" if a == b else f"{a:g}–{b:g} s" for _, a, b in g.get("ranges") or [])
    return f"{g['clip']} [{spans}]" if spans else str(g["clip"])


def entry_lines(pid, ps, e, steps, claims):
    """Texts printed under the frames of a scene, and in frames.md."""
    label = f" · {ps['label']}" if ps.get("label") else ""
    out = [(f"{pid}{label} — {', '.join(e['impl'])} — " + " ; ".join(ranges_text(g) for g in e["groups"]), "green", "bold")]
    st = "; ".join(f"{s} « {(steps.get(s) or {}).get('quote', '?')} »" for s in as_list(ps.get("step"))) or "—"
    out.append((f"Étape(s) : {st} · arc : {', '.join(PITCH_FR.get(r, r) for r in as_list(ps.get('pitch')))} · "
                f"feature : {', '.join(as_list(ps.get('feature'))) or '—'}", "text", "regular"))
    out.append((f"Preuve attendue : {ps.get('proof') or '—'}", "text", "regular"))
    if e.get("blind"):
        out.append(("Prise aveugle de l'app : ni image ni OCR ; relecture d'après les logs (voir frames.md)", "warn", "regular"))
    elif e["expect"]:
        out.append(("À l'écran (OCR) : " + " · ".join(f"{'[OK]' if x['found'] else '[ABSENT]'} {x['text']}" for x in e["expect"]),
                    "text" if all(x["found"] for x in e["expect"]) else "warn", "regular"))
    for lang, texts in e["texts"].items():
        shown = " · ".join(t for t in (texts.get("kicker"), texts.get("headline"), texts.get("caption")) if t)
        out.append((f"Texte à l'écran ({lang}) : {shown or '—'}", "text", "regular"))
        out.append((f"Narration ({lang}) : {texts.get('narration') or '—'}", "text", "regular"))
    for cid in as_list(ps.get("claims")):
        c = claims.get(cid) or {}
        status = CLAIM_STATUS_FR.get(c.get("status"), c.get("status"))
        out.append((f"Affirmation {cid} [{status}] : {c.get('text', '?')}", "text" if c.get("status") == "verified" else "warn", "regular"))
    return out


def cmd_frames(root, scenes=None, langs=None, step=2.0, dry_run=False):
    p = Project(root)
    sheet = load_sheet(root)
    if sheet is None:
        raise SystemExit(f"pas de {SHEET} : coherence.py init")
    _edits_cache.clear()
    impls, _, problems = storyboard_scenes(p, langs)
    for pr in problems:
        print("! " + pr)
    groups_by_plan = by_plan(impls)
    every_lang = by_plan(storyboard_scenes(p)[0]) if langs else groups_by_plan  # the fingerprint covers every language
    planned = {s.get("id"): s for s in sheet.get("scenes") or []}
    steps = {s.get("id"): s for s in sheet.get("steps") or []}
    claims = {c.get("id"): c for c in sheet.get("claims") or []}
    out_dir = p.path(*FRAMES_DIR)
    index_path = os.path.join(out_dir, "frames.json")
    index = load_json(index_path, {}) if os.path.exists(index_path) and scenes else {}
    index.setdefault("scenes", {})
    todo = [pid for pid, ps in planned.items() if ps.get("type") == "clip" and not ps.get("dropped") and (not scenes or pid in scenes)]
    if not dry_run:
        os.makedirs(out_dir, exist_ok=True)
        if not scenes:  # full run: images of a previous run would mislead
            for f in os.listdir(out_dir):
                if (f.startswith("review_") and f.endswith(".jpg")) or f.endswith(".png"):
                    os.remove(os.path.join(out_dir, f))
    entries = []
    for pid in todo:
        ps, ims = planned[pid], groups_by_plan.get(pid, [])
        if not ims:
            print(f"{pid} : absente des storyboards")
            continue
        e = {"label": ps.get("label"), "fp": scene_fp(p, sheet, pid, every_lang.get(pid, [])), "impl": [im.ref for im in ims], "groups": [],
             "blind": False, "pending": False, "texts": {}, "expect": [], "created": now_iso()}
        for im in ims:
            e["texts"].setdefault(im.lang, {k: im.sc.get(k) for k in ("kicker", "headline", "caption", "narration")})
        ocr = []
        for n, g in enumerate(media_groups(p, ims), 1):
            info = {"clip": g["clip"], "impl": [im.ref for im in g["impl"]], "blind": g["blind"], "pending": g["pending"]}
            if g["pending"]:
                e["pending"] = True
            elif g["blind"]:
                e["blind"] = True
                im0 = g["impl"][0]
                info["take"] = take_info(p, g["clip"], im0.sid, im0.index)
            else:
                rng = source_ranges(p, g["clip"], g["segments"]) if not dry_run or g["segments"] else []
                info["ranges"] = [[os.path.basename(x), round(a, 2), round(b, 2)] for x, a, b in rng]
                if not dry_run:
                    info.update(analyze_group(p, g, out_dir, pid, n, step))
                    ocr += info["ocr"]
            e["groups"].append(info)
        if not dry_run and not e["blind"] and not e["pending"]:
            for x in as_list(ps.get("expect")):
                found, score = expect_match(x, ocr)
                e["expect"].append({"text": x, "found": found, "score": score})
        e["lines"] = entry_lines(pid, ps, e, steps, claims)
        entries.append((pid, e))
        state = "non filmée" if e["pending"] else ("prise aveugle (logs)" if e["blind"] else
                                                     f"{sum(len(g.get('frames', [])) for g in e['groups'])} image(s), "
                                                     f"{len(ocr)} ligne(s) OCR, attendus {sum(x['found'] for x in e['expect'])}/{len(e['expect'])}")
        print(f"{pid} : {state}")
    if dry_run:
        return 0
    prefix = "review_" + ("" if not scenes else slug("-".join(scenes))[:40] + "_")
    by_pid = dict(entries)
    drawn = [(pid, e) for pid, e in entries if not e["blind"] and not e["pending"] and any(g.get("frames") for g in e["groups"])]
    for path, pids in draw_sheets(drawn, out_dir, prefix):
        for pid in pids:
            by_pid[pid]["sheet"] = os.path.basename(path)
    for pid, e in entries:
        index["scenes"][pid] = {k: v for k, v in e.items() if k != "lines"}
    index["created"] = now_iso()
    index["sheets"] = sorted(f for f in os.listdir(out_dir) if f.startswith("review_") and f.endswith(".jpg"))
    save_json(index_path, index)
    md = []
    for pid, ps in planned.items():
        e = index["scenes"].get(pid)
        if e:
            fresh = e.get("fp") == scene_fp(p, sheet, pid, every_lang.get(pid, []))
            md += frames_md(pid, ps, dict(e, lines=entry_lines(pid, ps, e, steps, claims)), fresh)
    head = ["# Relecture de cohérence", "", f"Projet : {p.root} · {date_fr(index['created'])} {index['created'][11:16]}", "",
            "Pour chaque scène filmée : regarder sa planche (review_*.jpg), vérifier que l'image montre la preuve attendue et que la "
            "narration de chaque langue dit ce qui est à l'écran, puis : python coherence.py verdict <projet> <scène> ok|ko --note \"...\"",
            "", "Planches : " + ", ".join(index["sheets"]), ""]
    with open(os.path.join(out_dir, "frames.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(head + md) + "\n")
    print(f"{os.path.join(out_dir, 'frames.md')} ; planches : {', '.join(os.path.basename(x) for x in index['sheets']) or 'aucune'}")
    return 0


def frames_md(pid, ps, e, fresh=True):
    L = [f"## {pid}{' — ' + ps['label'] if ps.get('label') else ''}", "",
         f"Empreinte {e['fp']} · {', '.join(e['impl'])}{' · planche ' + e['sheet'] if e.get('sheet') else ''}"
         f"{'' if fresh else ' · PÉRIMÉE (la scène a changé) : relancer frames --scenes ' + pid}", ""]
    for text, _, _ in e["lines"][1:]:
        L.append(f"- {text}")
    for g in e["groups"]:
        L.append("")
        if g.get("pending"):
            L.append(f"**{g['clip']}** : non filmée.")
        elif g.get("blind"):
            t = g.get("take") or {}
            L.append(f"**{g['clip']}** (prise aveugle) : {t.get('report') or 'aucun rapport de prise trouvé (takes/*.report.json)'}")
            for s in t.get("steps") or []:
                L.append(f"- étape « {s.get('label')} » : {s.get('anchor')} ({s.get('seconds')} s à l'écran)")
            if t.get("prompt"):
                L.append(f"- prompt de la scène : « {' / '.join(t['prompt'][:400].splitlines())} »")
            for m in t.get("messages") or []:
                L.append(f"- message de la scène : « {' / '.join(m[:300].splitlines())} »")
            for w in t.get("warnings") or []:
                L.append(f"- attention : {w}")
        else:
            L.append(f"**{ranges_text(g)}**")
            L += [f"![{pid}]({os.path.basename(f)})" for f in g.get("frames", [])]
            if g.get("ocr"):
                L += ["", "OCR :", "", "```", *[x for x in g["ocr"][:40]], "```"]
    return L + [""]


# ---------- verdict ----------
def cmd_verdict(root, pid=None, verdict=None, note="", by="agent", list_only=False):
    p = Project(root)
    sheet = load_sheet(root)
    if sheet is None:
        raise SystemExit(f"pas de {SHEET}")
    index = load_json(p.path(*FRAMES_DIR, "frames.json"), {"scenes": {}})
    _edits_cache.clear()
    groups = by_plan(storyboard_scenes(p)[0])
    review = sheet.setdefault("review", {})
    if list_only:
        for x in sheet.get("scenes") or []:
            if x.get("type") != "clip" or x.get("dropped"):
                continue
            rv = review.get(x["id"])
            fresh = rv and rv.get("fp") == scene_fp(p, sheet, x["id"], groups.get(x["id"], []))
            state = "—" if not rv else f"{rv.get('verdict')}{'' if fresh else ' (périmé)'} {date_fr(rv.get('at'))} {rv.get('note') or ''}"
            print(f"{x['id']:24s} {state}")
        return 0
    planned = {x.get("id"): x for x in sheet.get("scenes") or []}
    if pid not in planned:
        raise SystemExit(f"scène « {pid} » absente de la fiche")
    if planned[pid].get("type") != "clip":
        raise SystemExit(f"{pid} n'est pas une scène filmée : pas de relecture d'images")
    e = (index.get("scenes") or {}).get(pid)
    if not e:
        raise SystemExit(f"{pid} : pas encore de planche : python coherence.py frames <projet> --scenes {pid}")
    fp = scene_fp(p, sheet, pid, groups.get(pid, []))
    if e.get("fp") != fp:
        raise SystemExit(f"{pid} a changé depuis la planche du {date_fr(e.get('created'))} (narration, texte, preuve, montage ou clip) : "
                         f"relancer python coherence.py frames <projet> --scenes {pid}, puis regarder la planche")
    if verdict == "ok":
        if e.get("pending"):
            raise SystemExit(f"{pid} n'est pas filmée")
        missing = [x["text"] for x in e.get("expect") or [] if not x.get("found")]
        if missing and not note:
            raise SystemExit(f"{pid} : textes attendus absents de l'OCR ({', '.join(missing)}) : verdict ok seulement avec --note "
                             "(pourquoi la preuve est quand même visible à l'image)")
        if e.get("blind") and not note:
            raise SystemExit(f"{pid} : prise aveugle : --note obligatoire (ce que les logs confirment, ce qui reste à valider par l'utilisateur)")
    elif not note:
        raise SystemExit("--note obligatoire pour un verdict ko (ce qui ne va pas)")
    review[pid] = {"verdict": verdict, "note": note or "", "by": by, "at": now_iso(), "fp": fp,
                   "basis": "logs" if e.get("blind") else "frames", "frames_at": e.get("created")}
    sheet["updated"] = now_iso()
    save_json(sheet_path(root), sheet)
    print(f"{pid} : {verdict} ({review[pid]['basis']}) enregistré dans {SHEET}")
    return 0


# ---------- README of the delivery (render.py) ----------
def readme_lines(root, report=None):
    """« Cohérence » section of README_videos.txt (French). Internal sales sources are never listed."""
    try:
        sheet = load_sheet(root)
    except ValueError:
        sheet = None
    head = "Cohérence (scénario, feature GitHub, discours de vente)"
    if not sheet:
        return [head, "- Pas de fiche de cohérence (coherence.json) : cohérence avec le scénario, la feature et le discours non vérifiée.", ""]
    rep = report if isinstance(report, dict) else (report.as_dict() if report else check(root, "final").as_dict())
    km = sheet.get("key_message")
    lines = [head, f"- Public : {field_text(sheet.get('audience')) or '?'}. Message clé"
                   f"{' (déduit du scénario)' if field_origin(km) == 'deduced' else ''} : {field_text(km) or '?'}"]
    feats = []
    for f in sheet.get("features") or []:
        if canon_status(f.get("status")) in (None, "unknown"):
            feats.append(f"{f.get('name')} : statut inconnu")
        else:
            src = f.get("source") or {}
            feats.append(f"{f.get('name')} · {f.get('status')} (source : {src.get('url')}, consultée le {date_fr(src.get('date'))})")
    if feats:
        lines.append("- Features : " + " ; ".join(feats))
    for d in sheet.get("deviations") or []:
        extra = ", annulée" if d.get("state") == "reverted" else ""
        kind = str(KIND_FR.get(d.get("kind"), d.get("kind") or "écart"))
        lines.append(f"- {kind[:1].upper() + kind[1:]} ({APPROVAL_FR.get(d.get('approval'), d.get('approval'))}{extra}) : {d.get('what')}")
    review = [rv for rv in (sheet.get("review") or {}).values() if rv.get("verdict") == "ok"]
    if rep.get("ok"):
        logs = sum(1 for rv in review if rv.get("basis") == "logs")
        blind = f", dont {logs} d'après les logs (prise aveugle de l'app)" if logs else ""
        lines.append(f"- Fiche vérifiée le {date_fr(rep.get('checked'))} : scènes filmées relues (image, OCR, narration) : "
                     f"{len(review)}{blind}.")
    else:
        errs = rep.get("errors") or []
        lines.append(f"- À vérifier : {len(errs)} problème(s) de cohérence{' ; premier : ' + errs[0] if errs else ''}")
    return lines + [""]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("project")
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("lint")
    s.add_argument("project")
    s.add_argument("--stage", choices=STAGES, default="final")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("table")
    s.add_argument("project")
    s.add_argument("--write", action="store_true")
    s = sub.add_parser("frames")
    s.add_argument("project")
    s.add_argument("--scenes", nargs="*")
    s.add_argument("--lang", nargs="*")
    s.add_argument("--step", type=float, default=2.0)
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("verdict")
    s.add_argument("project")
    s.add_argument("scene", nargs="?")
    s.add_argument("verdict", nargs="?", choices=["ok", "ko"])
    s.add_argument("--note", default="")
    s.add_argument("--by", default="agent", choices=["agent", "user", "thierry"])
    s.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.project)
    if a.cmd == "init":
        return cmd_init(root, a.force)
    if a.cmd == "lint":
        return cmd_lint(root, a.stage, a.json)
    if a.cmd == "table":
        return cmd_table(root, a.write)
    if a.cmd == "frames":
        return cmd_frames(root, a.scenes, a.lang, a.step, a.dry_run)
    if not a.list and (not a.scene or not a.verdict):
        ap.error("verdict: <scene> ok|ko, or --list")
    return cmd_verdict(root, a.scene, a.verdict, a.note, a.by, a.list)


if __name__ == "__main__":
    sys.exit(main())
