# Instructions pour les agents (repository github-demo-studio)

Ce repository contient le « Studio démos GitHub » de Thierry Madkaud (SE GitHub, FSI et secteur public, France) :
- `skills/github-demo-video/` : la skill qui produit les vidéos (déroulé dans `SKILL.md`, détails dans `references/`) ;
- `.github/extensions/github-demo-studio/` : le canvas de la GitHub Copilot app ;
- `dev/` : contrôles ; `install.ps1` : installation dans `~/.copilot`.

## Règles

- Langue : documentation, textes du canvas et messages destinés à Thierry en français ; termes techniques gardés en
  anglais (pull request, merge, workflow, canvas, worktree…), jamais traduits (lexique : `skills/github-demo-video/lexicon/`).
- Véracité : rien d'inventé ni d'estimé ; ce qui n'est pas vérifié s'écrit « à vérifier » ou « je ne sais pas ».
- Jamais dans le repository : runs, vidéos, enregistrements, `environments.json`, jetons, profils Edge, données de
  clients. Ils vivent dans `~/.copilot/github-demo-studio/` et `%LOCALAPPDATA%\github-demo-studio\`.
- Aucune UI interne GitHub (barre staff, « Internal only », noms de code) dans les vidéos, captures ou exemples.
- `SKILL.md` : `name` = nom du dossier ; `description` de 1024 caractères au plus (au-delà, la skill n'apparaît plus
  dans les sessions de l'app : constaté le 01/12/2026).
- La GitHub Copilot app n'est jamais actionnée ni observée par Computer Use : voir `references/hors-navigateur.md`.

## Sessions en parallèle

- Dans une session sur ce repository, deux canvas se chargent : « Studio démos GitHub » (installé, `main` du clone
  principal, extensionId `user:github-demo-studio`) et « Studio démos GitHub (branche X) » (celui de la branche,
  extensionId `project:github-demo-studio`). Pour tester un changement du canvas, ouvrir celui de la branche ; il
  utilise la skill du même checkout pour le lexique et le test de prononciation.
- Les productions lancées par un canvas utilisent toujours la skill installée. Pour tester une branche de la skill,
  lancer les outils depuis le checkout : `python skills/github-demo-video/tools/<outil>.py`, sur une copie de run.
- Dans une nouvelle session, les extensions ne démarrent qu'à la fin du premier échange : un `open_canvas` du premier
  tour répond « Canvas … is not registered ». Répondre, puis ouvrir le canvas au message suivant.
- Chaque checkout rend avec son propre moteur (`%LOCALAPPDATA%\github-demo-studio\engines\<id>`, rempli par
  `render.py`) et lance ses scripts de capture depuis `skills/github-demo-video/capture/`. Un dossier `engines\<id>`
  contient un lien (junction) vers les dépendances partagées : ne le supprimer qu'avec `cmd /c rmdir /s /q`.
- Partagés par toutes les sessions : les données (`~/.copilot/github-demo-studio` : environnements, runs, lexique
  personnel) et les dépendances (`tools/setup.ps1`). Tester sur une copie de run, jamais sur un run livré ; ne pas
  modifier `environments.json` pour un test.
- La version installée (`~/.copilot/skills/github-demo-video`, `~/.copilot/extensions/github-demo-studio`) pointe
  vers le clone principal : ce qui est fusionné sur `main` devient actif après `git pull` dans ce clone.

## Avant de proposer une pull request

- `python dev/check.py` doit afficher `OK` (frontmatter, JSON, Python, `node --check`, lexique des modèles, test du
  lancement `dev/test_launch.mjs`).
- Canvas modifié : ouvrir le canvas de la branche dans la session (`open_canvas`, canvasId `github-demo-studio`,
  extensionId `project:github-demo-studio`), puis `node dev/ui_test.mjs <url du canvas>`.
- Rendu modifié (`engine/`, `build.py`, `render.py`) : rendre des stills ou une courte vidéo sur une **copie** d'un
  run (`render.py <copie> --skip-tts --stills S1:0:90`) et regarder les images.
- Dépendances (`engine/package.json`, `capture/package.json`) : changement partagé par toutes les sessions, à
  signaler dans la pull request.
