# Tournage

## Principe

Tout ce qui est sur github.com se filme en **headless** (Microsoft Edge piloté par Playwright) avec un profil Edge
**déjà connecté par l'utilisateur** : c'est indépendant du verrouillage d'écran (Intune). Images 1920x1200 (viewport
1440x900, DPR 4/3, thème sombre, UI en anglais), encodées à 30 i/s. La GitHub Copilot app, elle, ne peut être ni
actionnée ni observée par l'agent :
- d'abord la prise automatique hors navigateur : `window_rec` enregistre la seule fenêtre de l'app, l'app est pilotée
  par ses outils, montage à l'aveugle ([hors-navigateur.md](hors-navigateur.md)) ;
- sinon le tournage à deux, plus bas.

## Profils et connexion

- Un profil par environnement / compte : `%LOCALAPPDATA%\github-demo-studio\profiles\<edge_profile>`.
- Première fois : `node <skill>\capture\login.mjs <profil> <url de l'hôte> <status.log>` ouvre
  une fenêtre Edge visible ; **l'utilisateur se connecte lui-même** (SSO, MFA…). Le script attend la session
  (45 min max) puis se ferme. Si personne n'est là (autopilot de nuit), noter le blocage et filmer le reste.
- Profils qui contiennent une session : à supprimer quand l'utilisateur le demande (le signaler dans le compte rendu).

## Séquence filmée : tours\<clip>.json

```json
{ "clip": "s1_trigger", "timeout": 8000, "lead": 2000, "tail": 1500,
  "pre":   [ {"scroll": 0} ],
  "steps": [ {"goto": "https://github.com/OWNER/REPO/actions", "wait": 3500},
             {"hover": "Run workflow"}, {"click": "Run workflow"}, {"wait": 2500},
             {"scrollTo": "Annotations", "offset": 150}, {"shot": "s1_trigger_end.png"} ] }
```

Étapes : `goto`, `scroll` (px), `scrollTo` (texte), `hover`, `click`, `clickRole` ([rôle, nom]), `clickSel` (CSS),
`type` ([CSS, texte]), `wheel` ([x, y, dy, n]), `key`, `wait`, `shot`. Le premier `goto` a lieu avant
l'enregistrement. Une cible absente est ignorée (8 s) sauf `"required": true`.

```powershell
$env:GDS_PROJECT = "<projet>"; $env:GDS_ENV = "bassoon"; $env:GDS_HOST = "github.com"
node "<skill>\capture\tour.mjs" "<projet>\tours\s1_trigger.json"
```

Pour un script sur mesure (saisie, attente d'un état…), importer `capture.mjs` (`openBrowser`, `record`,
`clickVisibly`, `typeVisibly`, `smoothScrollTo`, `scrollToLocator`, `shot`) par son chemin absolu
(`<skill>\capture\capture.mjs`) depuis un `.mjs` placé dans le projet ; Playwright vient de l'installation partagée
(`capture/playwright.mjs`).

## Ce qu'il ne faut jamais filmer

- UI interne GitHub : barre staff, footer staff (« Site admin mode », « UI service »), badges « Staff » des
  commentaires, liste complète des modèles (« Internal only », « Experimental »), outils internes.
  `capture.mjs` les masque en CSS (`HIDE_CSS`) ; si un élément passe quand même : `capture/mask_ui.py <projet>
  scan|mask|verify <clip>` (l'original reste dans `clips\_orig\`), ou re-filmer.
- Noms de code internes (ex. « HydraFusion ») : cadrer sans eux ou recadrer le clip.
- Secrets, jetons, adresses e-mail réelles : masques dans les edits (`masks`).
- Après tournage : `python tools/ocr.py <clip>` sur chaque clip (la liste interdite est dans `common.py`,
  complétable par projet via `project.json` → `forbidden`).

## GitHub Copilot app : tournage à deux

À utiliser pour ce que la prise automatique ([hors-navigateur.md](hors-navigateur.md)) ne sait pas faire (menus,
réglages, model picker, clic droit, onglets du panneau de droite : aucun outil de l'app ne les ouvre), ou quand
l'enregistreur automatique échoue. Computer Use refuse l'app (« actions are blocked for this application by built-in
safety policy », vérifié le 25/11 et le 30/11/2026 ; Computer Use 0.1.97, aucun réglage pour le lever) et l'écran se
verrouille après 15 min d'inactivité (Intune). Ne pas contourner le refus : pas de capture de l'écran de l'app par
l'agent (ffmpeg, outil de capture) ; seule la prise automatique autorisée par l'utilisateur (`desktop_consent`), montée à
l'aveugle, est permise.

1. **Déroulé** `<projet>\tournage-app.md`, une section par séquence :
   - état de départ : fenêtre de l'app agrandie, thème, session ou canvas déjà ouvert ;
   - gestes numérotés, avec les textes exacts à saisir (prompts) et les attentes (« attendre la fin de l'étape X ») ;
   - ce qui doit être visible à la fin, durée visée ;
   - ce que l'agent déclenche lui-même pendant l'enregistrement, et quand, s'il dispose des outils de l'app
     (`navigate_to`, `open_canvas`, `create_session`, `send_session_message`) ;
   - à ne pas filmer : barre latérale avec des noms de clients ou de sessions personnelles (la replier ou recadrer),
     liste complète des modèles (« Internal only »), noms de code (« HydraFusion »), notifications.
2. **Enregistrement** : l'utilisateur enregistre avec Snipping Tool (mode Record, zone = fenêtre de l'app), une séquence par
   fichier, avec 2 ou 3 s avant et après.
3. **Import** : `python tools/import_recording.py <projet> <fichier.mp4> --name app_<séquence>.mp4 [--start A --end B]
   [--crop x,y,w,h]` : clip 30 i/s sans son, planche horodatée (`build\sheets`), OCR des chaînes interdites (code 2 s'il
   en trouve : couper avec `--start/--end`, ou masquer avec `capture/mask_ui.py`).
4. **Montage** : comme les autres clips ; les coordonnées des `edits` sont des pixels du clip importé (les lire sur la
   planche). Légende réelle, par exemple « Filmé dans la GitHub Copilot app ».

En l'absence de l'utilisateur (autopilot) : préparer le déroulé et tout le reste, mettre le statut `à filmer` avec la liste des
séquences de l'app à enregistrer, et ne pas livrer comme définitive une vidéo dont une séquence de l'app manque.

## Cas particuliers

- **Session de la GitHub Copilot app sans tournage à deux** : sa page miroir `https://github.com/<owner>/<repo>/tasks/<task-id>` montre le
  prompt, les étapes et la PR (bandeau « This session is offline » normal). `<task-id>` se trouve dans l'onglet Agents du
  repository : il diffère de l'id de session de l'app. La page s'ouvre en bas (remonter en `pre` avec `wheel`) ; les
  blocs repliés s'ouvrent avec `button[aria-controls^="session-content-"]`.
- **Canvas** : sans tournage à deux, Computer Use ne pouvant pas filmer l'app, charger l'extension hors de l'app avec un mock de
  `@github/copilot-sdk/extension` (createCanvas = déf => déf ; joinSession garde les canvases), appeler `open()`
  depuis Node, puis filmer l'URL 127.0.0.1 renvoyée avec `capture.mjs`. Le dire dans la légende
  (« affiché hors de l'app pour la vidéo »).
- **Model picker (Copilot Fusion)** : filmer uniquement le sous-menu Fusion (Standard / High / Max), en coupant
  la caméra plutôt qu'en traversant la liste des modèles.
- **Durées réelles** : lire `copilot_work_started` → `copilot_work_finished` dans la timeline de la PR
  (`gh api repos/<o>/<r>/issues/<n>/timeline`) ; crédits et niveau Fusion dans
  `~/.copilot/session-state/<id>/events.jsonl`.
- Contrôle de cadrage : `python tools/sheets.py <projet> sheet <clip>.mp4 --start A --end B --step 1` (planche
  horodatée), `frame` pour une image pleine résolution. Les images figées ne doivent pas tomber en plein défilement.
