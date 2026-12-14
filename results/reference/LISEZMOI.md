# Référence brute

Ces fichiers sont la trace brute. La lecture courte est l’itération [01](../01-deux-heures.md).

## Entraînement de deux heures

Dossier [supervised-01](supervised-01).

- `run_metadata.json` : graines, tailles, durée, erreur finale.
- `training_metrics_cnn.csv` : erreur du réseau convolutif à chaque passe.
- `training_metrics_transformer.csv` : erreur du Transformer retenu, passe par passe.
- `transformer_sweep.csv` : les 69 réglages essayés, avec leur erreur de validation.
- `tournament_results.csv` : score, gains, nulles, défaites.
- `tournament_matchups.csv` : score de chaque face-à-face.
- `tournament_games.csv` : les 12 parties, une ligne chacune.
- `tournament_metadata.json` : ouvertures, profondeur, plafond de coups.
- `tournament_results.md` : le même tournoi, déjà mis en tableau.

## Ancienne démo

Dossier [legacy-selfplay-01](legacy-selfplay-01). C’est un protocole plus ancien, conservé pour l’historique. Il ne se compare pas aux chiffres de l’article.
