# Brief, paliers de durée et environnements

## brief.json

```json
{
 "id": "2026-12-02-agents-paralleles",
 "created": "2026-12-02T09:30:00+01:00",
 "title": "Agents en parallèle",
 "scenario": "Texte libre de l'utilisateur : contexte client, message clé, ce qu'il faut prouver.",
 "audience": "CTO d'une banque, équipe plateforme",
 "languages": ["fr", "en"],
 "voices": {"fr": "fr-FR-VivienneMultilingualNeural", "en": "en-US-AvaMultilingualNeural"},
 "locales": {"pt": "pt-BR"},
 "slides": true,
 "voiceover": "with",
 "duration_tier": "3",
 "environments": ["demo-repo", "copilot-app"],
 "environment_details": [ { "...": "copie des fiches de environments.json au lancement" } ],
 "desktop_consent": false,
 "notes": "Contraintes, éléments à éviter, date de l'événement…",
 "key_message": "Trois agents conçoivent la même feature en parallèle ; l'équipe choisit sur pièces, sans perdre la gouvernance.",
 "features": ["Copilot coding agent", "Rulesets"],
 "proofs": ["Les trois pull requests côte à côte", "La review humaine exigée par le ruleset"],
 "narrative_sources": ["<chemin local ou URL du pitch>"],
 "output_dir": "C:\\Users\\<utilisateur>\\Downloads\\2026-12-02\\2026-12-02-agents-paralleles"
}
```

- Champs facultatifs (canvas), repris par la fiche de cohérence (`coherence.py init`, [coherence.md](coherence.md)) ;
  ce qui manque est déduit au cadrage par l'agent :
  - `key_message` : le message clé, en une phrase ;
  - `features` : les features GitHub à montrer (liste, ou une par ligne) ; leur statut (GA, preview) est sourcé et daté
    au cadrage ;
  - `proofs` : ce qui doit être visible à l'écran (liste, ou une par ligne) ; chaque preuve devient une étape de la
    fiche, montrée par une scène filmée ;
  - `narrative_sources` : sources du discours de vente de l'utilisateur (chemins locaux ou URL : pitch, deck, battlecard),
    lues au cadrage, jamais copiées dans le repository de la skill ni dans un livrable ; internes par défaut.
- `languages` : codes du lexique (`fr`, `en`, `es`, `pt`). Une vidéo par langue et par storyboard ; la structure
  des scènes est **identique** dans toutes les langues (mêmes clips, mêmes décisions de montage).
- `locales.pt` : `pt-BR` par défaut ; `pt-PT` est possible (voix brésilienne multilingue, texte balisé `pt-PT` :
  il n'existe pas de voix multilingue pt-PT chez Azure, liste vérifiée le 29/11/2026).
- `slides` : `true` = cartes de titre (`hook`), listes (`text`), chiffres (`data`), question finale (`outro`) ;
  `false` = uniquement des séquences filmées (`clip`) : l'accroche et la question passent dans la narration de la
  première et de la dernière séquence.
- `voiceover` : `with` (défaut) = narrée, la durée des scènes suit la voix ; `without` = piste muette, la durée suit
  le temps de lecture des textes à l'écran (3 mots/s) et le montage à vitesse ×1 (pas de synthèse vocale) ;
  `both` = les deux versions de chaque vidéo. Fichiers sans voice-over : `_sans-voice-over` (fr), `_no-voice-over`
  (en), `_sin-voice-over` (es), `_sem-voice-over` (pt). Sans voice-over, le texte à l'écran doit porter le
  message : titres et légendes complets, chiffres lisibles ; une version sans voice-over et sans slides n'a que
  les `headline` et `caption` des séquences filmées.

## Paliers de durée

Débits mesurés (29/11/2026) : fr Vivienne ≈ 190 mots/min, en Ava ≈ 155 mots/min. es et pt : mesurer sur la
première scène (`tts.py`, puis mots / secondes) et ajuster. La narration occupe environ 85 % du temps de la vidéo.
Sans voice-over, les durées ne dépendent plus de ce tableau de mots : compter environ la durée des séquences
filmées à vitesse ×1 + 1,2 s par séquence, et 4 à 8 s par carte de titre (S3 EBC : 58,5 s sans voice-over).

| Palier | Durée cible | Forme | Scènes | Mots de narration (fr / en) | Séquences filmées |
|---|---|---|---|---|---|
| 1 | 45 s à 1 min 30 | 1 vidéo, 1 idée | 4 à 7 | 130 à 230 / 110 à 190 | 3 à 5, accélérées jusqu'à ×2,5 |
| 3 | 2 min 30 à 3 min 30 | 1 vidéo, 2 ou 3 temps | 10 à 14 | 400 à 560 / 330 à 460 | 7 à 10 |
| 5 | 4 min 30 à 5 min 30 | 1 vidéo en chapitres | 15 à 22 | 700 à 900 / 580 à 740 | 11 à 16 |
| 15 | 13 à 17 min | série : 1 intro + 3 à 5 vidéos de 3 à 4 min (un chapitre chacune) | 40 à 60 au total | par vidéo : palier 3 | 25 à 40, vitesse ≤ ×1,5 pour les gestes clés |
| 30 | 27 à 33 min | parcours : 6 à 8 vidéos + run-sheet pour les parties en direct | — | par vidéo : palier 3 ou 5 | — |
| 30+ | > 30 min | bibliothèque de modules (2 à 5 min) + run-sheet + guide d'animation | — | — | — |

- Une vidéo ne dépasse jamais ~6 min : au-delà, découper (chapitres = vidéos séparées, nommées `Sx_Chap1…`).
- Palier 15 et plus : prévoir les temps morts réels (sessions d'agents de 5 à 60 min) : filmer le résultat
  (timeline de la PR, onglet Agents, page miroir de la session) plutôt que l'attente.
- Avec slides : 1 `hook` + 1 `outro` par vidéo ; au plus 1 `data` ou `text` pour 4 séquences filmées.

## Environnements

Fiches dans `~/.copilot/github-demo-studio/environments.json` (gérées par le canvas, champ `default` = présélectionné) :

```json
{ "id": "demo-repo", "label": "OctoCAT Supply (démo) + Project #12", "kind": "repository",
  "host": "github.com", "url": "https://github.com/my-org/octocat-supply",
  "extra_urls": ["https://github.com/orgs/my-org/projects/12/views/1"], "account": "my-login",
  "gh_env": "", "content": "rempli (données fictives)",
  "access": "contribute", "can_create": false, "can_bypass": false, "can_delete": false,
  "permissions": "Écriture : ce repository et le Project #12 seulement ; le reste de l'organisation en lecture seule.",
  "app_project_id": "<id du repository dans la GitHub Copilot app>", "local_path": "",
  "edge_profile": "demo-repo", "default": true,
  "check": { "at": "2026-12-03T08:00:00Z", "ok": true, "login": "my-login", "via": "compte my-login de l'app",
             "scope": "repo", "level": "push", "level_label": "Write", "warning": "" } }
```

- `account` : login GitHub de l'environnement. La session de production et « Vérifier l'accès » (canvas) utilisent le
  compte de la GitHub Copilot app pour cet hôte et ce login (variable `COPILOT_GH_ACCOUNT_<hôte>_<login>`), sinon le
  compte par défaut de l'app (même hôte), sinon la connexion de `gh` sur le PC (`gh auth login`). Vide = compte par
  défaut de l'app.
- `access` : droits de la session de production dans l'environnement :
  - `read` : lecture seule ;
  - `contribute` : issues, branches, pull requests, commentaires ; ni push sur la branche par défaut, ni réglage ;
  - `maintain` : en plus, fusionner, labels, Projects, workflows ; ni réglage de sécurité, ni ruleset ;
  - `admin` : en plus, réglages du repository ou de l'organisation (fonctionnalités, sécurité) ;
  - vide : non précisés (fiches d'avant le 03/12/2026) ; seul `permissions` compte alors.
  `can_create` (créer repositories, organisations, données), `can_bypass` (contourner les rulesets, push direct sur la
  branche par défaut), `can_delete` (supprimer ce qu'elle a créé) : autorisations en plus. `permissions` : précisions
  en texte libre. Au-delà : demander à l'utilisateur, ou mettre en scène et le déclarer dans la fiche de cohérence.
- `check` : dernier « Vérifier l'accès » du canvas : login, rôle réel (repository : Read, Triage, Write, Maintain,
  Admin ; organisation et enterprise : Member, Owner), `warning` quand le rôle réel est sous les droits déclarés ou que
  le login n'est pas celui de la fiche. Effacé quand l'hôte, l'URL, le compte ou `gh_env` changent.

- `gh_env` (facultatif) : préfixe pour `gh` quand le compte n'est pas celui par défaut (ex. GHE.com :
  `GH_HOST=<tenant>.ghe.com GH_TOKEN=$env:COPILOT_GH_ACCOUNT_...`). Sous PowerShell, définir `$env:GH_HOST` et `$env:GH_TOKEN`.
- `edge_profile` : nom du profil Edge de tournage (`%LOCALAPPDATA%\github-demo-studio\profiles\<nom>`), connecté
  une fois par l'utilisateur, lui-même (mot de passe, SSO, MFA) : canvas, « Connecter le profil de tournage »
  (`capture/login.mjs`) ; « Vérifier le profil » = `login.mjs --check`, sans fenêtre. Un profil par hôte et par compte.
  Dernier état : `~/.copilot/github-demo-studio/logins/<id>.log`. Un profil ouvert par Edge (une production filme) n'est
  jamais rouvert par le canvas.
- `app_project_id` : id du repository dans la GitHub Copilot app (pour `create_session` / `open_issue_session`).
- **App de bureau** (`kind: "app"`, scènes hors navigateur, [hors-navigateur.md](hors-navigateur.md)) :
  - champs :
    - `app_id` : `com.github.githubapp` ;
    - `window_title` : titre exact de la fenêtre enregistrée, « GitHub Copilot » ;
    - `observe` : `blind` si Computer Use refuse l'app (montage d'après les journaux, vidéo « à valider ») ou
      `open` ;
    - `drive` : `native-tools` (outils de l'app depuis une conversation de scène) ou `computer-use` ;
    - `recorder` : `window_rec` (depuis le 01/12/2026 ; `clipchamp` pour les fiches plus anciennes).
  - Fiche `copilot-app` créée le 30/11/2026.
  - Brief : `desktop_consent: true` quand l'utilisateur autorise, dans le canvas, l'enregistrement automatique de la
    fenêtre. Sans cette autorisation, la session demande avant d'enregistrer, ou met « à filmer ».
- Environnement vide (« partir de zéro ») : créer org/repository/données fictives dans le plan, avec des noms
  explicites (`demo-…`), et les lister dans le README de livraison (ce qui a été créé, à supprimer ou non).
