# Écrire la narration (fr, en, es, pt)

## Principes

- Une scène = un message, 8 à 18 s de voix. Pourquoi (le problème du client) → comment (ce qu'on voit) → valeur.
- Ne pas paraphraser le texte affiché ; la narration commente l'écran du moment.
- Chiffres réels uniquement, écrits en lettres dans la narration (« quarante-quatre AI credits ») et en chiffres à l'écran.
- Pas de « # » dans la narration (« l'issue 58 », « la pull request 64 ») ; pas d'identifiant de modèle brut
  (`gpt-6.1-sol`) dans la voix : le dire en clair ou le laisser à l'écran.
- La question finale (`outro`) s'adresse au client : « Question pour vous : … ».

## Termes techniques : écrits en anglais, lus sans changer d'accent

- Source de vérité : `lexicon/lexicon.json` (+ ajouts personnels `~/.copilot/github-demo-studio/lexicon.user.json`).
  Tableau lisible : `lexicon/LEXIQUE.md` (`python tools/lexicon.py markdown > lexicon/LEXIQUE.md`).
- fr/es/pt (`terms_mode: "native"`, depuis le 30/11/2026) : la voix de la langue lit toute la phrase, termes
  compris, avec son accent. Un terme qu'elle prononce mal porte une réécriture `say_fr` / `say_es` / `say_pt`,
  lue par la même voix via `<sub alias>` (« GitHub » → « Guite-heub », « review » → « riviou », « commit » → « commite »).
  Un terme composé sans réécriture propre reprend celles de ses mots (« GitHub Copilot app » → « Guite-heub
  Copilot app ») ; `say_fr` égal au terme = « tel quel » (bloque cette composition).
- Ne pas basculer en anglais au milieu d'une phrase (`<lang xml:lang="en-US">`, mode `switch` du 29/11) : le terme
  isolé sonne plus anglais, mais l'accent saute avant et après (retour de Thierry ; fluidité mesurée 88,0 contre 92,2,
  et la dictée française ne comprend plus que 34 % des termes, contre 82 % avec les réécritures).
- Narration anglaise : `say` = forme orale (« CodeQL » → « Code Q L », « GHE.com » → « G H E dot com »). Les sigles
  courants restent lus dans la langue (MCP, API, CI, PR, IA, SQL, GA).
- Nouveau terme ou doute :
  - `python tools/pron_check.py --lang fr --terms "<terme>" [--say "<réécriture>"] --save-audio <dossier>` :
    trois lectures dans une phrase (telle quelle, réécrite, bascule anglaise), proximité anglaise sur 100 et
    « compris » par la dictée de la langue ; même test dans le canvas (onglet Lexique, bouton « Garder »).
  - `python tools/pron_tune.py --lang fr --project <projet> --out tune.json --apply` : essaie les candidats de
    `lexicon/candidates.json` pour chaque terme des narrations, dans une phrase type, et garde la meilleure lecture.
  - `python tools/pron_context.py --project <projet> --lang fr --tune tune.json --apply user` : rejoue chaque lecture
    candidate dans toutes les narrations qui contiennent le terme et garde celle que la dictée comprend le plus
    souvent (fluidité de la scène surveillée). Indispensable : le 30/11, « poule ri-kouest » (pull request) était
    compris dans la phrase type, mais dans les 15 occurrences des narrations la dictée n'a écrit « pull request »
    que 5 fois (6 fois « poule ») ; « ichiou » (issue) n'a jamais été compris (« les chiots ») ; « kanne-vasse »
    (canvas) a été entendu « canevas ». Ces trois termes sont restés tels qu'écrits ou ont changé de réécriture.
  - `python tools/voice_eval.py --project <projet> --lang fr --variants A=plain C=native` : effet sur les phrases
    entières (fluidité, mots voisins des termes, termes compris), à citer dans le README.

### Français : genre et tournures

la GitHub Copilot app (l'app) · la pull request · l'issue (une issue) · la sub-issue · l'epic (une epic) ·
le repository / le repo · le commit · le push · le merge (« avant le merge », « faire le merge ») · la code review /
la review · le reviewer · le workflow, l'agentic workflow · le build · la CI · le pipeline · le check · le prompt ·
le token · le model picker · le canvas · le worktree · la sandbox · le code scanning · le secret scanning ·
la push protection · le ruleset · le lock file · les logs · le timeout · « en draft » · les screenshots ·
la feature · le fix · le backlog · le board · la timeline · l'artifact · la preview.

- Éviter les participes francisés (« mergé », « pushé ») : la synthèse vocale les lit mal → « le merge du fix »,
  « son commit arrive sur la branche ».
- Garder le français pour les mots non techniques (sécurité, tests, équipe, alerte, branche, agent, session).
- « Fusion » avec majuscule = Copilot Fusion ; ne jamais écrire « fusion » pour merge.

### English

Natural, concise US English; same facts and structure as the French storyboard. Dates « Nov 26, 2026 ».
« Question for the customer » as the outro kicker. Product names exactly as in the GitHub UI.

### Español / Português

Mêmes règles : termes du lexique en anglais (« la pull request », « el commit », « el merge », « el workflow » ;
pt : « o pull request », « o commit », « o merge », « o GitHub Copilot app »). Les listes `avoid` du lexique
signalent les traductions maladroites (« solicitud de extracción », « mesclagem », « fluxo de trabalho »…).
Faire relire par un locuteur natif avant une diffusion externe ; le signaler dans le compte rendu sinon.

## Voix

| Langue | Voix par défaut | Autres |
|---|---|---|
| fr | fr-FR-VivienneMultilingualNeural | fr-FR-RemyMultilingualNeural, fr-FR-LucienMultilingualNeural |
| en | en-US-AvaMultilingualNeural | en-US-AndrewMultilingualNeural, en-US-EmmaMultilingualNeural, en-US-BrianMultilingualNeural, en-GB-AdaMultilingualNeural |
| es | es-ES-XimenaMultilingualNeural | es-ES-ArabellaMultilingualNeural, es-ES-TristanMultilingualNeural, es-MX-DaliaMultilingualNeural |
| pt | pt-BR-ThalitaMultilingualNeural | pt-BR-MacerioMultilingualNeural |

Toutes ces voix acceptent `<lang>` pour en-US, es-ES, fr-FR, pt-BR et pt-PT (liste Azure vérifiée le 29/11/2026) ;
`<lang>` ne sert plus qu'à faire lire une narration pt-PT par la voix pt-BR (phrase entière), jamais pour un terme.
Voix HD `*:DragonHDLatestNeural` (fr, es, pt, en) disponibles sur la ressource, mais écartées le 30/11/2026 en
français : fluidité 85 à 86 contre 92 pour Vivienne standard, narration 14 % plus longue.
Authentification : jeton Azure AD (`az account get-access-token --scope https://cognitiveservices.azure.com/.default`),
point de terminaison des réglages du Studio (onglet Réglages du canvas, `settings.json`), ou `AZURE_SPEECH_ENDPOINT` ;
sans endpoint, seules les versions sans voice-over se rendent.
