# Studio démos GitHub

Produire des vidéos de démo GitHub, narrées ou sans voice-over, en français, anglais, espagnol ou portugais, à
partir d'un scénario et de façon répétable :
- brief dans un canvas de la GitHub Copilot app ;
- actions réelles sur GitHub et dans l'app ;
- tournage automatique : github.com en headless, la fenêtre de l'app avec `window_rec` ;
- storyboard, voice-over Azure Speech avec lexique technique (termes techniques en anglais), montage Remotion ;
- contrôle qualité (durées, audio, OCR de l'UI interne) et livraison datée dans Téléchargements.

## Contenu

| Chemin | Rôle |
|---|---|
| `skills/github-demo-video/` | La skill : `SKILL.md` (déroulé), `tools/` (Python), `engine/` (Remotion), `capture/` (Playwright, `window_rec`), `lexicon/`, `references/`, `templates/` |
| `.github/extensions/github-demo-studio/` | Le canvas « Studio démos GitHub » (brief, lancement, productions, environnements, lexique) |
| `.github/copilot-instructions.md` | Règles pour les agents qui travaillent sur ce repository |
| `dev/` | `check.py` (contrôles statiques), `ui_test.mjs` (test du canvas) |
| `install.ps1` | Installation dans `~/.copilot` |

## Installation (Windows)

Prérequis : GitHub Copilot app, Git, Node.js 20 ou plus (exigé par Playwright 1.65 ; testé avec 26), Python 3
(testé avec 3.13), Microsoft Edge, Azure CLI connecté (`az login`) pour la voix.

```powershell
git clone https://github.com/Tmadkaud/github-demo-studio.git
cd github-demo-studio
powershell -ExecutionPolicy Bypass -File install.ps1
```

- `~/.copilot/skills/github-demo-video` et `~/.copilot/extensions/github-demo-studio` deviennent des liens
  (junctions) vers ce clone ; les dossiers existants sont d'abord déplacés dans
  `~/.copilot/github-demo-studio/backups/<date-heure>/`. `-Mode copy` fait des copies à la place.
- `tools/setup.ps1` installe le runtime dans `%LOCALAPPDATA%\github-demo-studio` : moteur Remotion, Playwright,
  paquets Python (`-NoSetup` pour sauter cette étape).
- Redémarrer l'app, ou demander à une session de recharger les extensions : le canvas « Studio démos GitHub »
  apparaît.

Mise à jour : `git pull` dans ce clone (mode lien) ; en mode copie, relancer `install.ps1`. L'app avance aussi `main`
du clone principal quand elle crée une session sur le repository (« merge origin/main: Fast-forward », constaté le
01/12/2026).

## Utilisation

Ouvrir le canvas « Studio démos GitHub », remplir le brief, puis « Lancer la production ». Une session de l'app suit
la skill, met à jour l'onglet Productions et publie les vidéos dans `~/Downloads/<date>/<id>/`.

- Le canvas crée la session de production lui-même quand l'app le lui permet, c'est-à-dire quand la conversation a
  déjà eu un échange depuis sa reprise. Sinon (canvas ouvert depuis le menu dans une conversation reprise, avant tout
  message : « Tool 'create_session' does not exist. », 02/12/2026), il confie la création à l'agent de la conversation
  où il est ouvert : le message « Studio démos GitHub : création de la session de production… » y apparaît, puis le
  lien de la session s'affiche dans Productions.
- Dans une nouvelle session, les extensions, donc les canvas, ne démarrent qu'à la fin du premier échange : demander
  « ouvre le canvas » dans le premier message échoue (constaté deux fois le 02/12/2026). L'ouvrir au message suivant,
  ou depuis le menu des canvas.
- La session de production reçoit le prompt complet, ou un prompt court qui renvoie au fichier `kickoff.md` du run.
- La session de production est rattachée à la conversation qui l'a lancée (sa session parente). Archiver cette
  conversation ne l'archive pas (constaté le 02/12/2026) : l'archiver à part, une fois la production terminée.
- Les productions utilisent toujours la skill installée (`~/.copilot/skills/github-demo-video`, branche `main` du
  clone principal), même lancées depuis le canvas d'une branche.

## Travailler à plusieurs sessions en parallèle

- Par défaut, une session de l'app sur ce repository = un worktree = une branche. La première session demande de
  faire confiance au repository (carte de l'app) : tant que ce n'est pas fait, aucune extension ne se charge dans les
  sessions du repository (constaté le 01/12/2026).
- Ensuite, une session sur ce repository charge deux canvas (constaté le 02/12/2026) : « Studio démos GitHub »
  (installé : `main` du clone principal) et « Studio démos GitHub (branche X) » (celui de la branche de la session,
  pour tester ses changements). Le second montre le lexique et teste la prononciation avec la skill de sa branche.
  Pour un agent, `open_canvas` demande alors l'`extensionId` : `user:github-demo-studio` ou `project:github-demo-studio`.
- Chaque checkout lance ses propres outils et scripts de capture, et rend avec son propre moteur
  (`%LOCALAPPDATA%\github-demo-studio\engines\<id>`) : deux branches ne se mélangent pas.
- Partagé entre toutes les sessions : les données (`~/.copilot/github-demo-studio`) et les dépendances installées.
- Pour tester une branche de la skill de bout en bout, lancer ses outils depuis le worktree
  (`python skills/github-demo-video/tools/<outil>.py`), sur une copie de run.
- Avant une pull request : `python dev/check.py` ; canvas modifié : `node dev/ui_test.mjs <url du canvas>`.
  Détails : `.github/copilot-instructions.md`.

## Données (hors repository)

- `~/.copilot/github-demo-studio/` : `environments.json`, runs (un dossier par brief), lexique personnel
  (`lexicon.user.json`), sauvegardes de l'installation.
- `%LOCALAPPDATA%\github-demo-studio\` : dépendances, moteurs par checkout, profils Edge connectés. Un dossier
  `engines\<id>` contient un lien vers les dépendances partagées : le supprimer avec `cmd /c rmdir /s /q <dossier>`,
  qui ne suit pas les liens.
- Vidéos livrées : `~/Downloads/<date>/<id>/`.

## Limites connues

- Windows seulement (junctions, `window_rec`, chemins `%LOCALAPPDATA%`).
- Environnements livrés avec le canvas (`studio.mjs`) : ceux de Thierry (repository bassoon, GitHub Copilot app) ;
  un autre contributeur les adapte dans l'onglet Environnements.
- Voix : ressource Azure Speech de Thierry par défaut (`AZURE_SPEECH_ENDPOINT` pour une autre), avec `az login`.
- Remotion : gratuit pour un particulier ou une entreprise de 3 personnes au plus ; au-delà, une Company License est
  exigée (remotion.dev/pricing, consulté le 01/12/2026). À clarifier pour un usage chez GitHub / Microsoft.
- Versions espagnole et portugaise : relecture par un locuteur natif avant une diffusion externe.
- Polices Mona Sans : SIL Open Font License 1.1 (`skills/github-demo-video/engine/public/fonts/OFL.txt`).
