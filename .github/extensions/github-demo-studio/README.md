# Studio démos GitHub (canvas `github-demo-studio`)

Canvas de la GitHub Copilot app pour produire, de façon répétable, des vidéos de démo GitHub (narrées ou
sans voice-over) avec la skill `github-demo-video`. Il s'ouvre dans n'importe quelle conversation. Dans une session
ouverte sur le repository `github-demo-studio`, la copie de la branche (`.github/extensions/`) se charge aussi, mais ne
déclare pas de canvas tant que le canvas est installé (`~/.copilot/extensions`), sauf si le checkout contient un
fichier `.branch-canvas` : elle s'appelle alors « Studio démos GitHub (branche X) ». Le lexique et le test de
prononciation utilisent la skill du même checkout ; les productions utilisent toujours la skill installée
(`~/.copilot/skills/github-demo-video`).

## Onglets

- **Nouvelle démo** : titre, scénario, public, langues (fr, en, es, pt) et voix, avec ou sans slides, avec ou sans
  voice-over (ou les deux versions ; sans voice-over, les choix de voix sont masqués), palier de durée
  (1, 3, 5, 15, 30 min, plus), environnements (présélection), notes. « Aperçu du prompt », « Enregistrer le brief »,
  « Lancer la production » (nouvelle session de l'app, sans repository ou dans le repository d'un environnement, en
  autopilot, interactif ou plan d'abord). Le canvas crée la session lui-même quand l'app le lui permet ; sinon
  (conversation reprise sans nouvel échange : « Tool 'create_session' does not exist. », 02/12/2026), il confie la
  création à l'agent de la conversation où il est ouvert (message « Studio démos GitHub : création de la session de
  production… »), puis enregistre le lien de la session dans Productions. Le prompt complet est aussi écrit dans
  `runs/<id>/kickoff.md`.
  Démo de la GitHub Copilot app elle-même (environnement « app de bureau » `copilot-app`, présélectionné) : prise hors
  navigateur.
  - Un enregistreur automatique (`window_rec`, Edge dédié) filme la seule fenêtre de l'app, sans son ni personne dans
    la boucle, pendant qu'une conversation de scène, un Project ou la session de production ouvre les vues avec les
    outils de l'app.
  - La case « J'autorise l'enregistrement automatique… » donne l'accord pour cet enregistrement ; sans elle, la
    session demande.
  - Computer Use refuse l'app : la session ne regarde pas ces images, et la production finit « à valider ».
  - Ce que les outils de l'app ne savent pas ouvrir (menus, réglages) reste en tournage à deux.
  - Procédure : `references/hors-navigateur.md` de la skill.
- **Productions** : phase (dont « à valider » quand une séquence de l'app a été filmée sans être regardée), message et
  progression lus dans `runs/<id>/status.json` (mis à jour par la session de production avec `tools/status.py`),
  journal, vidéos produites, liens vers la session (un id seul, écrit par `status.py --session`, devient un lien
  `ghapp://sessions/…`) et les dossiers, reprise du brief. « Relancer une session » reprend les choix du dernier
  lancement ; si la production est en cours, le bouton prévient qu'une session y travaille peut-être. « Retirer de la
  liste » (phases `brief`, `bloqué`, `terminé`, `à valider`, `à vérifier`, `à filmer`) déplace le dossier du run dans
  `archive/`. Supprimer, relancer et retirer se confirment par un deuxième clic (pas de boîte de dialogue : l'iframe
  de l'app peut les bloquer).
- **Environnements** : fiches (hôte, URL, compte, préfixe `gh`, contenu, droits de la session de production :
  lecture seule, contribuer, maintenir ou administrer, plus créer, contourner les rulesets, supprimer, et précisions ;
  repository dans l'app, profil Edge de tournage, présélection ; pour une app de bureau : fenêtre à enregistrer,
  identifiant, observation aveugle ou ouverte, pilotage par les outils de l'app ou par Computer Use).
  - « Vérifier l'accès » : `gh api` en lecture seule (utilisateur, droits sur le repository, appartenance à
    l'organisation, enterprise) avec le compte que la session de production utilisera : compte de l'app pour cet hôte
    et ce login, préfixe `gh`, compte par défaut de l'app, puis `gh auth login`. Login, rôle réel et écart avec les
    droits déclarés s'affichent sur la fiche et passent dans le prompt.
  - « Connecter le profil de tournage » : fenêtre Edge visible (`capture/login.mjs`), l'utilisateur se connecte
    lui-même ; « Vérifier le profil » : `login.mjs --check`, sans fenêtre. Un profil qu'Edge utilise (une production
    filme) n'est pas rouvert.
  - Supprimer une fiche ne touche à rien sur GitHub. La fiche livrée (`copilot-app`) n'est ajoutée qu'une fois
    (`seeded.json`) : supprimée, elle ne revient pas.
- **Réglages** : prénom (consignes des sessions de production), langue des comptes rendus, dossier de livraison,
  endpoint Azure Speech et « Tester la voix », comptes GitHub de l'app (noms seulement), prérequis de ce PC (Node.js,
  Python, Git, gh, Edge, runtimes Playwright et Remotion, skill installée, Azure CLI, endpoint).
- **Lexique** : termes techniques gardés en anglais à l'écrit (lexique de la skill + ajouts personnels), avec leur
  lecture par la voix de chaque langue (« Lecture fr / es / pt » : tel quel, réécriture, ou composé des réécritures
  de ses mots). Test de prononciation à écouter : le terme dans une phrase entière, lu tel qu'écrit, réécrit
  (la méthode des vidéos : même voix, même accent) et en bascule anglaise (méthode du 29/11, pour comparer), noté
  par Azure (proximité anglaise sur 100, « compris » par la dictée de la langue). « Garder » enregistre la lecture
  choisie dans le lexique personnel. Ajout d'un terme avec sa « Lecture en français ».

## Données

`~/.copilot/github-demo-studio/` : `settings.json`, `environments.json`, `seeded.json`, `logins/` (états des profils de tournage), `runs/<id>/` (brief, statut, projet complet,
`takes/` pour les prises hors navigateur), `archive/` (productions retirées de la liste), `lexicon.user.json`,
`pron/` (enregistrements des tests, supprimés après 24 h). Vidéos livrées dans `~/Downloads/<date>/<id>/`.

## Actions (agent)

`get_state`, `create_brief` (avec `launch` ; champ `voiceover` : `with`, `without`, `both` ; `desktop_consent`),
`prefill_form`, `launch_run` (`where`, `model`, `mode` omis : ceux du dernier lancement), `archive_run` (`force` pour
une production dont la session s'est arrêtée), `update_run_status`, `upsert_environment` (modification partielle ;
`access`, `can_create`, `can_bypass`, `can_delete` ; `kind: "app"` : `window_title`, `app_id`, `observe`, `drive`),
`check_environment`, `save_settings`, `add_term` (`say_fr`, `say_es`, `say_pt`), `focus`. Brief : champs facultatifs
`key_message`, `features`, `proofs`, `narrative_sources` (fiche de cohérence de la skill).

## Sécurité

Serveur local sur 127.0.0.1 avec jeton par démarrage ; seuls les liens https vers github.com / ghe.com, les liens
`ghapp://sessions/…` et les dossiers sous `runs`, `Downloads` ou `pron` peuvent être ouverts ; un identifiant de
production ne peut pas sortir de `runs/`.

## Tests

`python dev/check.py` lance `dev/test_launch.mjs` (logique) et `dev/e2e_canvas.mjs` (cette extension avec un SDK,
un `gh`, un script de connexion Edge et un Azure Speech simulés, chaque onglet, bouton et action dans Edge headless ;
rien ne s'ouvre, rien ne part vers GitHub ni Azure, les comptes du PC ne sont pas utilisés).
