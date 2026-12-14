# Mini-tournoi d'échecs

Minimax alpha-bêta profondeur 2; budget de 8 nœuds de continuation par coup légal; couleurs alternées.
Les modèles sont évalués sur CPU/GPU selon disponibilité; le temps de calcul est reporté séparément.

Une partie qui atteint la limite de demi-coups est départagée par le matériel restant. Ces résultats sont signalés dans le CSV comme `material_at_ply_cap`; ce n'est pas une victoire selon les règles normales.

| Rang | Agent | Score | V-N-D | Parties | Temps moyen / partie |
|---:|---|---:|---:|---:|---:|
| 1 | Material minimax | 100.0% | 4-0-0 | 4 | 36.617 s |
| 2 | CNN | 25.0% | 0-2-2 | 4 | 45.852 s |
| 3 | Transformer | 25.0% | 0-2-2 | 4 | 56.302 s |

Petit échantillon exploratoire : refaire le tournoi avec une autre graine avant de conclure.
Le score classe les joueurs dans ce protocole; le temps est donné pour rendre visible le coût de chaque évaluateur.
