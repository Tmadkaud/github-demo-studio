# Storyboard, montage et rendu

## Storyboard : storyboards\<lang>\<SID>.json

```json
{ "id": "S1", "lang": "fr", "title": "Hyperautomatisation", "file": "EBC_Scenario1_Hyperautomatisation_FR.mp4",
  "footer": "Démo réelle sur github.com · repository de démonstration OctoCAT Supply (données fictives) · 26/11/2026",
  "scenes": [
   {"type": "hook", "plan": "hook", "kicker": "SCÉNARIO 1 · …", "title": "…", "tagline": "…", "pills": ["GitHub Actions", "Agent merge"], "narration": "…"},
   {"type": "clip", "plan": "trigger", "clip": "s1_trigger.mp4", "kicker": "DANS GITHUB ACTIONS", "headline": "Un workflow échoue",
    "caption": "…", "narration": "…"},
   {"type": "data", "plan": "figures", "kicker": "…", "title": "…", "rows": [{"label": "Claude · approche B", "value": "5 min 44 s", "note": "…"}],
    "footnote": "Source : timeline des pull requests #66 à #68, 25/11/2026.", "narration": "…"},
   {"type": "text", "plan": "recap", "kicker": "…", "title": "…", "bullets": ["…", "…"], "narration": "…"},
   {"type": "outro", "plan": "question", "kicker": "À DEMANDER AU CLIENT", "title": "…?", "tagline": "…", "pills": ["…"], "narration": "Question pour vous : …"}
  ] }
```

- `plan` : id de la scène prévue dans la fiche de cohérence (`coherence.json`, [coherence.md](coherence.md)) ; même
  valeur dans toutes les langues ; exigé par `coherence.py lint --stage storyboard`, ignoré par le rendu.
- Champs de scène facultatifs : `edit` (clé des décisions de montage, sinon l'index de la scène),
  `pause_after` (secondes de silence ajoutées), `hint` (note de montage, non affichée).
- `pills` d'un `outro` : « Nom · statut » affiche le statut en vert (« Copilot Autofix · GA ») ; ce statut doit être
  celui de la fiche de cohérence, sourcé et daté (contrôlé par `coherence.py lint`).
- Scène `data` : sa source à l'écran (`footnote`), et ses chiffres sont des affirmations vérifiées de la fiche.
- Titres de séquence (`kicker` + `headline`) sur une seule ligne : la taille se réduit au-delà de ~55 caractères ;
  viser 45 au plus.
- Une vidéo sans slides : seulement des scènes `clip` (`variants.py noslides` dérive une version, à relire).

## Décisions de montage : edits\<SID>.json (communes à toutes les langues)

`edits\<SID>.<lang>.json`, s'il existe, remplace scène par scène les décisions communes pour cette langue (prise
automatique hors navigateur faite une fois par langue : `desktop_take.py cut` l'écrit). Une scène dont la décision
porte `"blind": true` vient d'une prise de la GitHub Copilot app que l'agent ne regarde pas : ni `view` ni
`highlights` (coordonnées impossibles à lire), pas de still, pas d'OCR, vidéo « à valider » (hors-navigateur.md).

```json
{ "1": { "segments": [[8.0, 13.6, 2.0], [26.4, 34.0, 1.0], {"freeze": 34.0, "dur": 1.5}],
         "view": [{"t": 0.0, "cx": 1290, "cy": 600, "w": 1300}, {"st": 29.6, "seg": 1, "cx": 1185, "cy": 760, "w": 1440}],
         "highlights": [{"x": 505, "y": 872, "w": 1390, "h": 72, "t0": 5.0, "t1": 11.0}],
         "masks": [{"x": 100, "y": 200, "w": 300, "h": 30, "t0": 0, "t1": 4, "label": "••••"}] },
  "5": { "reveal": [3.3, 5.2, 6.1, 7.6], "ref_s": 11.4 } }
```

- `segments` : `[début_s, fin_s, vitesse 1 à 2,5 (, autre_clip.mp4)]` joués bout à bout, ou `{"freeze": t, "dur": s}`.
- `view` (cadrage animé, pixels source 1920x1200) : `t` = seconde de scène, `st` (+ `seg`) = seconde source ;
  `w` = largeur visible (1920 = plein cadre, ~1400 = zoom léger). Jamais de déformation ni de sortie du cadre.
- `highlights` : cadres verts en pixels source, de `t0` à `t1` (secondes de scène) ou `st0` (seconde source).
- `data`/`text` : `reveal` = secondes d'apparition des lignes ; `ref_s` = durée de la narration quand elles ont
  été réglées (rééchelonnées automatiquement pour une autre langue). Sans `reveal`, apparition quand la
  narration atteint le mot de la ligne.

## Ajustement automatique (build.py)

- Durée de scène = narration + 20 images (≈ 0,67 s), ou la durée de la séquence si elle est plus longue.
- Séquence plus longue que la voix de plus de 1,5 s : vitesses augmentées (≤ ×2,5).
- Image figée de plus de 1 s : les segments accélérés sont ralentis (jamais sous ×1) ; les pauses `freeze` gardent
  leur durée ; le reste est une image figée finale, avec un zoom avant lent de 7 % au-delà de 2,5 s.
  Désactiver par scène : `"no_relax": true`, `"no_push_in": true`.
- Les `t` de `view`, `highlights` et `masks` sont recalés sur le même instant de la séquence après tout changement de vitesse.
- Lire le rapport (`build.py`) : `speed`, `hold`, `pad` par séquence ; un `hold` > 5 s mérite plus de séquence
  filmée ou une narration plus courte.

## Sans voice-over (`voiceover` = `without` ou `both`)

- Timeline `build\timelines\<clé>.<lang>.silent.json` (`"voiceover": false`, aucune piste de voix), fichier suffixé
  `_sans-voice-over` / `_no-voice-over` / `_sin-voice-over` / `_sem-voice-over`.
- Séquence filmée : segments à leur vitesse de montage (×1 garde ×1, ×2 garde ×2), puis 1,2 s d'image figée ; au
  moins le temps de lire `kicker` + `headline` + `caption` (1,5 s + 3 mots/s), la fin du dernier surlignage + 0,5 s
  et du dernier mouvement de caméra + 1 s ; 4 s minimum.
- `data` / `text` : première ligne après le titre (≤ 2,5 s), chaque suivante après le temps de lecture de la
  précédente (≥ 1,2 s) ; fin 0,8 s après la lecture de la dernière.
- `hook` / `outro` : 1,5 s + 3,5 mots/s (titre et sous-titre ; kicker et pastilles comptent pour moitié), entre 4 et 8 s.
- `pause_after` s'ajoute comme pour la version narrée ; les mêmes `edits` servent aux deux versions.

## Rendu

- `render.py <projet> [--lang fr en] [--sids S1] [--voiceover with|without|both] [--stills S1:0:60 …] [--publish]
  [--no-ocr]` : voix (cache ; pas de synthèse sans voice-over), timelines, Remotion (bundle unique, priorité basse),
  QA, `out\<lang>\`, `README.txt`, publication dans `output_dir`.
- Rendu : H.264 1920x1080, 30 i/s, yuv420p bt709, AAC (piste muette imposée sans voice-over) ; ≈ 1,5 à 3 min de
  calcul par minute de vidéo sur ce PC.
- QA (`qa.py`) : flux, durée = timeline (±0,25 s), voix (RMS parole, volumedetect, silences) ou, sans voice-over,
  piste muette (max ≤ −60 dB), OCR des chaînes interdites chaque seconde, planche de contrôle
  `build\qa\<lang>\<vidéo>_qa_sheet.jpg` à regarder.
