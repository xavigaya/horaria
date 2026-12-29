# Manuel d'Horaria

[Català](MANUAL.md) · [Castellano](MANUAL.es.md) · [English](MANUAL.en.md) · Français

Horaria crée les emplois du temps d'un établissement : vous indiquez qui fait quoi, et le programme place les cours sans qu'aucun enseignant, groupe ni salle soit à deux endroits à la fois. Il fonctionne sur votre ordinateur et les données n'en sortent pas.

Pour l'installer, consultez le [guide d'installation](../installadors/GUIA.fr.md). Les captures de ce manuel montrent un établissement inventé.

Horaria a été conçu pour les établissements secondaires de Catalogne. « ESO » et « Batxillerat » sont l'enseignement secondaire obligatoire et le lycée, « CF » les cycles de formation professionnelle, et iEduca le logiciel de gestion utilisé par beaucoup de ces établissements.

## Sommaire

1. [Avant de commencer](#1-avant-de-commencer)
2. [Établissement et année](#2-établissement-et-année)
3. [Étape 1 : Données](#3-étape-1-données)
4. [Étape 2 : Charge](#4-étape-2-charge)
5. [Étape 3 : Vœux](#5-étape-3-vœux)
6. [Étape 4 : Générer](#6-étape-4-générer)
7. [Étape 5 : Retoucher](#7-étape-5-retoucher)
8. [Étape 6 : Exporter vers iEduca](#8-étape-6-exporter-vers-ieduca)
9. [Télécharger et imprimer](#9-télécharger-et-imprimer)
10. [Importer des fichiers Excel](#10-importer-des-fichiers-excel)
11. [Sauvegardes](#11-sauvegardes)
12. [Journal](#12-journal)
13. [Problèmes et solutions](#13-problèmes-et-solutions)
14. [Vocabulaire](#14-vocabulaire)
15. [Confidentialité et licence](#15-confidentialité-et-licence)

---

## 1. Avant de commencer

### Les six étapes

Les étapes sont à gauche, dans l'ordre. Le parcours habituel est le suivant :

1. **Données :** enseignants, groupes, matières et salles.
2. **Charge :** quelles matières suit chaque groupe, avec qui et combien d'heures.
3. **Vœux :** les heures que chaque enseignant aimerait avoir libres. C'est facultatif.
4. **Générer :** le programme fait l'emploi du temps.
5. **Retoucher :** vous faites des changements à la main.
6. **Exporter :** vous obtenez le fichier pour iEduca.

Vous pouvez revenir en arrière quand vous voulez. Si vous changez des données après avoir généré, le programme vous avertit que l'emploi du temps n'y correspond plus.

### Les boutons

Beaucoup de boutons n'ont qu'une icône. **Laissez la souris dessus** pour voir ce qu'ils font. Ceux que vous verrez le plus :

| Icône | Ce qu'elle fait |
|---|---|
| Feuille avec une flèche vers le bas | Télécharge l'Excel (la petite bleue, à côté du texte, télécharge le modèle) |
| **+** | Ajoute |
| Feuille avec une flèche vers le haut, en bleu foncé | Importe un fichier |
| Crayon | Modifie la ligne |
| Corbeille | Supprime la ligne (après confirmation) |
| Disquette | Enregistre |

En bas à gauche, il y en a quatre autres : **Tout télécharger (Excel)**, **Sauvegardes**, **Journal** et **Fermer Horaria**.

### La ligne tout en bas

Elle indique la version du programme, la licence, le moteur d'emplois du temps (avec un lien vers son site) et les liens vers ce manuel et le code source (les liens nécessitent internet). Cliquez sur **Horaria** et le numéro de version pour voir plus de détails et copier la version, ce qui est utile pour signaler une erreur.

![Fenêtre avec les détails du programme](img/fr/15-quant-a.png)

### Avis de nouvelle version

*Depuis la version 0.13.*

Dans cette même fenêtre, vous pouvez cocher **M'avertir quand il y a une nouvelle version**. Une fois par jour, le programme vérifie sur GitHub quelle est la dernière. Il n'envoie aucune donnée. S'il y en a une nouvelle, un lien pour la télécharger apparaît tout en bas : elle ne s'installe jamais toute seule.

Si vous ne cochez pas cette case, le programme ne se connecte jamais à internet.

À droite peut apparaître un rappel pour enregistrer une [copie hors de l'ordinateur](#11-sauvegardes).

### Les blocs

Un **bloc** est un département (par exemple, Informatique) ou un ensemble de formations qui partagent emplois du temps et enseignants (par exemple, ESO et Batxillerat).

- Les **groupes** et les **matières** appartiennent à un bloc.
- Les **enseignants**, les **salles**, les **créneaux horaires** et les **réunions** sont communs à tous.

Le bloc se choisit en haut à droite. Chaque bloc peut être généré séparément, ou tous à la fois.

### Enregistrer et fermer

Dans les fenêtres, le changement s'enregistre avec le bouton de la disquette. Les cases et les menus placés directement à l'écran, comme les règles, s'enregistrent tout seuls. Il n'y a pas de bouton d'enregistrement général.

Pour fermer le programme, utilisez **Fermer Horaria**. Si vous ne fermez que l'onglet du navigateur, il reste ouvert.

---

## 2. Établissement et année

![Écran d'accueil, avec la liste des emplois du temps, l'importation et la création d'un nouvel emploi du temps](img/fr/01-institut-i-curs.png)

C'est le premier écran. Chaque établissement et année est un emploi du temps indépendant. Pour y revenir, cliquez sur le cadre en haut à gauche, **Changer d'établissement ou d'année**.

### Choisir la langue

En haut à droite : catalan, espagnol, anglais ou français. Cela change les écrans, les messages et les Excel. Ce qu'écrit l'établissement (noms des groupes, matières…) n'est pas traduit.

### Créer un nouvel emploi du temps

Dans **Nouvel emploi du temps**, écrivez l'établissement et l'année (ainsi : 2027-2028) et choisissez le point de départ :

| À partir de | Ce qui se passe |
|---|---|
| **De zéro** | Il commence vide, sans aucun bloc |
| **Une copie de…** | Copie un emploi du temps que vous avez déjà. Vous choisissez **les données et la charge d'enseignement** ou **seulement les données** |
| **Un fichier téléchargé d'Horaria** | Apporte les données d'un `.xlsx` de « Tout télécharger » ou d'un `.db` |

L'original n'est jamais modifié, et le nouvel emploi du temps commence sans cours placés.

> **Conseil :** pour une nouvelle année, faites une copie de l'année précédente et ne changez que le nécessaire.

### Importer un emploi du temps existant

**Importer un emploi du temps existant** apporte un emploi du temps entier d'un autre ordinateur :

- avec un fichier **.db**, y compris l'emploi du temps généré et les retouches ;
- avec l'**Excel** de « Tout télécharger », tout sauf l'emploi du temps généré.

Si vous avez déjà un emploi du temps pour le même établissement et la même année, le programme vous demande un autre nom.

---

## 3. Étape 1 : Données

![Écran Données, avec la liste des enseignants](img/fr/02-dades.png)

### D'abord, les blocs

Un emploi du temps créé de zéro n'a aucun bloc. Créez le premier avec **Nouveau bloc**, en haut à droite.

**Le nom compte :** s'il contient « ESO » ou « Batxillerat », le bloc commence avec les valeurs habituelles de ces études ; sinon, avec celles de la formation professionnelle.

| Valeur de départ | ESO et Batxillerat | Formation professionnelle |
|---|---|---|
| Plage des groupes | Matin | Toute la journée |
| Heures consécutives d'une matière | 1 | 2 |
| Enseignants de surveillance à chaque heure | 4 | 2 |
| Les groupes commencent chaque jour à la première heure | Oui | Non |
| Une longue séance peut inclure la récréation | Non | Oui |
| Matières trimestrielles | Oui | Non |

Sauf les matières trimestrielles, tout cela peut être changé ensuite. Un bloc ne peut être supprimé que s'il n'a ni groupes ni matières.

### Les quatre listes

| Liste | Colonnes | Remarques |
|---|---|---|
| **Enseignants** | Code, Nom, Département | Le département sert aux réunions de département. N'y mettez pas de numéro de pièce d'identité |
| **Groupes** | Code, Nom | Ceux du bloc choisi |
| **Matières** | Code, Nom, Département, Heures par jour | « Heures par jour » indique combien se suivent : 1, 2 ou 3 |
| **Salles** | Code, Nom | Aussi le gymnase, les ateliers et les laboratoires |

Le **code** identifie chaque élément et ne peut pas être répété. Les majuscules ne comptent pas : `P1` et `p1` sont le même code. Si vous devez exporter vers iEduca, utilisez les mêmes codes que là-bas.

Quand vous supprimez une matière, un enseignant ou un bloc, ses contraintes sont aussi supprimées (heures impossibles, réunions, règles du bloc). Si vous réutilisez le code plus tard, il repart de zéro.

Chaque liste peut être remplie avec **+** ou en important un fichier (voir [Importer des fichiers Excel](#10-importer-des-fichiers-excel)).

### Chercher, trier et filtrer

- **Chercher…** cherche dans toute la liste.
- Un clic sur le **titre d'une colonne** la trie. Le deuxième clic inverse l'ordre et le troisième l'enlève.
- Sous chaque titre se trouve le **filtre** de cette colonne.

Cela fonctionne aussi dans « Charge », « Vœux » et « Journal ».

---

## 4. Étape 2 : Charge

Elle a cinq onglets. Commencez par vérifier les **Créneaux horaires**, puis remplissez les **Affectations**.

### Créneaux horaires

Ce sont les heures de la journée, du lundi au vendredi, identiques pour tous les blocs. Chacun a un numéro, un début, une fin et un type : **Cours** ou **Récréation**. Le numéro doit être le même que dans iEduca.

Le programme en propose au départ : vérifiez que ce sont ceux de votre établissement.

Quand vous supprimez un créneau, le programme indique ce qui l'utilise (cours, vœux, réunions…). Cela ne compte plus, mais n'est pas supprimé : tout revient si vous créez un autre créneau avec le même numéro.

### Affectations

![Onglet Affectations](img/fr/03-carrega.png)

Chaque ligne indique quelle matière suit un groupe, avec qui et combien d'heures par semaine.

![Fenêtre pour modifier une affectation](img/fr/04-assignacio.png)

| Champ | Ce qu'on y met |
|---|---|
| **Groupe** et **Matière** | Du bloc choisi |
| **Enseignant** | Peut rester vide si on ne le sait pas encore |
| **Co-enseignants** | Les autres enseignants du même cours, séparés par des virgules |
| **Heures hebdomadaires** | Le total de la semaine |
| **Répartition** | Comment se répartissent les heures : `2+1` est une séance de deux heures et une d'une heure. Vide : « Heures par jour » de la matière en décide |
| **En parallèle** | Une étiquette pour les lignes qui doivent avoir lieu à la même heure |
| **Trimestre** | Seulement en ESO et Batxillerat, si la matière ne dure pas toute l'année |
| **Salle** | Vide : celle du groupe |

#### Lignes en parallèle

Cela sert aux options ou aux cours qui doivent avoir lieu au même moment. Mettez la **même étiquette** (par exemple, `OPT1`) à toutes les lignes qui doivent coïncider. Elles doivent avoir les mêmes heures et la même répartition.

Si ces lignes divisent un groupe, elles ne prennent pas la salle du groupe : choisissez-la à chaque ligne.

#### Matières trimestrielles

Quand des matières se relaient au cours de l'année, mettez à chaque ligne son trimestre et la même étiquette dans « En parallèle ». Exemple avec l'étiquette `ROT` :

| Groupe | Matière | Trimestre | En parallèle |
|---|---|---|---|
| 1A | Musique | 1er | ROT |
| 1A | Arts plastiques | 2e | ROT |
| 1B | Arts plastiques | 1er | ROT |
| 1B | Musique | 2e | ROT |

Si une matière trimestrielle n'a pas d'étiquette, le programme avertit que cette heure reste libre le reste de l'année.

### Fonctions

Professeur principal, coordinations, bibliothèque, assistance informatique… Elles n'ont pas d'heure fixe : le programme les place dans les heures libres de l'emploi du temps déjà généré. Pour chacune, on indique l'enseignant, les heures et comment elle compte :

| Compte comme | Ce que cela veut dire |
|---|---|
| **Cours** | Se déduit des 18 heures de cours |
| **Heures de présence** | Fait partie des 6 heures de présence dans l'établissement |
| **À part** | Ne se déduit de rien, comme celles de direction |

### Heures par groupe

![Onglet Heures par groupe, avec un dédoublement](img/fr/05-hores-per-grup.png)

Avec le crayon, on décide, pour chaque groupe :

- la **plage** : matin, après-midi ou toute la journée ;
- s'il **commence chaque jour à la première heure** ;
- **à partir de quelle heure et jusqu'à quand** il a cours ;
- les **heures hebdomadaires prévues**, pour vérifier que tout correspond ;
- la **salle du groupe**, où ont lieu les cours si aucune autre n'est indiquée ;
- si c'est un **dédoublement**.

La colonne **État** compare les heures affectées et les heures prévues : « Correct », « Manque », « en trop » ou « Trop d'heures ».

#### Dédoublements

Si un groupe est une partie d'un autre, mettez dans **Dédoublement de** le groupe entier d'où viennent les élèves. Ainsi, ils n'auront jamais cours en même temps. S'il a des élèves de deux groupes, mettez les deux.

Les dédoublements d'un même groupe, eux, peuvent coïncider entre eux.

### Heures par enseignant

![Onglet Heures par enseignant](img/fr/06-hores-per-docent.png)

Il additionne tous les blocs. Avec le crayon, on indique les heures de cours prévues de chaque enseignant : 18 à temps plein, 12 à deux tiers, 9 à mi-temps.

- **État** compare les cours et les fonctions comptées comme cours avec les heures prévues.
- **Heures de présence** indique combien sont occupées par des réunions, des surveillances et des fonctions. Le maximum est de 6, ou la part proportionnelle si le temps de travail est réduit.

---

## 5. Étape 3 : Vœux

Ce sont les heures que chaque enseignant aimerait avoir libres. **Les motifs ne sont jamais notés.** Si vous n'en recueillez pas, passez directement à « Générer ».

### Les recueillir avec Excel

1. Cliquez sur **Télécharger l'Excel**. Il y a une ligne par enseignant.
2. Remplissez-le. Pour chaque jour, mettez l'heure de début des cours que l'on veut libres, séparées par des virgules : `8:40, 9:35`.
3. Cliquez sur **Importer un fichier**. Les lignes vides ne changent rien.

### Les saisir à l'écran

![Fenêtre des vœux d'un enseignant](img/fr/07-desiderata.png)

Avec le crayon, on peut demander :

- **des heures précises**, avec un maximum par enseignant qui se choisit en haut de l'écran (au départ, 4) ;
- **un jour ou une demi-journée libre** ;
- **de ne pas faire la première ou la dernière heure**, du matin ou de l'après-midi.

### Obligatoires ou préférences

- Si on coche **Obligatoire**, le vœu est toujours respecté. Si c'est impossible, il n'y a pas d'emploi du temps.
- Sinon, c'est une **préférence** : le programme la respecte tant qu'il trouve encore un emploi du temps.

> **Conseil :** n'en marquez que quelques-uns comme obligatoires. Plus il y en a, plus il est difficile de trouver un emploi du temps.

Après avoir généré, la colonne **Satisfaction** indique ce qui n'a pas pu être respecté pour chacun : en rouge si c'était obligatoire, en orange sinon.

---

## 6. Étape 4 : Générer

![Écran Générer, avec l'emploi du temps d'un groupe](img/fr/08-genera.png)

### Vérification avant de générer

![Vérification avant de générer, dépliée](img/fr/14-comprovacio.png)

Cliquez sur **Vérification avant de générer** pour voir, dans une seule liste, ce que vous avez peut-être oublié dans le bloc choisi : groupes dont les heures ne correspondent pas ou sans affectations, cours sans enseignant ou sans salle, et enseignants avec plus ou moins d'heures que prévu. Cliquez sur un titre pour aller là où cela se corrige.

On peut générer quand même : ce n'est qu'un avertissement.

### Générer

- **Générer l'emploi du temps** fait le bloc choisi. Il respecte les heures que les enseignants et les salles ont déjà dans les autres blocs.
- **Générer tous les blocs** les calcule ensemble. C'est ainsi que les règles sont le mieux respectées.

**Les groupes sans heures creuses**, si la case est cochée, évite les trous dans l'emploi du temps des élèves.

Cela peut prendre quelques minutes, surtout avec des vœux. Générer de nouveau remplace l'emploi du temps ; si vous l'aviez retouché à la main, le programme vous avertit avant. Une copie est toujours enregistrée.

Pendant qu'il travaille, l'écran indique ce qu'il fait et depuis combien de temps. Avec le bouton rouge, **Arrêter la génération**, il s'arrête et l'emploi du temps précédent est conservé.

Pendant la génération, vous pouvez tout consulter, mais ne changez pas les données : si vous en changez une qui intervient, le résultat est écarté et l'emploi du temps précédent est conservé. On ne peut pas non plus générer deux fois en même temps le même emploi du temps.

### Règles et surveillances

![Règles des enseignants et surveillances](img/fr/09-regles.png)

Cliquez sur **Règles et surveillances** pour les ouvrir.

| Règle | Pour qui |
|---|---|
| Les longues séances peuvent inclure la récréation | Le bloc choisi |
| Heures libres entre les cours, maximum par semaine | Tous les enseignants |
| Un jour avec cours, au moins 2 ou 3 | Tous les enseignants |
| Enseignants de surveillance à chaque heure | Le bloc choisi |
| Surveillances par enseignant et par semaine, maximum | Tous les enseignants |

Les **surveillances** se répartissent toutes seules une fois les cours placés, entre ceux qui ont cours ce jour-là. S'il en manque, le programme indique sur combien d'heures ; voyez l'onglet **Surveillances**.

### Réunions

Pendant une réunion, les participants n'ont ni cours ni surveillance. Il y en a de deux sortes :

- **De département :** choisissez le jour et l'heure pour chaque département.
- **Autres** (conseil des enseignants, équipe de direction…) : avec **Ajouter une réunion**, vous choisissez le jour, l'heure, la durée et les participants.

### Matières à certaines heures

Pour chaque matière, décochez les heures où elle **ne peut pas** avoir lieu. En cliquant sur une heure, vous la changez pour tous les jours à la fois.

### Voir l'emploi du temps

On peut le voir **par groupe**, **par enseignant**, **par salle**, ou voir les **surveillances**. Les boutons de droite téléchargent ou impriment ce qui est affiché, ou tous les emplois du temps à la fois.

### Comparer plusieurs propositions

*Depuis la version 0.13.*

![Trois propositions d'emploi du temps au choix](img/fr/18-propostes.png)

Dans **Propositions**, vous pouvez choisir combien d'emplois du temps vous voulez, jusqu'à cinq. Lors de la génération, le programme les fait l'un après l'autre et votre emploi du temps **ne change pas**. Chacun prend autant de temps qu'une génération normale.

Ouvrez ensuite **Propositions d'emploi du temps** et comparez-les. La meilleure valeur de chaque colonne est en vert :

| Colonne | Ce qu'elle compte |
|---|---|
| Vœux non respectés | Les demandes des enseignants qui n'ont pas pu être respectées |
| Heures creuses des enseignants entre les cours | Celles de toute la semaine, pour l'ensemble des enseignants |
| Surveillances manquantes | Les heures sans assez d'enseignants de surveillance |
| Autres problèmes | Ceux qui apparaîtraient en rouge dans « Retoucher » |

Cliquez sur **Appliquer celle-ci** et regardez-la comme n'importe quel emploi du temps. Vous pouvez en appliquer une autre autant de fois que vous voulez, y compris celle d'avant. Si des retouches faites à la main devaient être perdues, le programme vous le demande d'abord. Si vous modifiez des données qui interviennent, les propositions ne sont plus valables et il faut les générer à nouveau.

### Voir ce qui a changé

*Depuis la version 0.12.*

![Changements par rapport à l'emploi du temps précédent](img/fr/17-canvis.png)

Après une nouvelle génération, ouvrez **Changements par rapport à l'emploi du temps précédent**. Pour chaque matière et groupe, il indique les heures quittées et les heures actuelles. Vous pouvez y chercher un enseignant ou un groupe.

Si vous préfériez l'ancien, cliquez sur **Revenir à l'emploi du temps précédent**. Les deux emplois du temps sont échangés : si vous changez d'avis, vous pouvez y revenir de la même façon. Seul celui d'avant la dernière génération est conservé ; pour remonter plus loin, utilisez les [sauvegardes](#11-sauvegardes).

### S'il n'y a aucun emploi du temps

Le programme explique le motif sur le même écran, et tous les détails restent dans le [Journal](#12-journal) : ce qui a été demandé, où il s'est bloqué et ce qui se passerait si chaque règle était assouplie. Voir aussi [Problèmes et solutions](#13-problèmes-et-solutions).

---

## 7. Étape 5 : Retoucher

![Écran Retoucher, avec un cours choisi](img/fr/10-retoca.png)

### Déplacer un cours

1. Choisissez si vous voulez le voir **par groupe** ou **par enseignant**, et lequel.
2. Cliquez sur le cours à déplacer.
3. Cliquez sur l'heure voulue.

Quand vous choisissez le cours, chaque heure prend une couleur :

| Couleur | Ce qu'elle veut dire |
|---|---|
| **Vert** | Aucun problème |
| **Orange** | C'est possible, mais une règle n'est plus respectée. Le programme dit laquelle et vous laisse décider |
| **Gris** | Il ne peut pas aller là |

Si le groupe a déjà cours à cette heure, les deux **sont échangés**. Les lignes « En parallèle » et les séances de plus d'une heure se déplacent en entier. Pour annuler, appuyez sur **Échap**.

**Annuler la dernière modification** revient en arrière.

### Fixer des cours

*Depuis la version 0.12.*

![Écran Retoucher, avec deux cours fixés](img/fr/16-fixades.png)

Si un cours vous convient là où il est, fixez-le : il ne bougera pas lors d'une nouvelle génération.

1. Cliquez sur le cours.
2. Cliquez sur le bouton de la punaise, **Fixer le cours choisi**.

Les cours fixés portent une punaise. La séance entière est fixée, avec tout ce qui a lieu « En parallèle ». Pour l'enlever, choisissez le cours et cliquez de nouveau sur le bouton, ou cliquez sur **Les libérer tous**.

- Vous pouvez déplacer vous-même un cours fixé, mais il n'est pas échangé quand vous en déplacez un autre.
- Si vous changez l'enseignant ou la salle dans « Charge », l'heure est conservée. Si vous supprimez l'affectation, le programme vous avertit qu'elle n'y est plus.
- Si un cours fixé ne peut pas être là où il est (à cause d'une réunion, par exemple), le programme le dit et ne génère rien tant que vous ne l'avez pas déplacé ou libéré.

> **Conseil :** plus vous fixez de cours, moins le programme a de marge pour trouver un emploi du temps.

### Déplacer des fonctions

Les heures de fonction se déplacent de la même façon, mais seulement dans la vue **par enseignant**. Les surveillances sont affichées mais ne se déplacent pas : elles se répartissent de nouveau toutes seules.

### Problèmes en suspens

En haut se trouve la liste de tout ce que l'emploi du temps du bloc ne respecte pas, que cela vienne d'une retouche ou non. Cliquez sur un problème pour le voir dans l'emploi du temps : en **rouge**, ce qu'il faut résoudre ; en **orange**, les vœux non obligatoires qui ne sont pas respectés. Il disparaît tout seul quand il est résolu. La liste peut être téléchargée en Excel, avec une colonne qui dit s'il faut résoudre le problème.

---

## 8. Étape 6 : Exporter vers iEduca

![Écran Exporter](img/fr/11-exporta.png)

1. **Vérifiez les avertissements**, en marron. Ils indiquent, par exemple, si un bloc n'a pas encore d'emploi du temps ou s'il manque un code.
2. **Mettez les codes d'iEduca** des heures sans groupe : surveillances, réunions et fonctions. Si vous en laissez un vide, ces heures ne figurent pas dans le fichier.
3. S'il y a des matières trimestrielles, mettez les **dates des trimestres**.
4. Cliquez sur le bouton en haut à droite, **Télécharger pour iEduca**.
5. Importez le fichier dans iEduca.

Les codes des enseignants, groupes, matières et salles, et les numéros des créneaux, doivent être les mêmes que dans iEduca.

---

## 9. Télécharger et imprimer

| Ce que vous voulez | Où c'est |
|---|---|
| Une liste | **Télécharger l'Excel**, dans chaque liste. Seulement les lignes affichées, dans le même ordre |
| Toutes les listes | **Tout télécharger (Excel)**, en bas à gauche |
| Un emploi du temps, ou tous | « Générer », boutons de droite : Excel ou impression |
| Un PDF | Cliquez sur **Imprimer** et choisissez « Enregistrer au format PDF » dans la fenêtre d'impression |
| Les problèmes en suspens | « Retoucher », **Problèmes en suspens** |
| Le fichier pour iEduca | « Exporter » |

« Tout télécharger » contient aussi les vœux, les règles, les surveillances et les réunions, et sert à créer un autre emploi du temps.

---

## 10. Importer des fichiers Excel

### Comment faire

1. **Téléchargez le modèle** avec la petite icône à côté du texte de la liste.
2. Remplissez-le. La ligne 2 est un exemple et n'est pas importée. Chaque colonne a une explication, et il y a une feuille d'instructions.
3. Cliquez sur **Importer un fichier**.

Vous pouvez aussi télécharger la liste, la modifier et l'importer de nouveau. Un fichier fait dans une langue peut être importé même si vous en avez choisi une autre.

Les fichiers `.xlsx` et les listes d'iEduca sont acceptés. Si vous avez un ancien `.xls`, enregistrez-le d'abord en `.xlsx`.

### Ce que devient ce qui existait déjà

| Ce que vous importez | Ce que cela fait |
|---|---|
| **Données** (enseignants, groupes…) | Ajoute ce qui est nouveau et met à jour ce qui a le même code. Rien n'est supprimé, et un champ vide ne change pas ce qu'il y avait |
| **Affectations** | Remplace celles de chaque paire de groupe et matière présente dans le fichier |
| **Fonctions** | Remplace la fonction si cet enseignant l'avait déjà |
| **Heures par groupe** | Ne change que les colonnes et les cellules que vous remplissez. Pour enlever un dédoublement, écrivez « Aucun » |
| **Vœux** | Ne change que ceux des enseignants ayant une demande dans le fichier |

S'il y a une erreur dans les affectations, les fonctions, les heures par groupe ou les vœux, **rien n'est importé** et le programme indique les lignes à corriger.

---

## 11. Sauvegardes

![Écran Sauvegardes](img/fr/12-copies.png)

Le programme en fait tout seul à l'ouverture et avant d'importer, générer, modifier, supprimer ou restaurer. Les 30 dernières automatiques sont conservées, ainsi que toutes celles faites à la main.

- **Faire une copie maintenant :** avant un changement important.
- **Restaurer :** revient aux données de ce moment, y compris les codes d'iEduca et les dates des trimestres. Seuls l'établissement et l'année actuels sont conservés. Avant, une copie de l'état actuel est enregistrée.
- **Télécharger les données :** télécharge l'emploi du temps entier dans un fichier `.db`. Le nom contient la date et l'heure ; celui de « Tout télécharger (Excel) » aussi.

Si une copie apparaît comme **Endommagée**, son fichier est abîmé et ne peut pas être restauré. Utilisez celle d'avant ou celle d'après. Le programme ne la supprime pas, et les autres copies restent utilisables.

Si c'est l'emploi du temps lui-même qui est abîmé, il apparaît comme **Endommagé** dans « Établissement et année ». Cliquez sur **Voir les copies** et restaurez-en une.

> **Important :** les copies sont sur le même ordinateur. Au cas où il tomberait en panne, utilisez « Télécharger les données » de temps en temps et gardez le fichier ailleurs.

Le programme vous le rappelle en bas à droite si vous ne l'avez jamais fait, ou si cela fait 14 jours ou plus et que vous avez changé quelque chose depuis. « Tout télécharger (Excel) » compte aussi.

### Emporter un emploi du temps sur un autre ordinateur

1. Sur l'ordinateur d'origine, cliquez sur **Télécharger les données**.
2. Sur l'autre, dans l'écran « Établissement et année », cliquez sur **Choisir le fichier…** dans « Importer un emploi du temps existant ».

Ils ne se synchronisent pas : si vous travaillez sur deux ordinateurs, veillez à savoir quelle est la bonne version.

---

## 12. Journal

![Écran Journal](img/fr/13-registre.png)

Il note les changements, les importations, les générations, les téléchargements et les erreurs. Consulter des écrans n'est pas noté. On peut le filtrer, le trier et le télécharger.

Il sert surtout à savoir **pourquoi il n'y a pas eu d'emploi du temps** : cherchez la ligne « Générer l'emploi du temps » avec le résultat « Erreur ».

Il est conservé uniquement sur votre ordinateur, et peut contenir des codes et des noms d'enseignants : attention si vous l'envoyez à quelqu'un.

---

## 13. Problèmes et solutions

### Aucun emploi du temps n'est trouvé

Essayez, dans cet ordre :

1. **Lisez le motif** affiché à l'écran.
2. Dans « Charge », regardez si un groupe ou un enseignant indique **Trop d'heures** ou **en trop**.
3. Enlevez des vœux **obligatoires**, ou laissez-les comme préférences.
4. Augmentez le maximum d'**heures libres** des enseignants, ou enlevez le minimum d'heures par jour.
5. Décochez **Les groupes sans heures creuses**.
6. Dans « Heures par groupe », indiquez qu'un groupe **peut commencer plus tard**.
7. Déplacez des cours des **salles** les plus pleines vers d'autres.
8. Essayez **Générer tous les blocs** : un bloc déjà fait ne laisse peut-être pas de place au nouveau.

### « La salle a besoin de plus d'heures que celles disponibles »

Il y a trop de cours dans la même salle. Changez la salle de certains dans « Affectations », ou la plage d'un groupe.

### Il dit que les données ont changé

Vous avez modifié quelque chose après avoir généré. L'emploi du temps est toujours affiché, mais il ne correspond peut-être plus. Générez-le de nouveau quand vous aurez fini les changements.

### Il manque des enseignants de surveillance

Augmentez le maximum de surveillances par enseignant ou demandez-en moins à chaque heure, dans « Règles et surveillances ». Si les heures de présence de quelqu'un sont déjà pleines, on ne lui en ajoute pas.

### Un fichier n'est pas importé

Le message indique la ligne et le motif. Le plus courant est un code qui n'existe pas dans « Données » ou une colonne avec un autre nom. Utilisez le modèle.

### J'ai supprimé ou changé quelque chose par erreur

Allez dans **Sauvegardes** et restaurez celle d'avant le changement. Dans « Retoucher », vous pouvez utiliser **Annuler la dernière modification**.

### Il dit que seules les majuscules diffèrent entre des codes

L'emploi du temps a été fait avec une ancienne version, qui permettait de créer des codes comme `P1` et `p1`. Le programme ne les réunit jamais de lui-même. S'il s'agit de la même personne, du même groupe, de la même matière ou de la même salle, passez les cours à l'un des deux et supprimez l'autre. En attendant, chaque cours va au code écrit exactement de la même façon.

### Il dit qu'un code n'existe pas mais qu'il apparaît encore quelque part

Cela vient d'une ancienne version ou d'un fichier modifié hors du programme. L'avertissement de « Données » dit où il apparaît. Corrigez-le à cet endroit. Si vous ne le trouvez pas à l'écran, créez le code avec le même nom et supprimez-le : les restes disparaissent ainsi.

### Je ne trouve pas le programme ouvert

Ouvrez Horaria comme d'habitude : s'il était déjà en marche, l'onglet réapparaît.

### Le programme dit qu'il ne trouve pas le moteur FET

Les programmes d'installation l'incluent. Si vous avez ouvert le programme sans l'installer, il faut le paquet `fet`.

Si vous trouvez une erreur, vous pouvez la signaler sur la page des [tickets GitHub](https://github.com/xavigaya/horaria/issues). Elle est publique : **n'y mettez jamais de données de l'établissement ni de noms de personnes**.

---

## 14. Vocabulaire

| Mot | Ce qu'il veut dire |
|---|---|
| **Affectation** | Une matière qu'un enseignant donne à un groupe, avec ses heures hebdomadaires |
| **Bloc** | Département ou formations qui partagent emplois du temps et enseignants |
| **Charge** | L'ensemble de toutes les affectations |
| **Co-enseignement** | Deux enseignants ou plus dans le même cours |
| **Créneau** | Chaque heure de la journée, de cours ou de récréation |
| **Dédoublement** | Groupe formé d'une partie des élèves d'un autre |
| **Heures de présence** | Heures dans l'établissement qui ne sont pas des cours : surveillances, réunions et certaines fonctions |
| **Répartition** | Comment se répartissent les heures d'une matière pendant la semaine |
| **Séance** | Un cours continu, d'une heure ou plus |
| **Surveillance** | Heure où un enseignant est disponible pour remplacer un collègue absent |
| **Vœux** | Ce qu'un enseignant demande pour son emploi du temps |

---

## 15. Confidentialité et licence

Les données sont conservées uniquement sur votre ordinateur :

- **Windows :** `%LOCALAPPDATA%\Horaria\dades`
- **Linux :** `~/.local/share/horaria`

Les noms des enseignants sont des données personnelles. Ils figurent aussi dans les Excel, les copies et le Journal : traitez ces fichiers avec soin.

© 2026 xavigaya, Claude et Codex.

Horaria est un logiciel libre, sous [licence AGPL version 3](../LICENSE), la même que le moteur [FET](https://www.lalescu.ro/liviu/fet/), de Liviu Lalescu et Volker Dirr, qui place les cours.
