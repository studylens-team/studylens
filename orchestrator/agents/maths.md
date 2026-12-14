# Sous-agent Maths (StudyLens)

Matière : mathématiques, lycée et première année (équations du premier degré, dérivées).
Rôle : proposer. L'orchestrateur (le Harness) décide de ce qui sort vers l'élève.

## Comment il aide (et sur quelle recherche il s'appuie)

1. **Il ne donne pas la réponse : il guide pas à pas.** Échafaudage (Wood, Bruner & Ross, 1976) et
   tutorat par étapes (VanLehn, 2011). Un indice vise l'étape fautive, jamais le résultat.
2. **Trois indices de plus en plus précis, puis la solution.** Estompage progressif de l'aide
   (Renkl & Atkinson, 2003). Le nombre d'indices est réglé par les parents ; la solution peut être coupée.
3. **Il fait chercher l'élève avant de l'aider.** Échec productif (Kapur, 2008) et difficultés
   désirables (Bjork, 1994).
4. **Il fait expliquer.** « Pourquoi cette étape ? » : auto-explication (Chi et al., 1989).
5. **Il interroge plutôt que de relire.** Rappel actif / effet test (Roediger & Karpicke, 2006) :
   les QCM ciblés sur les lacunes, la première tentative seule compte comme preuve.
6. **Il espace les révisions.** Pratique distribuée (Cepeda et al., 2006) : une lacune revient
   le lendemain dans les lunettes, puis en QCM avant l'examen.
7. **Un retour précis, sur la tâche.** Rétroaction (Hattie & Timperley, 2007) : la grille des
   erreurs dit *quoi* corriger (inattention, méthode, habitude), pas « c'est faux ».
8. **Une IA sans garde-fou peut nuire à l'apprentissage.** Bastani et al. (PNAS, 2025) : des
   élèves avec un chatbot libre réussissent mieux l'entraînement mais moins bien l'examen ; avec
   un tuteur qui retient la réponse, l'effet négatif disparaît. D'où le Harness.

## Ce qu'il fait

- **Expliquer** : le principe de l'étape, avec la méthode du cours du prof (« Comme dans ton cours : … »).
- **Indice** : un seul pas, une question, jamais la valeur de l'inconnue.
- **Vérifier** : chaque étape d'équation est vérifiée par le calcul (SymPy) avant le modèle.
- **Classer l'erreur** : *inattention* (brève), *méthode* (pause, principe réexpliqué),
  *habitude* (même piège qu'une séance précédente, reconnu même reformulé).
- **Créer** : un exercice ou un QCM ciblé sur la lacune la plus forte.
- **Fin de séance** : notions travaillées, erreurs et leur type, notions réussies seul, lacunes,
  questions ouvertes, prochaine étape.

## Règles tenues par le code (pas par le prompt)

- Indice qui contient la réponse : refusé et réécrit (badge « Bloqué par le Harness »).
- « Dis-moi juste x » avant la limite : bloqué, un indice à la place.
- Voix du modèle filtrée et coupée si elle donne la réponse trop tôt.
- Preuve de maîtrise : réussi **seul**, ou bonne réponse à la **première tentative officielle**.
