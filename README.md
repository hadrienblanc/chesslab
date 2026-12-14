# ChessLab

<p align="center">
  <img src="assets/readme.jpg" alt="A gorilla looking at a chess knight" width="520">
</p>

Trois façons de noter une position. Les itérations sont des notes courtes : [01](results/01-deux-heures.md), puis 02, 03.

## 01 · Deux heures

### Actions faites

- 100 parties légales au hasard, puis 2 h 05 d’entraînement sur CPU.
- 69 réglages du Transformer. Un seul réglage du réseau convolutif.
- 12 parties ensuite, avec la même recherche courte pour tout le monde.

### Résultats

Le Transformer copie le score des pièces de plus près. Au jeu, il mène. Douze parties ne suffisent pas pour un vainqueur.

```chart
type: bar
title: Erreur sur le score des pièces
unit: MAE
modèle,Test
Transformer,0.273
CNN,0.665
```

| | Gains | Nulles | Défaites | Score |
|---|---:|---:|---:|---:|
| Transformer | 2 | 6 | 0 | 62,5 % |
| Valeur des pièces | 0 | 7 | 1 | 43,8 % |
| CNN | 0 | 7 | 1 | 43,8 % |

Les deux mats sont du Transformer. Le reste s’arrête au plafond de coups. La marge de chaque score va de 0 % à 100 %.

### Sujets tech

**Modèles.** Le CNN a 74 057 nombres internes. Le Transformer retenu en a 48 305 : largeur 48, 2 couches, 4 façons de regarder les cases en même temps, couche interne de 128, pas d’apprentissage 0,001. Huit passes. La validation choisit, le test n’est lu qu’après.

**C’est quoi un Transformer.** C’est le type de réseau d’un grand modèle de langue. Un modèle de langue lit des jetons de texte et prédit le mot suivant. Ici, chaque case de l’échiquier est un jeton, et le réseau sort un seul nombre : le score des pièces.

Détail et fichiers bruts : [results/01-deux-heures.md](results/01-deux-heures.md), [results/reference](results/reference).

## Lancer

Python 3.12 ou 3.13, et [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
./run_experiment.sh runs/my-run
```

## Licence

MIT. Voir [LICENSE](LICENSE).
