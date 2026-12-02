# Instructions pour les agents (repository github-demo-studio)

Ce repository contient le « Studio démos GitHub », créé par Thierry Madkaud (SE GitHub, France) pour toute personne qui fait
des démos GitHub :
- `skills/github-demo-video/` : la skill qui produit les vidéos (déroulé dans `SKILL.md`, détails dans `references/`) ;
- `.github/extensions/github-demo-studio/` : le canvas de la GitHub Copilot app ;
- `dev/` : contrôles ; `install.ps1` : installation dans `~/.copilot`.

## Règles

- Langue : documentation, textes du canvas et messages destinés à l'utilisateur en français ; termes techniques gardés en
  anglais (pull request, merge, workflow, canvas, worktree…), jamais traduits (lexique : `skills/github-demo-video/lexicon/`).
- Véracité : rien d'inventé ni d'estimé ; ce qui n'est pas vérifié s'écrit « à vérifier » ou « je ne sais pas ».
- Jamais dans le repository : runs, vidéos, enregistrements, `environments.json`, jetons, profils Edge, données de
  clients. Ils vivent dans `~/.copilot/github-demo-studio/` et `%LOCALAPPDATA%\github-demo-studio\`.
- Rien de personnel dans le code ni la doc : environnements, comptes, endpoint Azure Speech et chemins vivent dans les
  données de chacun (`settings.json`, `environments.json`) ; exemples et tests avec des comptes et données fictifs.
- Aucune UI interne GitHub (barre staff, « Internal only », noms de code) dans les vidéos, captures ou exemples.
- `SKILL.md` : `name` = nom du dossier ; `description` de 1024 caractères au plus (au-delà, la skill n'apparaît plus
  dans les sessions de l'app : constaté le 01/12/2026).
- La GitHub Copilot app n'est jamais actionnée ni observée par Computer Use : voir `references/hors-navigateur.md`.

## Sessions en parallèle

- Dans une session sur ce repository, la copie du canvas du checkout (`.github/extensions/`, extensionId
  `project:github-demo-studio`) se charge à côté de la copie installée (`main` du clone principal, extensionId
  `user:github-demo-studio`), mais ne déclare pas de canvas tant que le canvas est installé (`studio.declaresCanvas`).
  Pour essayer dans l'app le canvas de la branche : fichier vide `.branch-canvas` à la racine du checkout (ignoré par
  git), puis recharger les extensions ; « Studio démos GitHub (branche X) » apparaît, et `open_canvas` demande
  l'`extensionId`. Il utilise la skill du même checkout pour le lexique et le test de prononciation.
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

- `python dev/check.py` doit afficher `OK` (frontmatter, JSON, Python, `node --check`, lexique des modèles, tests de
  la logique du canvas `dev/test_launch.mjs`, test de bout en bout du canvas `dev/e2e_canvas.mjs`, tests de la fiche de cohérence
  `dev/test_coherence.py`).
- Canvas modifié : ajouter les cas du changement à `dev/e2e_canvas.mjs` (la vraie extension avec un SDK simulé,
  `dev/harness/` ; chaque onglet, bouton et action ; `--headed` pour voir la page). Rien ne s'ouvre pendant le test :
  liens et dossiers vont dans un journal (`GITHUB_DEMO_STUDIO_OPEN_LOG`), le test de prononciation est simulé
  (`GITHUB_DEMO_STUDIO_PRON_CHECK`). Puis, si possible, dans l'app : `.branch-canvas`, `open_canvas` (canvasId
  `github-demo-studio`, extensionId `project:github-demo-studio`) et `node dev/ui_test.mjs <url du canvas>`.
- Pas de `window.confirm()`, `alert()` ni `prompt()` dans `ui.html` : l'iframe de l'app peut les bloquer ; confirmer
  par un deuxième clic (`confirmed()`).
- Rendu modifié (`engine/`, `build.py`, `render.py`) : rendre des stills ou une courte vidéo sur une **copie** d'un
  run (`render.py <copie> --skip-tts --stills S1:0:90`) et regarder les images.
- Dépendances (`engine/package.json`, `capture/package.json`) : changement partagé par toutes les sessions, à
  signaler dans la pull request.
