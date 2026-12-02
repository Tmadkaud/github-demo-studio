"""Static checks of the repository (no render, no network, nothing written in the checkout).

  python dev/check.py

- skills/*/SKILL.md: YAML frontmatter, name = folder name (lowercase, hyphens), description of 1 to 1024
  characters (Agent Skills specification: beyond that, the skill is no longer listed in new sessions of the
  GitHub Copilot app, seen on 01/12/2026 with 1356 characters);
- every *.json file parses;
- every *.py file compiles (bytecode written to a temporary folder);
- every *.mjs / *.js file passes `node --check`;
- the storyboard templates pass `lexicon.py lint` (technical terms written in English);
- the canvas logic passes its unit tests (`dev/test_launch.mjs`: simulated session, data in a temporary folder);
- the canvas passes its end-to-end test (`dev/e2e_canvas.mjs`: the real extension with a simulated SDK, every tab,
  button and agent action in headless Edge; without Playwright, only the server and the actions).
- the coherence sheet tool passes its unit tests (`dev/test_coherence.py`: no network, no media, temporary folder).
Exit code 1 when a check fails.
"""
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "node_modules", "__pycache__"}
MAX_DESCRIPTION = 1024
failures = []


def files(*exts):
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in sorted(names):
            if n.endswith(exts):
                yield os.path.join(base, n)


def rel(path):
    return os.path.relpath(path, ROOT)


def fail(what, why):
    failures.append(f"{what}: {why}")


def frontmatter(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not m:
        return None
    fields, key, block = {}, None, []
    for line in m.group(1).splitlines():
        top = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", line)
        if top and not line.startswith((" ", "\t")):
            if key is not None:
                fields[key] = " ".join(block).strip()
            key, value = top.group(1), top.group(2).strip()
            block = [] if value in (">", ">-", "|", "|-") else [value.strip("\"'")]
        elif key is not None:
            block.append(line.strip())
    if key is not None:
        fields[key] = " ".join(x for x in block if x).strip()
    return fields


def check_skills():
    skills = os.path.join(ROOT, "skills")
    for name in sorted(os.listdir(skills)) if os.path.isdir(skills) else []:
        path = os.path.join(skills, name, "SKILL.md")
        if not os.path.isfile(path):
            continue
        fm = frontmatter(open(path, encoding="utf-8-sig").read())
        if fm is None:
            fail(rel(path), "no YAML frontmatter")
            continue
        if fm.get("name") != name:
            fail(rel(path), f"name {fm.get('name')!r} differs from the folder name {name!r}")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", fm.get("name") or ""):
            fail(rel(path), "name must be lowercase with hyphens")
        n = len(fm.get("description") or "")
        if not 0 < n <= MAX_DESCRIPTION:
            fail(rel(path), f"description of {n} characters (1 to {MAX_DESCRIPTION})")
        print(f"skill {name}: description {n}/{MAX_DESCRIPTION} characters")


def check_json():
    count = 0
    for path in files(".json"):
        try:
            with open(path, encoding="utf-8-sig") as f:
                json.load(f)
            count += 1
        except Exception as e:
            fail(rel(path), f"invalid JSON ({e})")
    print(f"json: {count} file(s)")


def check_python():
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, path in enumerate(files(".py")):
            try:
                py_compile.compile(path, cfile=os.path.join(tmp, f"{i}.pyc"), doraise=True)
                count += 1
            except py_compile.PyCompileError as e:
                fail(rel(path), e.msg.strip().splitlines()[-1])
    print(f"python: {count} file(s) compiled")


def check_node():
    count = 0
    for path in files(".mjs", ".js"):
        r = subprocess.run(["node", "--check", path], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            fail(rel(path), (r.stderr.strip().splitlines() or ["node --check failed"])[-1])
        else:
            count += 1
    print(f"node: {count} file(s) checked")


def check_lexicon():
    tool = os.path.join(ROOT, "skills", "github-demo-video", "tools", "lexicon.py")
    templates = os.path.join(ROOT, "skills", "github-demo-video", "templates")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, tool, "lint", templates], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    last = (r.stdout.strip().splitlines() or ["no output"])[-1]
    if r.returncode:
        fail("lexicon lint (templates)", r.stdout.strip() or r.stderr.strip())
    print(f"lexicon lint (templates): {last}")


def run_node_test(label, script):
    r = subprocess.run(["node", os.path.join(ROOT, "dev", script)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    last = (r.stdout.strip().splitlines() or ["no output"])[-1]
    if r.returncode:
        fail(f"{label} (dev/{script})", "\n".join(l for l in r.stdout.splitlines() if l.startswith("FAIL")) or r.stderr.strip() or last)
    print(f"{label} (dev/{script}): {last}")


def check_coherence():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "dev", "test_coherence.py")], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    last = (r.stdout.strip().splitlines() or ["no output"])[-1]
    if r.returncode:
        fail("coherence sheet (dev/test_coherence.py)", (r.stderr.strip() or r.stdout.strip())[-3000:])
    print(f"coherence sheet (dev/test_coherence.py): {last}")


def main():
    sys.dont_write_bytecode = True
    check_skills()
    check_json()
    check_python()
    check_node()
    check_lexicon()
    run_node_test("canvas logic", "test_launch.mjs")
    run_node_test("canvas end to end", "e2e_canvas.mjs")
    check_coherence()
    if failures:
        print(f"\n{len(failures)} problem(s):")
        for f in failures:
            print("  - " + f)
        return 1
    print("\nOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
