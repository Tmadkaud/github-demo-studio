"""Unit tests of the coherence sheet tool (skills/github-demo-video/tools/coherence.py): no network, no media (frames and
OCR are simulated), data in a temporary folder.

  python dev/test_coherence.py

Exit code 1 when a test fails.
"""
import atexit
import contextlib
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "skills", "github-demo-video", "tools")
TEMPLATE = os.path.join(ROOT, "skills", "github-demo-video", "templates", "coherence.example.json")
os.environ["GITHUB_DEMO_STUDIO_HOME"] = tempfile.mkdtemp(prefix="gds-coherence-home-")
atexit.register(shutil.rmtree, os.environ["GITHUB_DEMO_STUDIO_HOME"], True)
sys.dont_write_bytecode = True
sys.path.insert(0, TOOLS)
import coherence as coh  # noqa: E402


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def quiet(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


class Project(unittest.TestCase):
    """A project built from templates/coherence.example.json (brief, project.json, sheet)."""

    langs = ["en"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="gds-coherence-")
        self.root = self.tmp.name
        with open(TEMPLATE, encoding="utf-8") as f:
            self.sheet = json.load(f)
        b = self.sheet["brief"]
        write(self.path("brief.json"), {"id": "test", "title": b["title"], "scenario": b["scenario"], "audience": "CTO",
                                        "languages": self.langs, "environments": ["bassoon"], "slides": True, "voiceover": "with",
                                        "duration_tier": "5"})
        write(self.path("project.json"), {"id": "test", "title": b["title"], "languages": self.langs, "slides": True, "voiceover": "with",
                                          "duration_tier": "5", "clips_dir": "clips", "output_dir": self.path("out")})
        self.save()

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def save(self):
        write(self.path("coherence.json"), self.sheet)

    def errors(self, stage, needle=""):
        return [e for e in coh.check(self.root, stage).errors if needle in e]

    def claim(self, cid):
        return next(c for c in self.sheet["claims"] if c["id"] == cid)

    def deviation(self, did):
        return next(d for d in self.sheet["deviations"] if d["id"] == did)

    def after_actions(self):
        """The real actions are done: every claim is verified with its evidence, deviations approved (autopilot)."""
        for c in self.sheet["claims"]:
            if c["status"] == "planned":
                c["status"] = "verified"
                c["source"] = {"evidence": f"preuve de {c['id']} (API GitHub)", "date": "2026-12-02"}
        for d in self.sheet["deviations"]:
            d["approval"] = "autopilot"
        self.deviation("D2")["state"] = "done"
        self.deviation("D3")["state"] = "reverted"
        self.save()

    def storyboard(self, lang="en"):
        scenes = []
        for ps in self.sheet["scenes"]:
            sc = {"type": ps["type"], "plan": ps["id"], "narration": f"Narration of {ps['id']}."}
            if ps["type"] == "clip":
                sc.update(clip=ps["id"] + ".mp4", kicker="DEMO", headline=ps["label"], caption="Caption")
            elif ps["type"] == "data":
                sc.update(title="Measured on this run", rows=[{"label": "Suggested fix", "value": "1 min"}],
                          footnote="Source: recording of Dec 2, 2026")
            elif ps["type"] == "outro":
                sc.update(title="How many alerts are open?", pills=["CodeQL", "Copilot Autofix · GA"],
                          narration="A question for you: how many alerts are open on your main branches?")
            else:
                sc.update(title="From a CodeQL alert to a reviewed fix")
            scenes.append(sc)
        return {"id": "S1", "lang": lang, "title": "Fix a CodeQL alert", "file": f"S1_{lang.upper()}.mp4",
                "footer": "Real demo on github.com · the Java reservation API was written for this demo · Dec 2, 2026", "scenes": scenes}

    def write_storyboard(self, sb, lang="en", key="S1"):
        write(self.path("storyboards", lang, key + ".json"), sb)

    def film(self):
        """Clips and edit decisions of every filmed scene (dummy files: OCR and frames are simulated)."""
        edits = {}
        for i, ps in enumerate(self.sheet["scenes"]):
            if ps["type"] == "clip":
                os.makedirs(self.path("clips"), exist_ok=True)
                with open(self.path("clips", ps["id"] + ".mp4"), "wb") as f:
                    f.write(b"not a video")
                edits[str(i)] = {"segments": [[0.0, 6.0, 1.0]]}
        write(self.path("edits", "S1.json"), edits)

    def frames(self, ocr=None, scenes=None):
        expected = {ps["id"]: ps.get("expect", []) for ps in self.sheet["scenes"]}
        real = coh.analyze_group, coh.draw_sheets
        coh.analyze_group = lambda p, g, out_dir, pid, n, step: {"frames": [], "ocr": (ocr or {}).get(pid, expected[pid])}
        coh.draw_sheets = lambda entries, out_dir, prefix="review_": []
        try:
            quiet(coh.cmd_frames, self.root, scenes)
        finally:
            coh.analyze_group, coh.draw_sheets = real

    def verdict(self, pid, verdict="ok", note=""):
        return quiet(coh.cmd_verdict, self.root, pid, verdict, note)


class Scenario(unittest.TestCase):
    def test_split_and_coverage(self):
        with open(TEMPLATE, encoding="utf-8") as f:
            scenario = json.load(f)["brief"]["scenario"]
        steps = coh.split_scenario(scenario)
        self.assertEqual(len(steps), 5)
        self.assertEqual(steps[2], "Avec l’Autofix classique, clique sur Generate fix")
        self.assertEqual(steps[3], "Create PR with fix.")
        last = coh.sentences(scenario)[-1]
        self.assertLess(coh.coverage(last, ["Montre la requête désormais paramétrée", "le résultat de CodeQL"]), coh.COVERAGE_MIN)
        self.assertGreaterEqual(coh.coverage(last, ["Montre la requête désormais paramétrée", "le résultat de CodeQL",
                                                    "le test métier qui confirme que la recherche retrouve toujours la bonne réservation"]),
                                coh.COVERAGE_MIN)
        self.assertEqual(coh.coverage("Ouvre l’alerte sur main", ["ouvre l'alerte  sur main"]), 1.0)

    def test_expect_match_tolerates_ocr_noise(self):
        self.assertTrue(coh.expect_match("Generate fix", ["Copilot Autofix", "Generate fix"])[0])
        self.assertTrue(coh.expect_match("Generate fix", ["Generate flx"])[0])
        self.assertTrue(coh.expect_match("ReservationRepository.java", ["src/main/java/ReservationRepository.java:42"])[0])
        self.assertFalse(coh.expect_match("Create PR with fix", ["Generate fix", "Dismiss alert"])[0])


class Init(unittest.TestCase):
    def test_init_from_brief_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="gds-coherence-") as root:
            write(os.path.join(root, "brief.json"), {
                "title": "T", "scenario": "Ouvre l'alerte. Clique sur Generate fix, puis Create PR with fix.", "audience": "CTO",
                "languages": ["fr"], "environments": ["bassoon"], "key_message": "Une alerte devient une pull request.",
                "features": "Copilot Autofix, CodeQL", "proofs": "La requête paramétrée\nLe test métier vert",
                "narrative_sources": ["C:\\pitch\\autofix.pptx"]})
            quiet(coh.cmd_init, root)
            sheet = coh.load_sheet(root)
            self.assertEqual([s["id"] for s in sheet["steps"]], ["E1", "E2", "E3", "P1", "P2"])
            self.assertEqual(sheet["steps"][2]["quote"], "Create PR with fix.")
            self.assertEqual([f["id"] for f in sheet["features"]], ["copilot_autofix", "codeql"])
            self.assertEqual(sheet["key_message"], {"text": "Une alerte devient une pull request.", "origin": "brief"})
            self.assertEqual(sheet["narrative_sources"][0]["public"], False)
            sheet["key_message"]["text"] = "complété par l'agent"
            write(coh.sheet_path(root), sheet)
            quiet(coh.cmd_init, root)
            self.assertEqual(coh.load_sheet(root)["key_message"]["text"], "complété par l'agent")


class Plan(Project):
    def test_template_passes_the_plan_stage(self):
        rep = coh.check(self.root, "plan")
        self.assertEqual(rep.errors, [])
        self.assertTrue(any("à valider par l'utilisateur" in w for w in rep.warnings))

    def test_plan_problems(self):
        base = copy.deepcopy(self.sheet)
        cases = {
            "phrase sans étape": lambda s: s["steps"].pop(),
            "source du statut": lambda s: s["features"][1].update(source={}),
            "à dire dans la vidéo": lambda s: s["deviations"][0].update(disclose={}),
            "message clé": lambda s: s["key_message"].update(text=""),
            "hors du brief": lambda s: s["scenes"][1].update(env="octodemo-prod"),
            "à sourcer dès le cadrage": lambda s: s["claims"][1].update(status="planned"),
            "aucune scène filmée ne la montre": lambda s: s["scenes"][1].update(step=[]) or s["scenes"][2].update(step=["E2"]),
            "reversible": lambda s: s["deviations"][2].pop("reversible"),
            "citation introuvable": lambda s: s["steps"][1].update(quote="Ouvre l'alerte sur la branche develop"),
        }
        for needle, mutate in cases.items():
            with self.subTest(needle):
                self.sheet = copy.deepcopy(base)
                mutate(self.sheet)
                self.save()
                self.assertTrue(self.errors("plan", needle), coh.check(self.root, "plan").errors)

    def test_table_written_once_in_plan_md(self):
        with open(self.path("plan.md"), "w", encoding="utf-8") as f:
            f.write("# Cadrage\n\nNotes de l'agent.\n")
        quiet(coh.cmd_table, self.root, True)
        quiet(coh.cmd_table, self.root, True)
        with open(self.path("plan.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(text.count(coh.MARK_START), 1)
        self.assertIn("Notes de l'agent.", text)
        self.assertIn("| E8 |", text)


class Storyboards(Project):
    def setUp(self):
        super().setUp()
        self.after_actions()
        self.write_storyboard(self.storyboard())

    def test_consistent_storyboard_passes(self):
        self.assertEqual(self.errors("storyboard"), [])

    def test_fact_said_before_it_is_true(self):
        c = self.claim("C3")
        c["status"], c["expected"] = "planned", "URL de l'alerte"
        self.save()
        self.assertTrue(self.errors("storyboard", "affirmation C3 prévue"))

    def test_storyboard_problems(self):
        base = self.storyboard()
        cases = {
            "texte provisoire": lambda sb: sb["scenes"][9]["rows"][0].update(value="TBD"),
            "la fiche donne « GA »": lambda sb: sb["scenes"][10].update(pills=["Copilot Autofix · public preview"]),
            "écart D1": lambda sb: sb.update(footer="Real demo on github.com · Dec 2, 2026"),
            "pas de champ « plan »": lambda sb: sb["scenes"][3].pop("plan"),
            "ne finit pas sur la question": lambda sb: sb["scenes"].pop(),
            "sans source à l'écran": lambda sb: sb["scenes"][9].pop("footnote"),
        }
        for needle, mutate in cases.items():
            with self.subTest(needle):
                sb = copy.deepcopy(base)
                mutate(sb)
                self.write_storyboard(sb)
                self.assertTrue(self.errors("storyboard", needle), coh.check(self.root, "storyboard").errors)


class TwoLanguages(Project):
    langs = ["en", "fr"]

    def test_same_scenes_in_every_language(self):
        self.after_actions()
        self.deviation("D1")["disclose"]["text"]["fr"] = "l'API Java de réservation a été écrite pour la démo"
        self.save()
        self.write_storyboard(self.storyboard("en"), "en")
        fr = self.storyboard("fr")
        fr["footer"] = "Démo réelle sur github.com · l'API Java de réservation a été écrite pour la démo · 02/12/2026"
        self.write_storyboard(fr, "fr")
        self.assertEqual(self.errors("storyboard"), [])
        del fr["scenes"][4]
        self.write_storyboard(fr, "fr")
        self.assertTrue(self.errors("storyboard", "scènes différentes selon la langue"))
        self.assertTrue(self.errors("storyboard", "« generate » absente des storyboards fr"))


class Final(Project):
    def setUp(self):
        super().setUp()
        self.after_actions()
        self.write_storyboard(self.storyboard())
        self.film()

    def clip_ids(self):
        return [ps["id"] for ps in self.sheet["scenes"] if ps["type"] == "clip"]

    def test_review_then_change(self):
        self.assertEqual(len(self.errors("final", "pas de relecture")), len(self.clip_ids()))
        self.frames()
        for pid in self.clip_ids():
            self.verdict(pid)
        self.assertEqual(self.errors("final"), [])
        sb = self.storyboard()
        sb["scenes"][4]["narration"] = "We added Java to its languages."
        self.write_storyboard(sb)
        self.assertTrue(self.errors("final", "generate : relecture périmée"))
        with self.assertRaises(SystemExit):
            self.verdict("generate")
        self.frames(scenes=["generate"])
        self.verdict("generate")
        self.assertEqual(self.errors("final"), [])
        with open(self.path("build", "coherence", "frames.json"), encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)["scenes"]), sorted(self.clip_ids()))
        with open(self.path("build", "coherence", "frames.md"), encoding="utf-8") as f:
            self.assertEqual(f.read().count("\n## "), len(self.clip_ids()))

    def test_missing_proof_needs_a_note(self):
        self.frames(ocr={"generate": ["Assign to Copilot"]})
        with self.assertRaises(SystemExit):
            self.verdict("generate")
        self.verdict("generate", note="bouton lu « Generate flx » à l'image")
        self.assertEqual(coh.load_sheet(self.root)["review"]["generate"]["verdict"], "ok")

    def test_pending_clip_and_temporary_action(self):
        sb = self.storyboard()
        sb["scenes"][2]["clip"] = "PENDING_alert.mp4"
        self.write_storyboard(sb)
        self.deviation("D3")["state"] = "done"
        self.save()
        self.assertTrue(self.errors("final", "scène alert non filmée"))
        self.assertTrue(self.errors("final", "D3 : action temporaire non annulée"))


class Render(Project):
    def test_final_phase_and_readme(self):
        import render
        from common import Project as P
        p = P(self.root)
        self.assertEqual(render.final_phase(p, [], {"ok": False}), "à vérifier")
        self.assertEqual(render.final_phase(p, [], {"ok": True}), "terminé")
        self.assertEqual(render.final_phase(p, [{"qa_ok": False}], {"ok": True}), "à vérifier")
        report = render.coherence_report(p)
        self.assertFalse(report["ok"])
        lines = coh.readme_lines(self.root, report)
        self.assertTrue(any("Copilot Autofix · GA" in x for x in lines))
        self.assertTrue(any(x.startswith("- À vérifier") for x in lines))
        os.remove(self.path("coherence.json"))
        self.assertTrue(any("Pas de fiche" in x for x in coh.readme_lines(self.root)))


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=0).result
    total, bad = result.testsRun, len(result.failures) + len(result.errors)
    print(f"coherence: {total} test(s), {'OK' if not bad else str(bad) + ' failed'}")
    sys.exit(1 if bad else 0)
