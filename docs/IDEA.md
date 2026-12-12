# StudyLens — l'idée

Codex Hackathon de Berkane, 12 et 13 décembre 2026. Équipe : Mouad et Adam. Pitch le 13 décembre à 16h.

## 1. En une phrase

StudyLens est un tuteur qui voit et entend l'élève en direct : l'élève filme sa feuille et parle en même temps, et le tuteur lui répond à voix haute, comme un professeur assis à côté de lui.

## 2. Le problème

- Un élève bloqué sur un exercice n'a souvent personne à côté de lui pour l'aider.
- Les outils actuels l'obligent à prendre une photo, taper une question, attendre, recommencer. Ça casse le fil de sa réflexion.
- Beaucoup d'outils donnent directement la réponse : l'élève recopie sans apprendre.

## 3. La solution : le mode live

C'est le cœur du projet.

- L'élève appuie une seule fois sur « Live ».
- Le micro reste ouvert et la caméra (lunettes ou téléphone) filme sa feuille en continu.
- Il parle naturellement : « Je ne comprends pas pourquoi j'ai mis moins ici. »
- Quand il s'arrête de parler, le tuteur répond à voix haute, en tenant compte de ce qu'il voit sur la feuille.
- **Le tuteur intervient aussi de lui-même** quand il voit une erreur sur la feuille, sans attendre une question. Il ne coupe jamais l'élève au milieu d'une phrase.
- Si l'élève reprend la parole, le tuteur se tait et l'écoute.
- Pas de bouton par question, pas de photo à prendre : on filme et on parle en même temps.
- **Le tuteur parle la langue de l'élève** (français, darija, arabe, anglais…).

Les anciens boutons (Indice, Vérifier mon travail, Exercice) restent seulement en secours si le live ne marche pas.

## 4. Ce que fait le tuteur

- **Pour qui :** tout niveau (collège, lycée, université). Matière de la démo : les mathématiques.
- **Il guide d'abord :** jusqu'à trois indices sur le même exercice, sans donner la réponse. Si l'élève est toujours bloqué après le troisième indice, il lui donne la solution, étape par étape.
- **Il vérifie le travail sur la feuille filmée :** il dit où l'élève s'est trompé et pourquoi (voir la grille ci-dessous). Il travaille sur la feuille filmée, pas sur des exercices inventés.
- **Il suit la méthode du professeur :** l'élève envoie le cours de son professeur, et le tuteur reprend ses méthodes, son vocabulaire et ses notations.
- **Il se souvient :** il garde en mémoire, séance après séance, les notions maîtrisées et les erreurs de l'élève. C'est ce qui lui permet de dire « c'est le même piège qu'hier ».

## 5. La grille de diagnostic des erreurs

Pour paraître vraiment intelligent, le tuteur ne dit pas juste « c'est faux » : il identifie pourquoi l'élève s'est trompé. Le serveur (« Harness ») sait distinguer trois catégories d'erreurs, et les garde en mémoire par élève et par notion.

| Catégorie | Exemples | Ce que fait le tuteur |
|---|---|---|
| **Erreur d'inattention** | un signe oublié, une faute de calcul rapide | Il la signale brièvement, pour ne pas casser le rythme. |
| **Erreur de méthode** | mauvaise formule appliquée, étape logique sautée | Il fait une pause et réexplique le principe. |
| **Erreur d'habitude** | une faute déjà commise lors d'une séance précédente | Il fait le lien à voix haute : « Attention, tu refais exactement le même piège qu'hier. » |

## 6. Pour qui

- **L'élève d'abord :** il est aidé sur le moment, à son rythme. C'est le centre de la démo.
- **Le professeur ensuite :** un tableau de bord montre, par élève, les notions comprises et les erreurs qui reviennent. Il existe, mais ce n'est pas le cœur du pitch.

## 7. Deux versions

- **Version principale, lunettes Ray-Ban Meta :** l'élève a les mains libres, la caméra voit ce qu'il voit. Le jeton d'accès est donné sur place par les organisateurs.
- **Version alternative, téléphone :** pour ceux qui n'ont pas de lunettes, l'app Android filme la feuille. C'est la version qui marche déjà.

On présente les deux : les lunettes comme produit principal, le téléphone comme alternative.

## 8. Comment ça marche (technique)

### Serveur (côté Mouad, « Harness »)
- Serveur FastAPI avec une route `/live`.
- **API Realtime d'OpenAI :** écoute en continu (audio brut 24 kHz), détecte la fin de parole au silence, répond à la voix, peut être coupée.
- **Images :** environ une image par seconde pendant que l'élève parle, puis une dernière quand il se tait. Seules les 3 dernières images restent dans la conversation.
- **Intervention spontanée :** quand l'élève est silencieux depuis quelques secondes et que personne ne parle, le serveur regarde la dernière image (au plus toutes les 15 secondes). S'il voit une nouvelle erreur, le tuteur prend la parole.
- **Outils branchés comme fonctions :** vérifier, indice, exercice, mémoire. La mémoire et le tableau de bord se mettent donc à jour pendant le live.
- **Règle des trois indices, grille d'erreurs et habitudes :** gérées par le serveur et gardées en mémoire.
- **Cours du professeur :** envoyé par l'élève (route `POST /courses/upload`, format proposé dans `contracts/courses.json`), puis ajouté aux instructions du tuteur.
- **Mémoire de l'élève :** SQLite.
- **Mode démo :** tout marche sans clé, avec des données de démo.
- Clé et nom du modèle lus dans `.env`. La clé OpenAI est donnée sur place par les organisateurs.

### App (côté Adam, « Tools + Codex »)
- App Android native, compilée dans Android Studio et testée sur un vrai téléphone (Infinix, Android 12).
- Écran Live : micro ouvert, une image de la caméra par seconde vers `/live`, lecture de la voix du tuteur.
- Lunettes Meta comme source de caméra principale.
- Conseil : tester avec des écouteurs pour éviter que le micro capte le haut-parleur.

### Hugging Face
- FastRTC peut gérer le flux audio et vidéo en direct et fournir une page de test gratuite.
- Plan de secours open source si besoin : Whisper (voix vers texte), un petit modèle vision-langage (Qwen2.5-VL ou SmolVLM), Kokoro (synthèse vocale).

## 9. Scénario de démo proposé

Un exercice que tout le jury comprend : **résoudre l'équation 3(x − 4) + 2 = 5x − 6** (solution : x = −2). La veille, l'élève a déjà oublié de changer le signe d'un terme qui passe de l'autre côté du signe égal : cette erreur est déjà dans sa mémoire.

1. **Inattention.** L'élève écrit `3x − 12 + 2 = 5x − 6`, puis `3x − 14 = 5x − 6`. Le tuteur intervient tout seul, en une phrase : « Petite erreur de calcul à la ligne 2 : regarde −12 + 2. » L'élève corrige en `3x − 10`.
2. **Habitude.** L'élève écrit `3x − 5x = −6 − 10`. Le tuteur fait le lien : « Attention, tu refais exactement le même piège qu'hier : quand un terme change de côté, il change de signe. »
3. **Méthode.** L'élève écrit `−2x = 4`, puis `x = 4 + 2`. Le tuteur fait une pause et réexplique le principe : pour isoler x, on divise les deux côtés par le nombre devant x.
4. **Trois indices.** Si l'élève demande encore de l'aide, le tuteur donne jusqu'à trois indices, puis la solution.
5. **Fin.** L'élève trouve x = −2. Le tableau de bord montre les trois erreurs, rangées par catégorie.

Ce scénario marche en mode démo sans clé (données de démo dans `fixtures/demo/`), puis en vrai avec la clé.

## 10. Ce que le jury doit retenir

Tout compte : la vitesse de réponse, la qualité pédagogique et l'effet « waouh » du live.

## 11. Où on en est (12 décembre, 13h30)

**Dans `main` (113 tests passent) :**
- Serveur live `/live` avec l'API Realtime, outils branchés comme fonctions, mode démo sans clé (PR #24).
- Grille d'erreurs, trois indices puis la solution, intervention spontanée, langue de l'élève, cours du professeur via `POST /courses/upload` (PR #27, #28).
- Repli photo nette quand la caméra lit mal la feuille (PR #29).
- Page de test `http://localhost:8000/live/test` (webcam + micro du portable) pour répéter le live sans l'app (PR #30).
- Temps de réponse affiché dans l'app (PR #23).
- Si la clé ou la connexion Realtime échoue, le live bascule tout seul en mode démo, et `DEMO.md` donne la marche à suivre pour la démo.

**Reste à faire :**
1. Compiler l'écran Live de l'app (PR #25 : live, bouton photo nette, envoi du cours) dans Android Studio, le tester sur le téléphone, puis le fusionner.
2. Tester le live avec la vraie clé (`scripts/smoke_real.py`, puis la page de test) et choisir les noms de modèles.
3. Brancher les lunettes Meta (accepter les conditions Meta et utiliser le jeton donné sur place).
4. Répéter le scénario de démo et le pitch du 13 décembre à 16h.

## 12. Risques

- **Écho :** le micro peut capter la voix du tuteur. Solution : écouteurs.
- **Wi-Fi sur place :** le live a besoin d'une connexion stable. Solution : mode démo et boutons de secours.
- **Filtre d'indices :** en live, la voix ne passe pas par notre filtre qui empêche de donner la réponse avant le troisième indice. La règle est donc aussi dans les instructions du tuteur.
- **Intervention spontanée trop bavarde :** limitée à une fois toutes les 15 secondes, seulement quand personne ne parle, et jamais deux fois pour la même erreur.
