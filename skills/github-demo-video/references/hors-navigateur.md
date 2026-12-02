# Hors navigateur : prise automatique d'une app de bureau

Pour les scènes qui ne se filment pas en headless (Playwright), d'abord celles **dans la GitHub Copilot app**.
Méthode standard depuis le 01/12/2026 : **`window_rec`**, un enregistreur automatique, sans personne dans la boucle :
- un Edge dédié (Playwright, profil `%LOCALAPPDATA%\github-demo-studio\profiles\recorder`), lancé avec
  `--auto-select-desktop-capture-source=<titre exact>` : `getDisplayMedia` prend cette fenêtre sans sélecteur ;
- l'app est pilotée par ses propres outils (conversation de scène, Project, ou la conversation de production) ;
- `desktop_take.py` contrôle l'enregistreur et monte la prise d'après les journaux, sans regarder l'app.

Clipchamp (bureau le 30/11, web le 01/12/2026) : voir « Historique » en fin de fichier.

## Environnement

Dans `environments.json`, une fiche `kind: "app"` décrit l'app :
- `app_id`, par exemple `com.github.githubapp` ;
- `window_title`, par exemple « GitHub Copilot » (titre exact de la fenêtre) ;
- `observe` :
  - `blind` : l'agent ne regarde jamais l'app ;
  - `open` : Computer Use peut l'observer ;
- `drive` : `native-tools` ou `computer-use` ;
- `recorder` : `window_rec`.

La fiche `copilot-app` (GitHub Copilot app, `blind`, `native-tools`, `window_rec`) existe depuis le 30/11/2026.

## Règles non négociables

1. **Computer Use refuse la GitHub Copilot app.** Message « actions are blocked for this application by built-in safety policy », vérifié le 25/11 et le 30/11/2026 ; liste intégrée au binaire, sans liste d'autorisation.
   - Ne jamais agir sur l'app ni l'observer : ni par Computer Use, ni par un autre moyen (shell, UI Automation, SendKeys, capture d'écran, ouverture de l'enregistrement).
2. **L'app est pilotée seulement par ses outils natifs** :
   - `navigate_to`, `navigate_to_my_work`, `navigate_to_github_item` ;
   - `open_canvas`, `invoke_canvas_action` ;
   - `create_session`, `open_pr_session`, `open_issue_session`, `send_session_message` (vers un Project) ;
   - `publish_chat_update`.
   - Ce qui n'a pas d'outil (menus, réglages, model picker, clic droit, onglets du panneau de droite) se fait en **tournage à deux** (tournage.md).
3. **Une seule fenêtre, sans son.** `recwait` vérifie que la source est la bonne fenêtre (`window:<HWND>:0` = `FindWindowW(titre)`) ; sinon il arrête l'enregistrement (code 3).
   - Jamais l'écran entier : sans fenêtre de ce titre, Edge ouvrirait son sélecteur, et le démarrage échoue au bout de 20 s.
   - Ni micro ni son système (`audio: false`).
4. **Prise aveugle** (`observe: blind`).
   - L'agent ne regarde ni l'enregistrement, ni planche, frame, still ou OCR de ces séquences ; `window_rec` n'affiche aucun aperçu.
   - Le montage vient des journaux (`events.jsonl`) de la scène.
   - Seuls signaux autorisés, qui sont techniques : la durée, et les instants où l'image change (ffmpeg `scene` et `freezedetect`, des horodatages sans contenu), pour contrôler la synchro.
   - `desktop_take.py cut` pose le marqueur `clips/<clip>.blind.json` : `sheets.py`, `ocr.py` et `render.py --stills` refusent alors ce clip, et `qa.py` ne lit pas ces scènes.
5. **Consentement.** Enregistrer la fenêtre est une capture d'écran.
   - Ne le faire que si l'utilisateur l'a demandé pour cette production : case du brief `desktop_consent`, ou message explicite.
   - Sinon, demander juste avant ; en son absence, statut « à filmer ».
6. **Effets réels.** Une session lancée pendant la prise ouvre de vraies pull requests ; un Project enregistre de vraies automations.
   - Seulement sur un environnement qui l'autorise (bassoon : écriture sur ce repository seulement).
   - Les lister dans le compte rendu (numéros, ids), ne rien fusionner, ne pas répondre à la place de l'utilisateur aux questions des sessions.
7. **Validation.** Une vidéo avec une prise aveugle finit « à valider » (`status.json`, README). L'utilisateur la regarde avant diffusion : noms de la barre latérale, messages de la conversation, notifications, éléments internes.
8. **Pas de contournement.** Écran verrouillé (Intune, 15 min d'inactivité), fenêtre introuvable ou erreur de l'enregistreur : on s'arrête sur ce point et on le signale.

## Préparer la prise

- **Ce que les vues afficheront, vérifié par l'API, pas à l'écran.** Par exemple `gh pr list` et `gh issue list` sur le repository du filtre : titres montrables, données fictives.
  - Toujours filtrer sur un repository de démonstration (`filter_query` `repo:<owner>/<repo> state:open`).
  - Jamais la liste « My work » non filtrée : elle mêle tous les repositories de l'utilisateur.
- **Barre latérale.** `list_sessions_and_chats` donne les noms récents, qui seront visibles.
  - Les signaler à l'utilisateur avant la prise, puis dans le compte rendu ; il peut archiver ces chats ou les accepter (accepté tel quel le 01/12/2026).
  - L'agent ne peut ni les masquer ni le vérifier.
- **Prompt de scène.** Il apparaît à l'écran : naturel, dans la langue de la vidéo, une étape à la fois, « Don't change anything yourself » s'il ne doit rien modifier.
  - Rythme : « open each view first, then describe what it shows in two or three sentences » (01/12/2026 : 5 à 25 s par vue). Sans consigne (30/11/2026) : environ 2,5 s par vue, trop rapide.
  - Project : ajouter « Reply in English » (ou la langue de la vidéo) ; sans cela, un Project a répondu en français, la langue de l'utilisateur (01/12/2026).
- **Lancer la scène au bon moment.**
  - Conversation de scène (`create_session` sur un repository) : l'appel revient en ~40 s, le kickoff démarre ~4 s après, et `navigate_to` arrive encore ~11 s plus tard (latence du modèle). Les premières étapes se jouent alors hors écran (01/12/2026 : la liste « My work » et l'ouverture du canvas). Commencer le prompt par une étape sans effet visible (lire un fichier), ou par « wait 20 seconds before step 1 ».
  - Project : `navigate_to(<project>)` d'abord, puis `send_session_message` ; le message arrive à l'écran.
  - Prise de résultats : la conversation de production pilote elle-même (`navigate_to`, `navigate_to_github_item`, `Start-Sleep 12` entre deux vues), `stage.session_id` = son id (`COPILOT_AGENT_SESSION_ID`).
- **Une prise par langue** quand la conversation est visible, puisque le prompt et les réponses sont dans cette langue. Sinon, une prise sert plusieurs langues : champ `"langs": ["fr", "en"]`.
- **Plan de prise.** `takes/<take>.json` (modèle : `templates/take.example.json`), une étape par vue :
  - `{"scene": i, "label", "match": {"tool", "args"}}` ou `{"scene": i, "mark": "<marque>"}` ;
  - options : `storyboard` (une prise pour plusieurs vidéos), `at: "start"` (ancre au début d'un appel long, par exemple `create_session`), `lead` / `tail` (secondes avant l'ancre / avant l'ancre suivante), `max` (durée gardée, 14 s par défaut), `speed` (1 à 2,5 : vitesse de la version sans voice-over) ;
  - `{"scene": null, ...}` : borne seulement, par exemple le retour à la conversation.
- **Durée.** `--max` borne la prise (1500 s par défaut, 900 s dans les commandes ci-dessous) ; viser moins de 5 min.
- **Poste.** PC déverrouillé et sur secteur. Pendant la prise, la fenêtre de l'app ne doit être ni réduite ni fermée ; recouverte, elle reste enregistrée.

## Prise

```powershell
# 1. Enregistreur : shell PowerShell async attaché (pas detach : un processus détaché peut être tué)
node <skill>\capture\window_rec.mjs --window "GitHub Copilot" --out <projet>\takes --name <take> --max 900
# 2. Démarrage et fenêtre vérifiés (code 3 : mauvaise fenêtre, enregistrement arrêté)
python <skill>\tools\desktop_take.py recwait <projet> <take>
```

3. **Scène** : voir « Lancer la scène au bon moment ».
4. **Attente** : suivre `~/.copilot/session-state/<id>/events.jsonl` ou `get_session` jusqu'à la dernière étape.
5. **Arrêt** : `navigate_to(<conversation de production>)` (rendre l'app à l'utilisateur), puis
   `python <skill>\tools\desktop_take.py stop <projet> <take>` : crée `<take>.stop`, attend l'état `stopped` dans
   `<take>.rec.json` et range `takes\<take>.mp4` (H.264, résolution native de la fenêtre, ~21 i/s variable, sans son).

## Montage

`python tools/desktop_take.py cut <projet> <take>` (`--dry-run` pour lire le rapport sans rien écrire) :

- **Début de l'enregistrement** = `stoppedAt` − durée du fichier (`stop_latency` 0), juste à ±0,1 s (test du 01/12/2026 sur une horloge filmée).
  - L'événement `onstart` de MediaRecorder arrive 0,65 à 1,5 s après la première image : un écart de −3 à +0,5 s avec la marque `rec_start` est normal.
- **Ancre** = fin de l'appel d'outil de la scène qui correspond à l'étape (début avec `at: "start"`), ou une marque.
  - Segment : [ancre − `lead` (0,4 s), ancre suivante − `tail` (0,2 s)], `max` au plus.
  - Les étapes consécutives d'une même scène sont fusionnées (même vitesse).
- **Contrôle** : « anchors followed by a change within 1.5 s: N/N ».
  - Fort pour une navigation : 4/4 en 0,22 à 0,28 s (`navigate_to`, `navigate_to_github_item`, 01/12/2026).
  - Faible pour du texte qui s'écrit dans la conversation (1/4 sur la prise S5 du 01/12/2026) : la synchro repose alors sur l'enregistreur calibré ; garder `--sync check`.
- **Sorties** :
  - `clips/<clip>` : 30 i/s, H.264, sans son ;
  - `edits/<SID>.<lang>.json` : segments + `blind`, sans cadre vert ni zoom, puisque les coordonnées seraient devinées ; les scènes d'autres prises déjà montées sont gardées ;
  - `takes/<take>.report.json` : ancres, messages de la scène, avertissements.
  - Code 2 si une étape manque ou dure moins de 3 s : refaire la prise.
- **Storyboard** : scènes `clip` avec `"clip": "<clip de la prise>"`. Les `caption` portent le détail (filtre, titre de la pull request).
- **Narration** : seulement ce qui est sûr sans regarder :
  - l'effet documenté de l'outil (« dans le panneau de droite », « vue détail native ») ;
  - les données lues par l'API (titres, numéros, fichiers modifiés) ;
  - le prompt et les messages de la scène, les appels d'outils des sessions (`events.jsonl`).
  - Jamais un détail visuel non vérifié.
  - Durées mesurées sur une seule horloge : le 01/12/2026, l'horloge du PC avait ~8 s d'avance sur celle de GitHub (`createdAt` des pull requests).
- **Rendu** : `render.py` comme d'habitude.
  - Pas d'OCR sur les scènes aveugles, et des cases grises sur la planche de QA.
  - Le README signale les séquences « à vérifier » ; statut « à valider ».

## Apps autorisées (`observe: open`)

Computer Use pilote et observe l'app, et `window_rec` enregistre sa fenêtre. Après chaque action, noter `Date.now()` avec `mark … step1`, puis déclarer les étapes avec `{"mark": "step1"}`. Montage et contrôle normaux : planches, OCR, cadres verts lus sur la planche. Ce chemin n'a pas encore été testé (01/12/2026).

## Vérifié

- **01/12/2026, `window_rec`.**
  - Test sur une fenêtre WinForms (`gds-capture-test`, horloge) : source `window:2100012:0` choisie sans sélecteur, début calculé juste à ±0,1 s ; la fenêtre de l'enregistreur qui la recouvrait n'apparaît pas.
  - Prises de la GitHub Copilot app du run `2026-12-01-github-copilot-app-scenarios-3-et-5-dans-l-app-e` : S3 (244 s), S5 (176 s), résultats (71 s), 1920x1140 (écran à 125 %), H.264, 21 à 22 i/s ; aucune intervention humaine demandée.
- **Interface sombre de l'app.**
  - Une page ou un panneau qui s'ouvre change peu l'image : score `scene` de 0,02 à 0,1.
  - Deux vues détail de même mise en page restent sous 0,02.
  - C'est pourquoi `cut` combine `scene` et `freezedetect`.

## Historique : Clipchamp

- **Bureau** (Clipchamp 4.7, piloté par Computer Use).
  - 30/11/2026 21:42, session 7dd4af01 : enregistrement de la fenêtre « GitHub Copilot » après `pressKey("space")` sur la vignette du sélecteur « Choose what to share », puis « Share » ; copie WebM 1920x1080 dans Téléchargements après « Save and edit ».
  - Échecs : 30/11 22:21 (le sélecteur ignore les clics en arrière-plan ; `getDisplayMedia` exige un vrai geste de l'utilisateur) et 01/12 09:59 (fenêtre réduite : clics ignorés, enregistrement jamais sauvegardé).
  - `desktop_take.py collect --file <webm>` sait encore ranger un tel enregistrement ; pour un enregistrement fait par l'utilisateur : `import_recording.py`.
- **Web** (`videohub.aspx`, 01/12/2026), dans un profil Edge dédié connecté par SSO.
  - Enregistreur dans l'iframe `StreamCameraEmbed.aspx` : « Start screen recording », décompte de 3 s, limite de 15:00, « Stop and review », « Download recording ».
  - Sortie fixe en 1280x720, sans réglage de qualité ; l'invite micro d'Edge est une page `edge://permission-request-dialog/`.
  - Abandonné pour `window_rec` (résolution native, pas de limite de 15 min, pas de compte) : choix de Thierry « qualité native » le 01/12/2026.
