# Studio démos GitHub

Produire des vidéos de démo GitHub, narrées ou sans voice-over, en français, anglais, espagnol ou portugais, à
partir d'un scénario et de façon répétable :
- brief dans un canvas de la GitHub Copilot app ;
- actions réelles sur GitHub et dans l'app ;
- tournage automatique : github.com en headless, la fenêtre de l'app avec `window_rec` ;
- storyboard, voice-over Azure Speech avec lexique technique (termes techniques en anglais), montage Remotion ;
- cohérence de chaque vidéo avec le scénario, la feature GitHub (statut sourcé et daté) et le discours de vente :
  fiche écrite au cadrage, affirmations vérifiées avant la narration, relecture image par image ;
- contrôle qualité (durées, audio, OCR de l'UI interne) et livraison datée dans Téléchargements.

## Contenu

| Chemin | Rôle |
|---|---|
| `skills/github-demo-video/` | La skill : `SKILL.md` (déroulé), `tools/` (Python), `engine/` (Remotion), `capture/` (Playwright, `window_rec`), `lexicon/`, `references/`, `templates/` |
| `.github/extensions/github-demo-studio/` | Le canvas « Studio démos GitHub » (brief, lancement, productions, environnements, lexique) |
| `.github/copilot-instructions.md` | Règles pour les agents qui travaillent sur ce repository |
| `dev/` | `check.py` (contrôles et tests), `test_launch.mjs` (logique du canvas), `e2e_canvas.mjs` et `harness/` (canvas de bout en bout, sans l'app), `test_coherence.py` (fiche de cohérence), `ui_test.mjs` (contrôle d'un canvas ouvert dans l'app) |
| `install.ps1` | Installation dans `~/.copilot` |

## Installation (Windows)

Prérequis : GitHub Copilot app, Git, GitHub CLI (`gh`), Node.js 20 ou plus (exigé par Playwright 1.65 ; testé avec 26),
Python 3 (testé avec 3.13), Microsoft Edge ; pour le voice-over, Azure CLI connecté (`az login`) et une ressource
Azure Speech. Le canvas les vérifie (onglet Réglages, « Prérequis de ce PC »).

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

## Premiers pas (pour toi ou un collègue)

Chacun travaille avec ses propres réglages, comptes GitHub et environnements : ils restent sur son PC
(`~/.copilot/github-demo-studio`), jamais dans ce repository.

1. Accès : le repository est privé ; demander une invitation à son propriétaire. Puis installation (ci-dessus).
2. Ouvrir le canvas « Studio démos GitHub » depuis le menu des canvas d'une conversation de l'app.
3. Onglet **Réglages** :
   - prénom (utilisé dans les consignes des sessions de production), langue des comptes rendus, dossier de livraison ;
   - endpoint Azure Speech : sa propre ressource Azure Speech (domaine personnalisé
     `https://<ressource>.cognitiveservices.azure.com`), ou une ressource partagée sur laquelle son compte `az` a le
     rôle « Cognitive Services Speech User » ; « Tester la voix » le vérifie. Sans endpoint : vidéos sans voice-over ;
   - « Comptes GitHub de l'app » : les comptes ajoutés dans la GitHub Copilot app, y compris GHE.com ; les sessions de
     production les utilisent avec `gh` ;
   - « Prérequis de ce PC » : tout doit être OK, sauf Azure CLI et Azure Speech pour qui ne fait que des vidéos sans
     voice-over.
4. Onglet **Environnements** : ajouter son repository, son organisation ou son enterprise (URL, hôte, compte, droits de
   la session de production, repository dans l'app pour travailler dans un worktree), puis :
   - « Vérifier l'accès » : le login et le rôle réel avec ce compte (lecture seule) ; un écart avec les droits déclarés
     est signalé ;
   - « Connecter le profil de tournage » : une fenêtre Edge s'ouvre sur la page de connexion ; on s'y connecte soi-même
     (mot de passe, SSO, MFA) ; le Studio ne voit jamais les identifiants ; « Vérifier le profil » contrôle la session
     sans fenêtre.
   La fiche « GitHub Copilot app (ce PC) » est livrée (démos de l'app elle-même) ; la supprimer si inutile.
5. Onglet **Nouvelle démo** : décrire le scénario (et, si on les connaît, le message clé, les features et les preuves
   attendues), choisir langues, slides, voice-over, durée et environnements, puis « Aperçu du prompt » et « Lancer la
   production ». Suivi dans **Productions** : « action requise » quand la session attend quelque chose de toi (une
   connexion SSO, par exemple).

## Utilisation

Ouvrir le canvas « Studio démos GitHub », remplir le brief, puis « Lancer la production ». Une session de l'app suit
la skill, met à jour l'onglet Productions et publie les vidéos dans le dossier de livraison des réglages
(Téléchargements par défaut) : `<dossier>/<date>/<id>/`.

- Le canvas s'ouvre depuis le menu des canvas de n'importe quelle conversation, une simple conversation suffit. Une
  session sur ce repository crée un worktree à chaque fois : la réserver au travail sur le Studio lui-même.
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
- Productions : « Relancer une session » reprend les choix du dernier lancement (où, modèle, mode) ; « Retirer de la
  liste » (production jamais lancée, bloquée, terminée ou à valider) déplace son dossier dans
  `~/.copilot/github-demo-studio/archive/`, d'où on peut le remettre dans `runs/`. Supprimer, relancer et retirer
  demandent un deuxième clic : le canvas n'utilise pas les boîtes de dialogue du navigateur, que l'app peut bloquer.

## Travailler à plusieurs sessions en parallèle

- Par défaut, une session de l'app sur ce repository = un worktree = une branche. La première session demande de
  faire confiance au repository (carte de l'app) : tant que ce n'est pas fait, aucune extension ne se charge dans les
  sessions du repository (constaté le 01/12/2026).
- Une session sur ce repository charge aussi la copie du canvas de sa branche (`.github/extensions/`, extensionId
  `project:github-demo-studio`) : les deux copies sont découvertes (doc du SDK, `agent-author.md`). Tant que le canvas
  est installé, cette copie ne déclare pas de canvas : un seul « Studio démos GitHub », celui de `main`. Jusqu'au
  02/12/2026, chaque session en montrait deux, dont une aussi vieille que son worktree.
- Essayer le canvas d'une branche dans l'app : créer un fichier vide `.branch-canvas` à la racine du worktree, puis
  recharger les extensions (ou ouvrir une nouvelle session) : « Studio démos GitHub (branche X) » apparaît à côté du
  canvas installé ; pour un agent, `open_canvas` demande alors l'`extensionId` : `user:github-demo-studio` ou
  `project:github-demo-studio`. Il montre le lexique et teste la prononciation avec la skill de sa branche.
- Chaque checkout lance ses propres outils et scripts de capture, et rend avec son propre moteur
  (`%LOCALAPPDATA%\github-demo-studio\engines\<id>`) : deux branches ne se mélangent pas.
- Partagé entre toutes les sessions : les données (`~/.copilot/github-demo-studio`) et les dépendances installées.
- Pour tester une branche de la skill de bout en bout, lancer ses outils depuis le worktree
  (`python skills/github-demo-video/tools/<outil>.py`), sur une copie de run.
- Avant une pull request : `python dev/check.py` (contrôles statiques, tests de la logique du canvas et test de bout
  en bout du canvas dans Edge headless, sans l'app : `node dev/e2e_canvas.mjs --headed` pour voir la page). Canvas
  ouvert dans l'app : `node dev/ui_test.mjs <url du canvas>`. Détails : `.github/copilot-instructions.md`.

## Données (hors repository)

- `~/.copilot/github-demo-studio/` : `settings.json` (réglages), `environments.json`, runs (un dossier par brief),
  productions retirées de la liste (`archive/`), états des profils de tournage (`logins/`), lexique personnel
  (`lexicon.user.json`), sauvegardes de l'installation.
- `%LOCALAPPDATA%\github-demo-studio\` : dépendances, moteurs par checkout, profils Edge connectés. Un dossier
  `engines\<id>` contient un lien vers les dépendances partagées : le supprimer avec `cmd /c rmdir /s /q <dossier>`,
  qui ne suit pas les liens.
- Vidéos livrées : `<dossier de livraison>/<date>/<id>/` (Téléchargements par défaut).

## Limites connues

- Windows seulement (junctions, `window_rec`, chemins `%LOCALAPPDATA%`).
- Environnement livré avec le canvas : la GitHub Copilot app seulement ; chacun ajoute ses repositories, organisations
  et enterprises (onglet Environnements), avec ses comptes.
- Voix : une ressource Azure Speech avec domaine personnalisé et `az login` (onglet Réglages ; `AZURE_SPEECH_ENDPOINT`
  la remplace) ; sans elle, vidéos sans voice-over seulement.
- Comptes : la vérification d'accès utilise les comptes que la GitHub Copilot app donne aux extensions
  (`GH_TOKEN`, `COPILOT_GH_ACCOUNT_<hôte>_<login>`, constaté le 02/12/2026), sinon `gh auth login`.
- Démos de la GitHub Copilot app elle-même : Computer Use refuse l'app (règle de sécurité intégrée, constatée sur le PC
  de Thierry) ; ces séquences sont filmées sans être regardées par l'agent et finissent « à valider ».
- Remotion : gratuit pour un particulier ou une entreprise de 3 personnes au plus ; au-delà, une Company License est
  exigée (remotion.dev/pricing, consulté le 01/12/2026). À clarifier pour un usage chez GitHub / Microsoft.
- Versions espagnole et portugaise : relecture par un locuteur natif avant une diffusion externe.
- Polices Mona Sans : SIL Open Font License 1.1 (`skills/github-demo-video/engine/public/fonts/OFL.txt`).
