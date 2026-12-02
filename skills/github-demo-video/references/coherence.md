# Cohérence : scénario, feature GitHub, discours de vente

Exigence de Thierry (02/12/2026) : « que le contenu du records soit coherent avec le scenario, la feature de github et
le discours de vente. » Une vidéo est cohérente quand :
- **scénario** : chaque étape du scénario du brief est montrée, ou l'écart est déclaré, et rien de ce qui est montré ou
  dit ne le contredit ;
- **feature** : ce qui est dit de la feature GitHub (capacités, statut GA ou preview) est documenté, sourcé et daté, et
  ce qui est dit de la démo est vrai au moment où on le dit ;
- **discours de vente** : la vidéo suit un arc problème → capacité → preuve → valeur → question, adapté au public,
  autour d'un message clé.

Outil : `tools/coherence.py` ; fiche : `<projet>\coherence.json` ; exemple complet : `templates/coherence.example.json`
(brief « Corriger une alerte CodeQL avec Copilot Autofix », sources consultées le 02/12/2026).

## Quand

| Étape (SKILL.md) | À faire | Contrôle |
|---|---|---|
| Cadrage, avant toute action réelle | `coherence.py init`, compléter la fiche, `coherence.py table --write` (fiche dans `plan.md`) | `lint --stage plan` |
| Actions réelles | déclarer un écart **avant** d'agir ; chaque preuve obtenue fait passer son affirmation à `verified` | — |
| Storyboards | chaque scène porte `"plan": "<id>"` ; la narration ne dit que des affirmations vérifiées | `lint --stage storyboard`, avant la voix |
| Après le montage | `frames`, regarder les planches, `verdict` scène par scène | `lint --stage final` |
| Rendu, livraison | `render.py` finit « à vérifier » tant que `lint --stage final` échoue | README, `status.json` |

- **Mode plan** : la fiche (sortie de `table`) et ses écarts font partie du plan présenté à l'utilisateur ; rien
  d'irréversible avant sa validation (`approval: "user"`).
- **Autopilot** : décider, déclarer (`approval: "autopilot"`), le dire dans le compte rendu final.

## La fiche coherence.json

| Champ | Contenu |
|---|---|
| `audience`, `key_message` | `{"text", "origin"}` ; `origin` : `brief`, `deduced` (déduit du scénario par l'agent), `user` (donné par l'utilisateur), `narrative` (sources de l'utilisateur) |
| `sales` | `angle` (ce qui compte pour ce public), `problem`, `capability`, `value`, `question`, `link` (comment la question découle du message clé), `origin` |
| `features` | `id`, `name`, `aliases`, `status`, `source` `{url, date, quote}`, `note`, `shown` (`false` + `why` : citée, pas montrée) |
| `steps` | `id`, `quote` (mot pour mot), `origin` (`scenario`, `proofs`), `kind` (`show` : à filmer ; `context`), `deviation` |
| `scenes` | scènes prévues : `id`, `sid` (vidéo), `type`, `label`, `step`, `feature`, `pitch`, `proof` (preuve visible attendue), `expect` (textes attendus à l'écran, pour l'OCR), `action` (action réelle qui produit la preuve), `env`, `claims`, `dropped` |
| `claims` | affirmations : `id`, `text`, `kind` (`feature`, `run`, `figure`, `context`), `status` (`planned`, `verified`, `rejected`), `source` `{url ou evidence, date, quote, narrative}`, `expected` |
| `deviations` | écarts : `id`, `kind` (`staging`, `action`, `omission`, `substitution`), `what`, `why`, `approval` (`brief`, `user`, `autopilot`, `pending`), `disclose` `{where, text: {<langue>}}`, `reversible`, `undo`, `state` (`planned`, `done`, `reverted`), `keep`, `claims` |
| `narrative_sources` | sources de discours de l'utilisateur : `id`, `ref` (chemin local ou URL), `public` (`false` par défaut), `use` |
| `review` | relecture, écrite par `verdict` |

`init` reprend du brief : `audience`, `key_message`, `features`, `proofs`, `narrative_sources` (champs facultatifs du
canvas, [brief-et-paliers.md](brief-et-paliers.md)) ; ce qui manque est déduit au cadrage par l'agent (`origin: "deduced"`).

## Fidélité au scénario

- `init` découpe le scénario en phrases, puis sur « puis », « then »… L'agent affine : une étape = une action ou une
  preuve visible, citée mot pour mot (apostrophes, guillemets et espaces ne comptent pas). Chaque phrase du scénario doit
  être citée à 80 % au moins par des étapes.
- Étape `show` : au moins une scène filmée (`clip`) la montre. Étape `context` : n'importe quelle scène la porte.
- Ce qui ne sera pas montré comme demandé est un écart déclaré (`omission`, `substitution`), relié à l'étape
  (`deviation`) ou à la scène retirée (`dropped`).
- Une scène filmée hors scénario est permise si elle sert l'arc de vente (avertissement).
- Chaque scène prévue correspond à une scène de storyboard (`"plan"`), avec les mêmes scènes dans toutes les langues.

## Vérité de la feature

- **Statut** : une source datée qui le dit en toutes lettres (changelog « generally available », page de documentation
  « public preview »). L'absence de mention « preview » n'est pas une source. Introuvable : `unknown` + `note`
  (« je ne sais pas ») et aucune pastille de statut.
- **Pastilles** « Nom · statut » (outro) : le statut affiché est celui de la fiche (contrôlé par `lint`).
- **Capacités** (affirmations `feature`) : docs.github.com, changelog, blog GitHub, avec URL, date de consultation et
  citation exacte. Sourcées dès le cadrage : on ne construit pas une démo sur une capacité supposée.
- Une feature de la fiche est montrée par au moins une scène filmée, sinon `shown: false` + `why`.

## Affirmations

- Tout fait dit dans la narration ou écrit à l'écran est une affirmation d'une scène prévue (`claims`).
- `run` (fait de la démo) : `planned` au cadrage, avec `expected` (la preuve attendue) ; `verified` quand la preuve
  existe : `url` (alerte, pull request, run, commit) ou `evidence` (sortie d'API, ligne de `events.jsonl`, horodatage
  d'un clip), avec `date`.
- `lint --stage storyboard` refuse une scène qui dit une affirmation non vérifiée. Cas du 02/12/2026 : la narration
  « We added Java to its languages » était écrite avant que ce soit vrai, et l'ajout revient à GitHub, pas à l'équipe
  (affirmations C2 et C3 de l'exemple).
- `figure` (chiffre) : mesuré (`evidence`) ou publié (`url` + `quote`, en disant qui publie et quand : « D'après GitHub,
  programme bêta, 14/08/2024 »). Jamais estimé. Une scène `data` affiche sa source (`footnote`).
- `context` : fait général (CWE, OWASP…) avec une source publique.
- `rejected` : fausse ; aucune scène ne la dit.

## Arc de vente

- Problème du client, pour ce public → capacité GitHub → preuve à l'écran → valeur → question au client. Chaque vidéo
  porte les cinq rôles (`pitch` de ses scènes prévues), s'ouvre sur le problème et finit sur la question.
- `angle` : ce qui compte pour ce public (CTO : risque, délai, gouvernance ; équipe de développement : le quotidien, le
  workflow ; RSSI : couverture, preuves, contrôle).
- `link` : en une phrase, comment la question découle du message clé.
- Sources de discours de l'utilisateur (pitch, deck, battlecard) : `narrative_sources` du brief, lues au cadrage, jamais
  copiées dans le repository de la skill (templates, références, tests) ni dans un livrable. Une affirmation qui n'a
  qu'une source interne ne se dit pas dans la vidéo.

## Écarts, mises en scène et actions fortes

À déclarer **avant** d'agir :
- `staging` (mise en scène) : ce qui est fabriqué pour la démo (code, données, état d'un environnement). Toujours dit
  dans la vidéo : `disclose.text` par langue, retrouvé mot pour mot dans `disclose.where` (`footer`, `caption`,
  `headline`, `narration`, `any`) de chaque storyboard (`disclose.sids` pour limiter à certaines vidéos).
- `action` (action forte) : contourner un ruleset ou une protection de branche, push direct sur main, `skip-checks`,
  changer un réglage de repository ou d'organisation, désactiver une fonction de sécurité, supprimer, force push, créer
  hors du périmètre de la démo. `reversible` ; temporaire : `undo`, puis `state: "reverted"` une fois annulée (sinon
  `keep` + raison).
- `omission`, `substitution` : une étape non montrée, ou montrée autrement que demandé.
- `approval` : `brief` (demandé), `user` (validé par l'utilisateur, en mode plan ou par message ; l'ancienne valeur `user` est encore lue), `autopilot` (décidé par l'agent, à
  signaler), `pending` (à valider ; refusé après le cadrage).
- Le README de livraison liste les écarts (`render.py`) ; le compte rendu final aussi.

## Relecture : frames, puis verdict

- Après le montage (`edits`), et de nouveau pour toute scène dont la narration, un texte, la preuve, le montage ou le
  clip change (`--scenes <id>`).
- `frames` : pour chaque scène filmée, une ou deux images des segments montés (début et fin), l'OCR de ces segments
  (une image toutes les 2 s), les textes `expect` trouvés ou non, la narration et les textes à l'écran de chaque langue,
  la preuve attendue et les affirmations : planches `build\coherence\review_NN.jpg` (deux scènes par planche ;
  `review_<scènes>_NN.jpg` pour une relecture partielle, `--scenes`) et `frames.md` (toutes les scènes, celles qui ont
  changé depuis leur planche marquées « PÉRIMÉE »). Mesuré le 02/12/2026 : 15 s pour 4 scènes filmées.
- Regarder chaque planche : la preuve attendue est-elle à l'image ? La narration dit-elle ce qu'on voit, sans plus ?
  Les textes à l'écran sont-ils vrais ? Puis `verdict <projet> <scène> ok|ko --note "..."`.
- `verdict ok` est refusé si un texte `expect` manque à l'OCR (sauf `--note` qui dit pourquoi la preuve est quand même
  visible), ou si la scène a changé depuis la planche (empreinte : textes, preuve, affirmations, montage, clips).
- Prises aveugles de la GitHub Copilot app : ni image ni OCR. `frames.md` donne le rapport de prise
  (`takes\*.report.json` : outils appelés, prompt et messages de la scène) ; verdict d'après les logs, `--note`
  obligatoire ; la vidéo reste « à valider » par l'utilisateur.
- Vérifié le 02/12/2026 sur une copie du run EBC du 30/11/2026 : la légende « The repository's “Demo Launcher” canvas »
  nomme un canvas dont le nom n'apparaît ni sur les images de début et de fin des segments montés, ni à l'OCR (une
  image toutes les 2 s) : `[ABSENT]` sur la planche.

## Ce que contrôle lint

Chaque étape reprend les contrôles des précédentes ; code de sortie 1 s'il y a une erreur ; le résultat va aussi dans
`status.json` (`coherence`), lu par le canvas.

| Étape | Erreurs |
|---|---|
| `plan` | message clé, public, arc de vente (`angle`, `problem`, `capability`, `value`, `question`, `link`) ; features avec statut sourcé et daté ; chaque phrase du scénario et chaque preuve du brief citée par une étape ; chaque étape montrée par une scène (filmée pour `show`) ou reliée à un écart ; scènes filmées avec preuve, action et environnement du brief ; affirmations `feature` et `context` sourcées, `run` et `figure` avec leur preuve attendue ; scène `data` avec un chiffre ; cinq rôles de l'arc ; écarts complets (mise en scène dite dans chaque langue, action forte avec `reversible`, `undo`) |
| `storyboard` | chaque scène de storyboard renvoie à une scène prévue du même type ; mêmes scènes dans toutes les langues ; affirmations dites seulement si `verified` ; aucun texte provisoire (TBD, TODO, à compléter…) ; pastilles de statut = fiche ; scène `data` avec `footnote` ; mise en scène dite dans le storyboard ; chaque vidéo porte les cinq rôles et finit sur la question ; écart `pending` refusé |
| `final` | aucune scène prévue non filmée (`PENDING_`, clip absent) ; chaque scène filmée relue (`verdict ok`) et inchangée depuis ; actions fortes temporaires annulées |

Avertissements : termes techniques en français dans la fiche (lexique), statut `unknown`, scène filmée sans `expect`
ou hors scénario, affirmation inutilisée, écart `pending` au cadrage, source de feature hors de GitHub.

## Lien avec le rendu

- `render.py` (rendu complet ou `--publish-only`) lance `lint --stage final` : s'il échoue, la production finit
  « à vérifier », même si la QA est bonne, avec le premier problème dans le message.
- README de livraison : section « Cohérence » (public, message clé, features et statuts sourcés, écarts et mises en
  scène, relecture), sans les sources internes.
- Une production sans fiche (runs d'avant le 02/12/2026) finit « à vérifier » à son prochain rendu.

## Commandes

| Besoin | Commande |
|---|---|
| Créer la fiche depuis le brief | `python <skill>\tools\coherence.py init <projet>` |
| Contrôler la fiche | `python <skill>\tools\coherence.py lint <projet> --stage plan\|storyboard\|final [--json]` |
| Fiche dans `plan.md` (plan à valider) | `python <skill>\tools\coherence.py table <projet> --write` |
| Planches de relecture | `python <skill>\tools\coherence.py frames <projet> [--scenes <id> …] [--dry-run]` |
| Enregistrer la relecture d'une scène | `python <skill>\tools\coherence.py verdict <projet> <scène> ok\|ko --note "..."` |
| État des relectures | `python <skill>\tools\coherence.py verdict <projet> --list` |
