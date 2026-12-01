# Lexique technique des démos GitHub

Règle : les termes techniques restent en anglais à l'écrit. À l'oral, dans une narration fr/es/pt, la voix garde son accent natif d'un bout à l'autre de la phrase : pas de bascule vers une voix anglaise pour un terme (mode `native`, 30/11/2026). Les termes que la voix native prononce mal ont une réécriture phonétique (« Lecture fr ») lue par la même voix, choisie par mesure (`tools/pron_tune.py`). « tel quel » : le terme est lu tel qu'il est écrit.

Pourquoi : le 29/11, chaque terme était prononcé par la voix en anglais (balise SSML `<lang xml:lang="en-US">`, mode `switch`) ; le terme isolé était plus juste, mais l'accent sautait avant et après le terme (retour de Thierry, 30/11).

Fichier source : `lexicon/lexicon.json` ; ajouts personnels : `~\.copilot\github-demo-studio\lexicon.user.json`.

## Voix par langue

| Langue | Locale | Voix par défaut | Débit (mots/min) | Termes anglais à l'oral |
|---|---|---|---|---|
| Français (fr) | fr-FR | fr-FR-VivienneMultilingualNeural | 190 | voix native + réécritures |
| English (en) | en-US | en-US-AvaMultilingualNeural | 155 | voix anglaise |
| Español (es) | es-ES | es-ES-XimenaMultilingualNeural | 160 | voix native + réécritures |
| Português (Brasil) (pt) | pt-BR | pt-BR-ThalitaMultilingualNeural | 150 | voix native + réécritures |

## Produits et fonctionnalités

| Terme | Lecture fr | Lecture es | Lecture pt | Forme orale (narration EN) | Genre fr | Remarque |
|---|---|---|---|---|---|---|
| GitHub Copilot app, Copilot app | « Guite-heub Copilot app » (composé) | « Guit-job Copilot app » (composé) | « Guit-Râb Copilot app » (composé) |  | féminin | fr: « la GitHub Copilot app », « l'app » ; es: « la GitHub Copilot app » ; pt: « o GitHub Copilot app ». |
| GitHub Copilot | « Guite-heub Copilot » (composé) | « Guit-job Copilot » (composé) | « Guit-Râb Copilot » (composé) |  |  |  |
| GitHub Advanced Security | « Guite-heub Advanced Security » (composé) | « Guit-job Advanced Security » (composé) | « Guit-Râb Advanced Security » (composé) |  |  |  |
| GitHub Code Security | « Guite-heub Code Security » (composé) | « Guit-job Code Security » (composé) | « Guit-Râb Code Security » (composé) |  |  |  |
| GitHub Secret Protection | « Guite-heub Secret Protection » (composé) | « Guit-job Secret Protection » (composé) | « Guit-Râb Secret Protection » (composé) |  |  |  |
| GitHub Enterprise Cloud | « Guite-heub Enterprise Cloud » (composé) | « Guit-job Enterprise Cloud » (composé) | « Guit-Râb Enterprise Cloud » (composé) |  |  |  |
| GitHub Enterprise Server | « Guite-heub Enterprise Server » (composé) | « Guit-job Enterprise Server » (composé) | « Guit-Râb Enterprise Server » (composé) |  |  |  |
| GitHub Enterprise | « Guite-heub Enterprise » (composé) | « Guit-job Enterprise » (composé) | « Guit-Râb Enterprise » (composé) |  |  |  |
| GitHub Actions | « Guite-heub Actions » (composé) | « Guit-job Actions » (composé) | « Guit-Râb Actions » (composé) |  |  |  |
| GitHub Projects | « Guite-heub Projects » (composé) | « Guit-job Projects » (composé) | « Guit-Râb Projects » (composé) |  |  |  |
| GitHub Codespaces | « Guite-heub Codespaces » (composé) | « Guit-job Codespaces » (composé) | « Guit-Râb Codespaces » (composé) |  |  |  |
| GitHub Universe | « Guite-heub Universe » (composé) | « Guit-job Universe » (composé) | « Guit-Râb Universe » (composé) |  |  |  |
| github.com | « Guite-heub.com » (composé) | « Guit-job.com » (composé) | « Guit-Râb.com » (composé) | GitHub dot com |  | URL lue en anglais. |
| GitHub | « Guite-heub » | « Guit-job » | « Guit-Râb » |  |  | Always written « GitHub » (capital H). |
| GHE.com | tel quel | tel quel | tel quel | G H E dot com |  |  |
| Copilot Chat | tel quel | tel quel | tel quel |  |  |  |
| Copilot CLI | tel quel | tel quel | tel quel | Copilot C L I |  |  |
| Copilot coding agent | tel quel | tel quel | tel quel |  | masculin |  |
| Copilot cloud agent | tel quel | tel quel | tel quel |  | masculin |  |
| Copilot code review | « Copilot code riviou » (composé) | tel quel | tel quel |  | féminin |  |
| Copilot Autofix | tel quel | tel quel | tel quel |  |  |  |
| Copilot Fusion | tel quel | tel quel | tel quel |  |  | Fusion tiers: Standard, High, Max. Never translate « Fusion » as merge. |
| Copilot Memory | tel quel | tel quel | tel quel |  |  |  |
| Copilot Spaces | tel quel | tel quel | tel quel |  |  |  |
| Copilot | tel quel | tel quel | tel quel |  |  |  |
| Fusion | tel quel | tel quel | tel quel |  |  | Capital F only = Copilot Fusion. Lowercase « fusion » = merge, to avoid in fr. |
| Agent merge | tel quel | tel quel | tel quel |  | masculin |  |
| Actions | tel quel | tel quel | tel quel |  |  | Capital A only (GitHub Actions). |
| Projects, Project | tel quel | tel quel | tel quel |  |  | Capital P = GitHub Project / project of the app. fr: « le Project ». |
| Codespaces, codespace, codespaces | tel quel | tel quel | tel quel |  |  |  |
| Dependabot | tel quel | tel quel | tel quel |  |  |  |
| CodeQL | tel quel | tel quel | tel quel | Code Q L |  |  |
| Playwright | tel quel | « pléi-rait » | « plêi-ráit » |  |  |  |
| Visual Studio Code | tel quel | tel quel | tel quel |  |  |  |
| VS Code | tel quel | tel quel | tel quel | V S Code |  |  |
| Azure DevOps | tel quel | tel quel | tel quel |  |  |  |
| Azure Boards | tel quel | tel quel | tel quel |  |  |  |
| Azure Pipelines | tel quel | tel quel | tel quel |  |  |  |
| Azure | tel quel | tel quel | tel quel |  |  |  |
| Microsoft Entra ID, Entra ID | tel quel | tel quel | tel quel | Entra I D |  |  |
| Microsoft Foundry | tel quel | tel quel | tel quel |  |  |  |
| Microsoft | tel quel | tel quel | tel quel |  |  |  |
| Jira | tel quel | tel quel | tel quel |  |  |  |
| Jenkins | tel quel | tel quel | tel quel |  |  |  |
| GitLab | tel quel | tel quel | tel quel |  |  |  |
| Bitbucket | tel quel | tel quel | tel quel |  |  |  |
| SonarQube | tel quel | tel quel | tel quel |  |  |  |
| Terraform | tel quel | tel quel | tel quel |  |  |  |
| Kubernetes | tel quel | tel quel | tel quel |  |  |  |
| Docker | tel quel | tel quel | tel quel |  |  |  |
| Node.js | tel quel | tel quel | tel quel | Node J S |  |  |
| Node | tel quel | tel quel | tel quel |  |  |  |
| npm | tel quel | tel quel | tel quel | N P M |  |  |
| TypeScript | tel quel | tel quel | tel quel |  |  |  |
| JavaScript | tel quel | tel quel | tel quel |  |  |  |
| React | tel quel | tel quel | tel quel |  |  |  |
| Swagger | tel quel | tel quel | tel quel |  |  |  |
| OpenAPI | tel quel | tel quel | tel quel | Open A P I |  |  |
| OpenAI | tel quel | tel quel | tel quel | Open A I |  |  |
| Anthropic | tel quel | tel quel | tel quel |  |  |  |
| Slack | tel quel | tel quel | tel quel |  |  |  |
| Teams | tel quel | tel quel | tel quel |  |  |  |
| Claude | tel quel | tel quel | tel quel |  |  | Same reading in all four languages. |
| Codex | tel quel | tel quel | tel quel |  |  |  |
| Vitest | tel quel | tel quel | tel quel | vee test |  |  |
| Autofix | tel quel | tel quel | tel quel |  |  |  |
| AI Scan | tel quel | tel quel | tel quel |  |  |  |

## Vocabulaire du métier (anglais conservé)

| Terme | Lecture fr | Lecture es | Lecture pt | Forme orale (narration EN) | Genre fr | Remarque |
|---|---|---|---|---|---|---|
| README | tel quel | tel quel | tel quel | read me |  |  |
| JSON | tel quel | tel quel | tel quel |  |  |  |
| YAML | tel quel | tel quel | tel quel |  |  |  |
| Markdown | tel quel | tel quel | tel quel |  |  |  |
| pull request, pull requests, pull-request, pull-requests | tel quel | « pul rikuest » | tel quel |  | féminin |  |
| merge request, merge requests | tel quel | tel quel | tel quel |  | féminin |  |
| sub-issue, sub-issues, sub issue, sub issues | tel quel | tel quel | tel quel |  | féminin |  |
| issue, issues | tel quel | tel quel | tel quel |  | féminin | fr : éviter « à l'issue de » (= à la fin de) dans une narration : le lexique le prend pour le terme anglais (lecture faussée dès qu'une réécriture say_fr existe). |
| epic, epics | « èpic » | tel quel | tel quel |  | féminin | fr: « une epic ». |
| backlog, backlogs | tel quel | tel quel | tel quel |  | masculin |  |
| board, boards | tel quel | tel quel | tel quel |  | masculin |  |
| sprint, sprints | tel quel | tel quel | tel quel |  |  |  |
| roadmap, roadmaps | tel quel | tel quel | tel quel |  | féminin |  |
| milestone, milestones | tel quel | tel quel | tel quel |  | féminin |  |
| repository, repositories | tel quel | « ripósitori » | tel quel |  | masculin |  |
| repo, repos | tel quel | tel quel | tel quel |  | masculin |  |
| fork, forks | tel quel | tel quel | tel quel |  |  |  |
| branch, branches | tel quel | tel quel | tel quel |  |  | fr: « branche » (French) is fine too. |
| main | « méyne » | tel quel | tel quel |  |  | Branch name: write « la branche main ». |
| commit, commits | « commite » | tel quel | tel quel |  | masculin |  |
| push, pushes | tel quel | tel quel | tel quel |  | masculin |  |
| pull | tel quel | tel quel | tel quel |  |  |  |
| merge, merges | tel quel | tel quel | tel quel |  | masculin | fr: « le merge », « avant le merge ». |
| merge conflict, merge conflicts | tel quel | tel quel | tel quel |  |  |  |
| rebase | tel quel | tel quel | tel quel |  |  |  |
| cherry-pick | tel quel | tel quel | tel quel |  |  |  |
| diff, diffs | tel quel | tel quel | tel quel |  |  |  |
| code review, code reviews | « code riviou » (composé) | tel quel | tel quel |  | féminin |  |
| review, reviews | « riviou » | tel quel | tel quel |  | féminin |  |
| reviewer, reviewers | « rivioueur » | tel quel | tel quel |  | masculin |  |
| agentic workflow, agentic workflows | tel quel | « ayéntic uórk-flou » | « adjêntic uôrc-flou » |  | masculin |  |
| workflow, workflows | tel quel | tel quel | tel quel |  | masculin |  |
| pipeline, pipelines | tel quel | tel quel | tel quel |  | masculin |  |
| build, builds | tel quel | tel quel | tel quel |  | masculin |  |
| runner, runners | tel quel | tel quel | tel quel |  |  |  |
| status check, status checks | « status tchek » (composé) | tel quel | tel quel |  |  |  |
| check, checks | « tchek » | tel quel | tel quel |  | masculin |  |
| prompt, prompts | « prommpte » | tel quel | tel quel |  | masculin |  |
| token, tokens | tel quel | tel quel | tel quel |  | masculin |  |
| model picker | « modeul pikeur » | tel quel | tel quel |  | masculin |  |
| AI credits, AI credit | tel quel | tel quel | tel quel |  |  |  |
| premium requests, premium request | tel quel | tel quel | tel quel |  |  |  |
| canvas, canvases | « kanvasse » | tel quel | tel quel |  | masculin |  |
| worktree, worktrees | tel quel | « uórk-tri » | « uôrc-tri » |  | masculin |  |
| sandbox, sandboxes | tel quel | tel quel | tel quel |  | féminin |  |
| skill, skills | tel quel | tel quel | tel quel |  | féminin |  |
| hook, hooks | tel quel | tel quel | tel quel |  |  |  |
| custom instructions | tel quel | tel quel | tel quel |  |  |  |
| coding agent, coding agents | tel quel | tel quel | tel quel |  | masculin |  |
| cloud agent, cloud agents | tel quel | tel quel | tel quel |  | masculin |  |
| agentic autofix | tel quel | tel quel | tel quel |  | masculin |  |
| code scanning | tel quel | tel quel | tel quel |  | masculin |  |
| secret scanning | « sicrette scanning » | tel quel | tel quel |  | masculin |  |
| push protection | tel quel | tel quel | tel quel |  | féminin |  |
| ruleset, rulesets | tel quel | tel quel | tel quel |  | masculin |  |
| branch protection | tel quel | tel quel | tel quel |  |  |  |
| CODEOWNERS | tel quel | tel quel | tel quel | code owners |  |  |
| audit log, audit logs | tel quel | tel quel | tel quel |  |  |  |
| security campaign, security campaigns | tel quel | tel quel | tel quel |  |  |  |
| dependency review | « dependency riviou » (composé) | tel quel | tel quel |  |  |  |
| shift left, shift-left | tel quel | tel quel | tel quel |  |  |  |
| Agentic DevOps | tel quel | tel quel | tel quel |  |  |  |
| DevSecOps | tel quel | tel quel | tel quel |  |  |  |
| DevOps | tel quel | tel quel | tel quel |  |  |  |
| platform engineering | tel quel | tel quel | tel quel |  |  |  |
| inner source, innersource, InnerSource | tel quel | tel quel | tel quel |  |  |  |
| developer experience | tel quel | tel quel | tel quel |  |  |  |
| lock file, lock files, lockfile, lockfiles | « loque faïle » | tel quel | tel quel |  | masculin |  |
| logs, log | « logues » | tel quel | tel quel |  |  |  |
| timeout, timeouts | tel quel | tel quel | tel quel |  | masculin |  |
| draft, drafts | tel quel | tel quel | tel quel |  |  | fr: « en draft ». |
| screenshot, screenshots | tel quel | tel quel | tel quel |  |  |  |
| feature, features | tel quel | tel quel | tel quel |  | féminin |  |
| hotfix, hotfixes | tel quel | tel quel | tel quel |  |  |  |
| fix, fixes | tel quel | tel quel | tel quel |  | masculin |  |
| dashboard, dashboards | tel quel | tel quel | tel quel |  |  |  |
| frontend, front-end | « fronnt-ènde » | tel quel | tel quel |  |  |  |
| backend, back-end | tel quel | tel quel | tel quel |  |  |  |
| endpoint, endpoints | tel quel | tel quel | tel quel |  |  |  |
| payload, payloads | tel quel | tel quel | tel quel |  |  |  |
| staging | tel quel | tel quel | tel quel |  |  |  |
| release, releases | tel quel | tel quel | tel quel |  |  |  |
| drawer | « drôheur » | tel quel | tel quel |  |  |  |
| launcher | « laune-cheur » | « láuncher » | tel quel |  |  |  |
| input, inputs | tel quel | tel quel | tel quel |  |  |  |
| end-to-end | tel quel | tel quel | tel quel |  |  |  |
| agentic | tel quel | tel quel | tel quel |  |  |  |
| timeline, timelines | tel quel | tel quel | tel quel |  | féminin |  |
| desktop | tel quel | tel quel | tel quel |  |  |  |
| artifact, artifacts | tel quel | tel quel | tel quel |  | masculin | Issue artifacts (GitHub). |
| public preview | tel quel | tel quel | tel quel |  |  |  |
| preview | tel quel | tel quel | tel quel |  |  |  |

## Libellés d'interface

| Terme | Lecture fr | Lecture es | Lecture pt | Forme orale (narration EN) | Genre fr | Remarque |
|---|---|---|---|---|---|---|
| High | tel quel | tel quel | tel quel |  |  | Fusion tier. |
| Single | tel quel | tel quel | tel quel |  |  | Fusion strategy (Single, Cascade, Critique). |
| Balanced | tel quel | tel quel | tel quel |  |  | Copilot code review effort. |

## Sigles

| Terme | Lecture fr | Lecture es | Lecture pt | Forme orale (narration EN) | Genre fr | Remarque |
|---|---|---|---|---|---|---|
| GHAS | tel quel | tel quel | tel quel | G H A S |  |  |
| CI/CD | tel quel | tel quel | tel quel | C I C D |  |  |
| SBOM | tel quel | tel quel | tel quel | S bomb |  |  |
| GA | tel quel | tel quel | tel quel |  |  | General availability. |
| MCP | tel quel | tel quel | tel quel |  |  | Letters read natively (fr « èm-cé-pé »). |
| API | tel quel | tel quel | tel quel |  |  |  |
| CI | tel quel | tel quel | tel quel |  |  |  |
| PR | tel quel | tel quel | tel quel |  |  | Prefer « pull request » in narration. |
| SQL | tel quel | tel quel | tel quel |  |  |  |
| IA | tel quel | tel quel | tel quel |  |  |  |
| SSO | tel quel | tel quel | tel quel |  |  |  |
| CVE | tel quel | tel quel | tel quel |  |  |  |

## Traductions à éviter (fr)

| Motif | Écrire plutôt |
|---|---|
| `\b(demandes?\|requêtes?) de (tirage\|fusion\|extraction)\b` | pull request |
| `\bdépôts?\b` | repository (ou repo) |
| `(?<!Copilot )\bfusion\b` | merge (« le merge ») |
| `\bfusionn\w*` | merge (« avant le merge », « faire le merge ») |
| `\brevues? de code\b` | code review |
| `\brevues?\b` | review (ou code review) |
| `\brelecteurs?\b` | reviewer |
| `\bflux de travail\b` | workflow |
| `\bworkflows? agentiques?\b` | agentic workflow |
| `\bautofix agentique\b` | agentic autofix |
| `\bcanevas\b` | canvas |
| `\bépiques?\b` | epic |
| `\bsous-(issues?\|tâches?)\b` | sub-issue |
| `\bjetons?\b` | token |
| `\bjournal d'audit\b` | audit log |
| `\bjournaux\b\|\bjournal\b` | logs |
| `\bfichiers? de verrouillage\b` | lock file |
| `\bbrouillons?\b` | draft (« en draft ») |
| `\bcorrectifs?\b` | fix |
| `\bconsignes?\b` | prompt (ou instructions) |
| `\bcopies? de travail\b` | worktree |
| `\bdélai (maximal\|maximum\|d'expiration)\b` | timeout |
| `\bcaptures?( d'écran)?\b` | screenshots |
| `\bsélecteur( de modèles?)?\b` | model picker |
| `\bpoussées?\b\|\bpouss(e\|ent\|er\|é\|ée\|és\|ées)\b` | push |
| `\bbranche principale\b` | branche main |
| `\bintégration continue\b` | CI |
| `\banalyse (du \|de )?code\b` | code scanning |
| `\b(analyse\|détection) (des\|de) secrets\b` | secret scanning |
| `\bprotection (au\|du\|des\|contre les) (push\|poussées)\b` | push protection |
| `\bensembles? de règles\b` | ruleset |
| `\bagents? de codage\b` | coding agent |
| `\blanceur\b` | launcher |
| `\btiroir\b` | drawer |
| `\btableau de bord\b` | dashboard |
| `\btableau\b` | board |
| `(?<!AI )\bcrédits\b` | AI credits |
| `\bparcours (de \|du )?navigateur\b` | tests end-to-end Playwright |
| `\bsaisie\b` | input |
| `\bconstats?\b` | commentaires (ou findings) |
| `\bchronologie\b` | timeline |
| `\bà l'issue d[eu]s?\b` | « à la fin de » (« issue » serait lu en anglais) |
| `\bapplication de bureau\b` | application desktop |
| `\bartefacts?\b` | artifact |
| `\bpréversion\b` | preview |
| `\b(push\|merg)(é\|ée\|és\|ées\|er)\b` | nom anglais : « le push », « le merge » (le participe francisé sonne mal en synthèse vocale) |
| `\bpropositions? de modification\b` | suggestion |
| `\b(le\|du\|au) GitHub Copilot app\b` | la / de la / à la GitHub Copilot app |
| `\b(Le\|Du\|Au) GitHub Copilot app\b` | La / De la / À la GitHub Copilot app |
| `\bl'application GitHub Copilot\b` | la GitHub Copilot app |
| `\bGithub\b` | GitHub |
| `(?<![@/\w-])copilot\b` | Copilot |

## Traductions à éviter (es)

| Motif | Écrire plutôt |
|---|---|
| `\bsolicitud(es)? de (incorporación de cambios\|extracción\|cambios\|fusión\|pull)\b` | pull request |
| `\bflujos? de trabajo\b` | workflow |
| `\blienzos?\b` | canvas |
| `\bfusion(ar\|ado\|ada\|es)?\b\|\bfusión\b` | merge |
| `\brevisión de código\b` | code review |
| `\bincidencias?\b\|\bproblemas? de GitHub\b` | issue |
| `\bsub-?incidencias?\b\|\bsubproblemas?\b` | sub-issue |
| `\bárbol(es)? de trabajo\b` | worktree |
| `\bescaneo de secretos\b` | secret scanning |
| `\bescaneo de código\b` | code scanning |
| `\bprotección (de\|contra) (inserción\|push)\b` | push protection |
| `\bconjuntos? de reglas\b` | ruleset |
| `\brama principal\b` | rama main |
| `\bconfirmaci(ón\|ones)\b` | commit |
| `\bborrador(es)?\b` | draft |
| `\bregistros\b` | logs |
| `\bla aplicación (de )?GitHub Copilot\b` | la GitHub Copilot app |
| `\bGithub\b` | GitHub |

## Traductions à éviter (pt)

| Motif | Écrire plutôt |
|---|---|
| `\bsolicitaç(ão\|ões) de (pull\|pull request\|mesclagem\|incorporação\|alteração)\b` | pull request |
| `\bmescl(ar\|agem\|ado\|ada)\b` | merge |
| `\bfluxos? de trabalho\b` | workflow |
| `\bsubproblemas?\b\|\bsubtarefas?\b` | sub-issue |
| `\bárvores? de trabalho\b` | worktree |
| `\b(verificação\|varredura) de segredos\b` | secret scanning |
| `\bvarredura de código\b` | code scanning |
| `\bproteção (de\|contra) push\b` | push protection |
| `\bconjuntos? de regras\b` | ruleset |
| `\bramo principal\b\|\bbranch principal\b` | branch main |
| `\brascunhos?\b` | draft |
| `\bregistros\b` | logs |
| `\brevisão de código\b` | code review |
| `\b(o aplicativo\|a aplicação) (do )?GitHub Copilot\b` | o GitHub Copilot app |
| `\bGithub\b` | GitHub |

## Traductions à éviter (en)

| Motif | Écrire plutôt |
|---|---|
| `\bGithub\b` | GitHub |
| `(?<![@/\w-])copilot\b` | Copilot |
