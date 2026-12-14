# Deux heures pour copier la valeur des pièces

**En une phrase.** Le Transformer retenu copie le score des pièces de beaucoup plus près que le réseau convolutif. Sur 12 parties, le score penche vers lui, sans qu’on puisse le déclarer plus fort.

## Question

Un petit Transformer, du même genre de réseau qu’un grand modèle de langue, peut-il apprendre le score matériel d’une position mieux qu’un réseau convolutif de taille voisine, et est-ce que cela se voit dans des parties ?

## Protocole

Les réseaux ne jouent pas pendant l’apprentissage. Ils voient des positions tirées de 100 parties légales au hasard, avec une préférence pour les prises. Le but à imiter est le même pour les deux : la valeur des pièces, compressée entre −1 et 1 par `tanh(matériel / 4)`, du point de vue du camp qui doit jouer.

| Lot | Parties | Positions |
|---|---:|---:|
| Apprentissage | 80 | 4 739 |
| Validation | 10 | 600 |
| Test | 10 | 600 |

Le test n’est regardé qu’une fois, après le choix du modèle. Le choix se fait sur la validation seulement.

Le Transformer a eu 2 heures et 5 secondes, et 69 réglages complets sur 144 prévus. Le temps a coupé la suite. Le réseau convolutif n’a eu qu’un seul réglage, 74 057 nombres internes, 8 passes.

Ensuite, un mini-tournoi : recherche complète à 2 demi-coups, 4 parties par paire, 2 débuts joués dans les deux couleurs, arrêt au 80e demi-coup. Une partie arrêtée compte nulle. Douze parties en tout.

## Apprentissage

L’erreur est l’écart moyen avec le score des pièces. Plus c’est bas, plus la copie est fidèle.

```chart
type: bar
title: Erreur moyenne sur le score des pièces
unit: MAE
modèle,Validation,Test
CNN,0.555,0.665
Transformer,0.271,0.273
```

Le Transformer retenu a 48 305 nombres internes. Il est plus petit que le réseau convolutif, et son erreur de test est environ 2,4 fois plus basse. Validation et test sont presque au même niveau (0,271 et 0,273) : le chiffre de validation n’a pas été trop optimiste.

Le réglage choisi, parmi les 69 :

| Réglage | Valeur |
|---|---|
| Largeur | 48 |
| Couches | 2 |
| Façons de regarder les cases | 4 |
| Couche interne | 128 |
| Pas d’apprentissage | 0,001 |
| Meilleure passe | la 8e |
| Erreur médiane des 69 essais | 0,538 |

La plupart des essais restent autour de 0,54. Le gagnant est nettement en dessous. À largeur égale, le meilleur essai donne 0,347 pour 32, 0,271 pour 48, et 0,292 pour 64. Le plus gros n’a pas été le meilleur dans le temps imparti.

```chart
type: line
title: Erreur de validation au fil des passes
unit: MAE
passe,Transformer,CNN
1,0.557,0.555
2,0.571,0.570
3,0.552,0.579
4,0.533,0.568
5,0.472,0.615
6,0.372,0.586
7,0.336,0.558
8,0.271,0.600
```

Le Transformer descend surtout à partir de la 5e passe. Le réseau convolutif est déjà au mieux à la 1re passe, puis son erreur de validation remonte pendant que l’erreur d’apprentissage continue de baisser : il récite les positions vues, et copie moins bien les positions nouvelles.

## Tournoi

Score d’une partie : 1 pour un gain, ½ pour une nulle, 0 pour une défaite. Huit parties par évaluateur.

| Évaluateur | Gains | Nulles | Défaites | Points | Score |
|---|---:|---:|---:|---:|---:|
| Transformer | 2 | 6 | 0 | 5,0 | 62,5 % |
| Valeur des pièces | 0 | 7 | 1 | 3,5 | 43,8 % |
| CNN | 0 | 7 | 1 | 3,5 | 43,8 % |

```chart
type: bar
title: Score du mini-tournoi
unit: "%"
évaluateur,Score
Transformer,62.5
Valeur des pièces,43.8
CNN,43.8
```

| Face-à-face | Score du premier |
|---|---:|
| Valeur des pièces contre CNN | 50 % |
| Valeur des pièces contre Transformer | 37,5 % |
| CNN contre Transformer | 37,5 % |

Les deux seuls mats sont du Transformer : un contre la valeur des pièces, un contre le CNN. Les dix autres parties sont des nulles au plafond de coups. Avec deux débuts seulement, la marge d’erreur de chaque score va de 0 % à 100 %. Le classement est une indication, pas une preuve.

## Ce qu’on peut dire

- Sur la tâche demandée, copier la valeur des pièces, le Transformer retenu est clairement plus fidèle.
- Au jeu, avec cette recherche courte et ces douze parties, le Transformer n’a pas perdu, et il a pris les deux seules victoires.
- On ne peut pas en faire une force générale aux échecs. La cible est le matériel, les parties d’apprentissage sont aléatoires, et le tournoi est trop petit.

Les tableaux bruts sont dans [reference/supervised-01](reference/supervised-01).
