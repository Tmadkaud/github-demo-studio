---
name: github-demo-video
description: >-
  Produit de bout en bout des vidéos de démo GitHub, narrées ou sans voice-over, pour n'importe quel
  scénario : brief (fr/en/es/pt, avec ou sans slides, palier de 1 à 30+ min, environnements de démo),
  actions réelles sur GitHub et dans la GitHub Copilot app, tournage headless (Playwright + Edge) ou prise
  automatique de la fenêtre de l'app (window_rec, montage d'après les journaux), storyboard, voice-over
  Azure avec lexique technique (termes techniques en anglais), montage Remotion, fiche de cohérence (scénario,
  feature GitHub, discours de vente), QA et livraison datée.
  À utiliser pour « vidéo de démo GitHub », « démo filmée dans la GitHub Copilot app », « version sans
  voice-over », « refaire la vidéo en anglais / espagnol / portugais », « version sans slides », un brief
  du canvas « Studio démos GitHub », ou pour corriger la prononciation d'une vidéo. Not for marketing
  videos of a generic web app (app-demo-video).
---


# Vidéos de démo GitHub (github-demo-video)

Chaîne complète « scénario → vidéo narrée » pour qui fait des démos GitHub (créée par Thierry Madkaud, SE GitHub, France).
« L'utilisateur » : la personne qui a écrit le brief ; son prénom et la langue de ses comptes rendus sont dans le kickoff.
Le canvas **Studio démos GitHub** (`github-demo-studio`) écrit le brief et lance une session qui suit cette skill.

- Skill : ce dossier (`<skill>` ci-dessous ; installé dans `~/.copilot/skills/github-demo-video`, lien vers le clone
  principal du repository `github-demo-studio`) : `tools/` (Python), `engine/` (Remotion), `capture/` (Playwright),
  `lexicon/`, `references/`, `templates/`.
- Runtime : `%LOCALAPPDATA%\github-demo-studio\` (`engine` et `capture` = dépendances partagées, `engines\<id>` =
  moteur de chaque checkout, `profiles\<env>` = profils Edge connectés). Installation ou réparation :
  `pwsh -File <skill>\tools\setup.ps1`. Chaque checkout (worktree d'une session) rend avec son propre moteur et lance
  ses propres scripts de capture : des sessions en parallèle ne se gênent pas.
- Données : `~/.copilot/github-demo-studio/` (`environments.json`, `lexicon.user.json`, `runs\<id>\` = un projet par brief).

## Règles non négociables

1. **Véracité.** Tout ce qui est montré ou dit est réel et sourcé (URL, timeline de PR, logs `events.jsonl`, date).
   Chiffres relevés, jamais estimés. Inconnu → « je ne sais pas ». Distinguer réel / mis en scène / reconstitué
   dans le README et le compte rendu. Vérifier le niveau Fusion dans les logs (voir Pièges).
2. **Termes techniques en anglais à l'écrit** : pull request, merge, repository, issue, sub-issue,
   epic, workflow, agentic workflow, code review, canvas, worktree, prompt, logs, lock file, fix, draft, timeout,
   screenshots, push protection, secret scanning, AI credits… Jamais « demande de tirage », « fusion » (= merge),
   « dépôt », « canevas », « revue de code ». `python <skill>\tools\lexicon.py lint <projet>\storyboards` doit
   afficher **0 issue** avant toute synthèse vocale. **À l'oral (fr/es/pt), jamais de bascule de langue dans une
   phrase** : la voix garde son accent natif d'un bout à l'autre ; les termes qu'elle prononce mal sont lus via
   leur réécriture `say_<lang>` du lexique (« GitHub » → « Guite-heub »), choisie par mesure (`pron_tune.py` dans
   une phrase type, puis `pron_context.py` dans les vraies narrations).
   La bascule `<lang xml:lang="en-US">` par terme (29/11/2026) donnait un accent bizarre avant et après le terme
   (retour de Thierry, 30/11/2026) : ne pas la réutiliser.
3. **Aucune UI interne à l'écran** : barre staff, footer staff, badges « Staff », modèles « Internal only »
   (ne jamais ouvrir la liste complète du model picker), noms de code (ex. « HydraFusion »). CSS de
   `capture.mjs`, puis `mask_ui.py` en dernier recours ; l'OCR de `qa.py` doit être vide.
4. **Périmètres** : n'agir que dans les environnements du brief et dans leurs droits (voir `environments.json`,
   champ `permissions`). Ex. : l'organisation est en lecture seule, sauf le repository de démo et son Project.
5. **Pas de contournement** : écran verrouillé (Intune), refus de Computer Use ou d'une permission = on s'arrête
   sur ce point et on le signale. Le tournage se fait en headless avec un profil Edge **connecté par l'utilisateur
   lui-même** (`capture/login.mjs`) ; ne jamais saisir d'identifiants, ni lire cookies ou mots de passe.
   La GitHub Copilot app (refusée par Computer Use) n'est jamais actionnée ni observée par l'agent : seulement
   pilotée par ses outils natifs, enregistrée par `window_rec` (sa seule fenêtre, sans son) et montée **à l'aveugle**
   ([references/hors-navigateur.md](references/hors-navigateur.md)).
6. **Livraison** : nouveau dossier daté `~/Downloads/<AAAA-MM-JJ>/<id>/` ; ne jamais modifier une livraison
   précédente. Compte rendu à l'utilisateur dans la langue du kickoff (**français** par défaut), court, avec ce qui est réel, les limites et les liens.
7. **Cohérence** : chaque vidéo est cohérente avec le scénario du brief, la feature GitHub (capacités et statut
   sourcés et datés) et le discours de vente (message clé, arc problème → capacité → preuve → valeur → question).
   Fiche `coherence.json` écrite au cadrage, **avant toute action réelle** ; une affirmation n'entre dans la narration
   qu'une fois vraie et sourcée ; mises en scène et actions fortes (contourner un ruleset, push direct sur main,
   réglage modifié…) déclarées avant d'agir. Méthode : [references/coherence.md](references/coherence.md).

## Entrée : le brief

`runs\<id>\brief.json` (écrit par le canvas, sinon créé avec `new_project.py --title ...`) :
`title`, `scenario` (texte libre), `audience`, `languages` (fr, en, es, pt), `voices`, `slides` (true/false),
`voiceover` (`with` = narrée, `without` = sans voice-over, `both` = les deux versions), `duration_tier`
(1, 3, 5, 15, 30, 30+), `environments` + `environment_details` (copie des fiches), `notes`, `output_dir` ; facultatifs,
remplis par le canvas : `key_message`, `features`, `proofs`, `narrative_sources` (repris par la fiche de cohérence).
Détails, paliers et environnements : [references/brief-et-paliers.md](references/brief-et-paliers.md).

## Déroulé

Tenir `status.json` à jour à chaque étape (le canvas l'affiche) :
`python <skill>\tools\status.py <projet> --phase <phase> --message "..." [--progress 0.3] [--session <id>]`.

1. **Projet** : `python <skill>\tools\new_project.py --brief <brief.json>` (idempotent) → chemin du projet.
   Vérifier `setup.ps1` (engine, capture, `az` connecté pour Azure Speech).
2. **Cadrage** (`cadrage`), avant toute action réelle :
   - fiche de cohérence : `python <skill>\tools\coherence.py init <projet>`, puis la compléter
     ([references/coherence.md](references/coherence.md), exemple `templates/coherence.example.json`) : public, message
     clé et arc de vente pour ce public ; features avec statut sourcé et daté ; étapes du scénario (citées mot pour mot)
     → scènes prévues selon le palier, chacune avec sa preuve visible (écran GitHub ou app), l'action réelle qui la
     produit, l'environnement et ses affirmations (sourcées, ou `planned` avec la preuve attendue) ; écarts au
     scénario, mises en scène et actions fortes. `python <skill>\tools\coherence.py lint <projet> --stage plan` = 0
     erreur, puis `python <skill>\tools\coherence.py table <projet> --write` (la fiche dans `plan.md`) ;
   - `<projet>\plan.md` : hypothèses, temps d'attente (une session d'agent dure de 5 à 60 min), décisions.
   En mode plan, la fiche et ses écarts font partie du plan à valider ; en autopilot, décider, déclarer
   (`approval: "autopilot"`) et le signaler dans le compte rendu.
3. **Actions réelles** (`environnement`) : créer issues, PR, sessions d'agents, workflows… avec le bon compte
   (`gh` : compte et `GH_HOST` de la fiche environnement ; sessions de la GitHub Copilot app via `create_session`).
   Seulement ce que permettent les droits de l'environnement (`access`, `can_create`, `can_bypass`, `can_delete`, précisions
   dans `permissions` : [references/brief-et-paliers.md](references/brief-et-paliers.md)) ; au-delà, demander à l'utilisateur,
   ou mettre en scène et le déclarer dans la fiche de cohérence. Quand l'utilisateur doit agir (connexion SSO…), le message
   de statut commence par « Action requise : » (le canvas le signale).
   Garder les preuves (URL, durées lues dans les timelines, crédits lus dans `events.jsonl`) dans `plan.md`, et faire
   passer chaque affirmation prouvée à `verified` (url ou evidence + date). Une action forte ou une mise en scène non
   prévue : l'ajouter d'abord aux écarts de la fiche (`deviations`), puis agir.
4. **Tournage** (`tournage`) : un `tours\<clip>.json` par séquence, puis
   `node <skill>\capture\tour.mjs <tour.json>` avec `GDS_PROJECT`, `GDS_ENV`, `GDS_HOST`.
   Contrôler avec `sheets.py` (planches) et `ocr.py` (UI interne). Détails : [references/tournage.md](references/tournage.md).
   **Séquences dans la GitHub Copilot app** (environnement `kind: "app"`) : prise automatique hors navigateur, sans
   personne dans la boucle (PC déverrouillé) :
   - `window_rec` (Edge dédié, `--auto-select-desktop-capture-source`) enregistre la seule fenêtre de l'app ;
   - une conversation de scène, un Project (`send_session_message`) ou la conversation de production pilote l'app
     avec ses outils ;
   - `desktop_take.py recwait/stop/cut` contrôle l'enregistreur et en tire clip et `edits\<SID>.<lang>.json` d'après
     les journaux, sans regarder l'app ;
   - procédure, consentement (`desktop_consent` du brief) et pièges : [references/hors-navigateur.md](references/hors-navigateur.md).
   Ce que les outils de l'app ne savent pas faire (menus, réglages) : tournage à deux (déroulé clic par clic,
   l'utilisateur enregistre, puis `import_recording.py`) ; statut `à filmer` s'il est absent.
5. **Storyboards** (`storyboard`) : `storyboards\<lang>\S1.json`… (une structure identique par langue), avec ou sans
   slides selon le brief, durée selon le palier. Règles d'écriture par langue : [references/narration.md](references/narration.md).
   Chaque scène porte `"plan": "<id de la scène prévue>"` ; narration et textes à l'écran ne disent que des
   affirmations vérifiées de la fiche. `lexicon.py lint` = 0 issue et
   `python <skill>\tools\coherence.py lint <projet> --stage storyboard` = 0 erreur, avant la voix.
   Sans slides : écrire des storyboards sans slides, ou dériver avec
   `variants.py noslides` puis relire. Sans voice-over : les textes à l'écran (`headline`, `caption`, `title`,
   `tagline`) portent seuls le message ; les écrire complets (la narration reste dans le storyboard, inutilisée).
   Narration fr/es/pt : `python <skill>\tools\pron_tune.py --lang fr --project <projet> --apply` mesure les termes
   des narrations (phrase type) et écrit leurs réécritures dans `lexicon.user.json`, puis
   `python <skill>\tools\pron_context.py --project <projet> --lang fr --tune <tune.json> --apply user` les valide
   dans les vraies phrases (une réécriture peut y devenir un mot français : « poule request », « les chiots »).
6. **Montage** (`montage`) : `edits\S1.json` (segments, cadrage, surlignages, masques), à partir des planches.
   Format et règles d'ajustement automatique : [references/montage.md](references/montage.md).
   Puis **relecture de cohérence** (`contrôle`) : `python <skill>\tools\coherence.py frames <projet>`, regarder chaque
   planche `build\coherence\review_*.jpg` (et `frames.md` : images, OCR, textes attendus, narration de chaque langue,
   preuve attendue, affirmations), puis `python <skill>\tools\coherence.py verdict <projet> <scène> ok|ko --note "..."`
   pour chaque scène filmée. Une scène modifiée ensuite se relit à nouveau (`frames --scenes <id>`).
7. **Voix + stills** : `python <skill>\tools\render.py <projet> --stills S1:0:60 S1:2:150` puis **regarder** les
   images (titres sur une ligne, typographie, cadrage, aucune UI interne). Pas de still d'une scène aveugle
   (`render.py` les refuse) : seulement ouverture, slides et question.
8. **Rendu + QA + publication** (`rendu`, `contrôle`) : `python <skill>\tools\render.py <projet> --publish`
   (`voiceover` du projet, ou `--voiceover with|without|both`). QA attendue : durée = timeline, voix présente
   (≈ −20 à −25 dB moyen) ou, sans voice-over, piste muette (max ≤ −60 dB), 0 chaîne interdite à l'OCR (les scènes
   aveugles ne sont pas lues : cases grises sur la planche). Corriger et relancer tant que `qa_ok` est faux.
   La production finit « à vérifier » tant que `python <skill>\tools\coherence.py lint <projet>` (étape `final`)
   échoue : corriger la fiche, les storyboards ou la relecture, puis relancer.
9. **Livraison** (`terminé`, ou `à valider` s'il y a une prise aveugle) : vidéos par langue + `README_videos.txt`
   dans `output_dir` ; message final (langue du kickoff, français par défaut) : liste des vidéos et durées, réel / mis en scène, écarts au scénario et
   actions fortes (validés par l'utilisateur ou décidés en autopilot), statut des features et sa source datée, interventions
   humaines, séquences à valider par l'utilisateur, limites, liens GitHub.

## Commandes utiles

| Besoin | Commande |
|---|---|
| Fiche de cohérence (cadrage) | `python <skill>\tools\coherence.py init <projet>`, puis `lint <projet> --stage plan` et `table <projet> --write` |
| Contrôler la cohérence | `python <skill>\tools\coherence.py lint <projet> --stage plan\|storyboard\|final` |
| Relecture de cohérence (après le montage) | `python <skill>\tools\coherence.py frames <projet>`, puis `verdict <projet> <scène> ok\|ko --note "..."` |
| Vérifier le vocabulaire | `python <skill>\tools\lexicon.py lint <projet>\storyboards` |
| Voir le SSML d'une phrase | `python <skill>\tools\lexicon.py ssml --lang fr "La GitHub Copilot app…"` |
| Voir ce que la voix lira | `python <skill>\tools\lexicon.py spoken --lang fr "La GitHub Copilot app…"` |
| Tester la prononciation d'un terme (3 lectures) | `python <skill>\tools\pron_check.py --lang fr --terms "Agent merge" [--say "..."]` |
| Choisir les réécritures par mesure | `python <skill>\tools\pron_tune.py --lang fr --project <projet> --out tune.json --apply` |
| Valider les réécritures dans les vraies phrases | `python <skill>\tools\pron_context.py --project <projet> --lang fr --tune tune.json --apply user` |
| Comparer des façons de dire (phrases entières) | `python <skill>\tools\voice_eval.py --project <projet> --lang fr --variants A=plain C=native` |
| Ajouter un terme au lexique | `python <skill>\tools\lexicon.py add --term "Mission Control" --cat product [--say-fr "..."]` |
| Voix seule | `python <skill>\tools\tts.py <projet> --lang fr en` |
| Timelines seules (rapport d'ajustement) | `python <skill>\tools\build.py <projet> [--voiceover without]` |
| Planche de contact d'un clip | `python <skill>\tools\sheets.py <projet> sheet s1_trigger.mp4 --start 0 --end 30` |
| Importer un enregistrement de l'utilisateur (GitHub Copilot app) | `python <skill>\tools\import_recording.py <projet> <fichier.mp4> --name app_x.mp4 [--crop x,y,w,h]` |
| Prise automatique hors navigateur : enregistreur (shell async) | `node <skill>\capture\window_rec.mjs --window "GitHub Copilot" --out <projet>\takes --name <take> --max 900` |
| Vérifier le démarrage et la fenêtre enregistrée | `python <skill>\tools\desktop_take.py recwait <projet> <take>` |
| Arrêter l'enregistreur et ranger la prise | `python <skill>\tools\desktop_take.py stop <projet> <take>` |
| Marques (prise sans `window_rec`) | `python <skill>\tools\desktop_take.py mark <projet> <take> rec_start\|stage\|shown\|back\|rec_stop [--t <Date.now()>] [--value <id>]` |
| Ranger un enregistrement externe (Clipchamp…) | `python <skill>\tools\desktop_take.py collect <projet> <take> [--file <webm>] [--copy]` |
| Monter la prise d'après les journaux (sans la regarder) | `python <skill>\tools\desktop_take.py cut <projet> <take> [--dry-run]` |
| OCR d'une vidéo | `python <skill>\tools\ocr.py <video.mp4>` |
| Variante sans slides | `python <skill>\tools\variants.py noslides <projet>` |
| Version sans voice-over | `python <skill>\tools\render.py <projet> --voiceover without --skip-tts` |
| Rendu complet + publication | `python <skill>\tools\render.py <projet> --publish` |
| Reprendre un rendu interrompu (veille, réseau) | `python <skill>\tools\render.py <projet> ... --resume` |
| Publier tout `out\` à la fin (après plusieurs rendus partiels) | `python <skill>\tools\render.py <projet> --publish-only` |

Notes du README livré : liste `readme_notes` dans `project.json` (corrections, échantillons, limites, réel / mis en scène).

## Pièges connus (vérifiés)

- **Prononciation (mesures du 30/11/2026, 50 narrations EBC, voix Vivienne)** : lus tels qu'écrits, « GitHub »,
  « review », « commit » ne sont presque jamais compris par la dictée française dans les narrations (0/8, 1/9, 0/4) ;
  réécrits (« Guite-heub », « riviou », « commite ») : 6/8, 9/9, 3/4, et plus proches de l'anglais (63→90, 79→96,
  68→93/100). À l'inverse, « pull request », « merge », « issue » sont mieux compris tels qu'écrits (14/15, 8/8, 8/8)
  que réécrits (« poule request », « les chiots »). Bilan sur les 50 narrations : fluidité 92,2 et 82,5 % des termes
  compris, contre 88,0 et 34,4 % avec la bascule en-US par terme du 29/11 (92,7 et 71,0 % en lecture brute). Voix HD
  (DragonHDLatestNeural) écartées : fluidité 85 à 86, narration 14 % plus longue. Toujours passer par `tts.py`
  (lexique), jamais par un SSML écrit à la main.
- **Phrase type ≠ narration** : une réécriture comprise dans la phrase de `pron_tune.py` peut devenir un mot français
  dans une vraie phrase (élision « l'ichiou », mot existant « poule », « canevas ») : toujours valider avec
  `pron_context.py` avant de synthétiser.
- **Homographes** (« main », « issue », « epic » existent en français) : la dictée les réécrit quelle que soit la
  prononciation dans la phrase type ; `pron_tune.py` ne juge alors que la proximité anglaise (`homographs` de
  `candidates.json`) et `pron_context.py` tranche dans les narrations (« issue » est resté tel qu'écrit).
- **Sans voice-over** : `enforceAudioTrack` garde une piste AAC muette ; la durée des scènes vient des textes à
  l'écran (3 mots/s) et du montage à vitesse ×1, d'où des vidéos parfois plus longues que la version narrée.
- **Veille du PC (portable)** : le 30/11/2026, capot fermé sur batterie à 14 h 28 (Modern Standby, puis hibernation à
  20 h 06 « Standby Battery Budget Exceeded ») : la chaîne de rendus s'est arrêtée et, au réveil, Remotion a échoué
  (`net::ERR_NETWORK_CHANGED`). Pour une chaîne longue sans surveillance : PC sur secteur, capot ouvert. `render.py`
  empêche la veille automatique (pas celle due au capot), relance une fois les vidéos non terminées, et `--resume`
  reprend après un arrêt.
- **Débits mesurés** : Vivienne (fr) ≈ 190 mots/min, Ava (en) ≈ 155 mots/min : la version anglaise d'un même
  storyboard dure environ 17 % de plus (601 s contre 515 s sur les 7 scénarios EBC) ; `build.py` ralentit les
  segments accélérés (jamais sous ×1) au lieu de figer l'image.
- **Fusion** : le libellé « High » de l'app (auto_tier `hydrafusion`) a tourné en `policy=standard` dans
  `events.jsonl` (`session.fusion_resolved`) ; seul `hydrafusion-max` donne `policy=max`. Vérifier avant d'annoncer.
- **Artifacts d'issue** : nom limité aux lettres, chiffres, espaces, « . », « - », « _ » (sinon 422).
- **Computer Use** refuse la GitHub Copilot app (« built-in safety policy », vérifié le 25/11 et le 30/11/2026, aucun
  réglage pour le lever) et l'écran se verrouille (Intune). Filmer github.com en headless.
  - **Séquences dans l'app : prise automatique hors navigateur** (hors-navigateur.md).
    - Vérifié le 01/12/2026 : `window_rec` enregistre la fenêtre « GitHub Copilot » sans sélecteur ni personne
      (1920x1140, H.264) ; début de prise juste à ±0,1 s ; prises S3, S5 et résultats montées d'après les journaux,
      livrées (run `2026-12-01-github-copilot-app-scenarios-3-et-5-dans-l-app-e`).
    - Clipchamp (30/11 et 01/12/2026, historique) : le sélecteur « Choose what to share » ignore parfois les clics en
      arrière-plan, une fenêtre réduite aussi ; la version web sort en 1280x720 avec une limite de 15 min.
  - **Lancer une scène** : `create_session` revient en ~40 s et la scène agit avant d'être à l'écran ; commencer son
    prompt par une étape sans effet visible. Pour un Project : `navigate_to` d'abord, puis `send_session_message`, et
    préciser la langue de réponse (un Project a répondu en français, la langue de l'utilisateur, le 01/12/2026).
  - **Conversation de scène** (Claude Sonnet 5.5, effort `low`) : sans consigne de rythme, elle enchaîne 4 vues en 10 s.
    Demander « laisse chaque vue affichée une dizaine de secondes ».
  - **Chat de scène** créé avec `detached: true` : `archive_session` le refuse ensuite.
  - **À défaut de prise automatique** :
    - tournage à deux (l'utilisateur enregistre, `import_recording.py`) ;
    - ou la page miroir d'une session, `https://github.com/<owner>/<repo>/tasks/<id>` (bandeau « This session is
      offline » normal) ;
    - ou un canvas affiché hors de l'app (harness Node, voir tournage.md).
- **copilot-setup-steps** qui lance `npm install` modifie `package.json` pour chaque agent : les agents peuvent
  s'arrêter et demander une décision (Codex l'a fait le 25/11/2026).
- **Workflows d'une PR d'agent** : ils attendent l'approbation d'un humain avec droits d'écriture.
- **ffmpeg** : celui de Remotion n'a ni `rawvideo` ni `volumedetect` ; les outils utilisent imageio-ffmpeg.
- **Images figées** : la dernière image d'un segment ne doit pas être en plein défilement ou menu fermé ;
  vérifier sur planche (`sheets.py`) avant de valider un segment.
