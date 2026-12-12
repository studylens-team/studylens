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
- Le micro reste ouvert et la caméra (téléphone ou lunettes) filme sa feuille en continu.
- Il parle naturellement : « Je ne comprends pas pourquoi j'ai mis moins ici. »
- Quand il s'arrête de parler, le tuteur répond à voix haute, en tenant compte de ce qu'il voit sur la feuille.
- Si l'élève reprend la parole, le tuteur se tait et l'écoute.
- Pas de bouton par question, pas de photo à prendre : on filme et on parle en même temps.

Les anciens boutons (Indice, Vérifier mon travail, Exercice) restent seulement en secours si le live ne marche pas.

## 4. Ce que fait le tuteur

- **Il guide sans donner la réponse :** il donne un indice, pose une question, pointe l'erreur.
- **Il vérifie le travail :** il regarde la feuille et dit où l'élève s'est trompé.
- **Il propose un exercice** sur la notion où l'élève bloque.
- **Il se souvient :** il garde en mémoire les notions maîtrisées et les erreurs fréquentes de l'élève.

## 5. Pour qui

- **L'élève :** il est aidé sur le moment, à son rythme.
- **Le professeur :** un tableau de bord montre, par élève, les notions comprises et les erreurs qui reviennent.

## 6. Deux versions (choix A/B le 12 à 13h)

- **A, lunettes Ray-Ban Meta :** l'élève a les mains libres, la caméra voit ce qu'il voit. Le jeton d'accès est donné sur place par les organisateurs.
- **B, téléphone :** l'app Android filme la feuille. C'est la version qui marche déjà.

Adam veut d'abord le téléphone, mais aussi la version lunettes. Le choix de 13h, fait à deux, décide laquelle sert à la démo en direct.

## 7. Comment ça marche (technique)

### Serveur (côté Mouad, « Harness »)
- Serveur FastAPI avec une route `/live`.
- **API Realtime d'OpenAI :** écoute en continu (audio brut 24 kHz), détecte la fin de parole au silence, répond à la voix, peut être coupée.
- **Images :** environ une image par seconde pendant que l'élève parle, seulement si la page a changé, puis une dernière quand il se tait. Seules les 3 dernières images restent dans la conversation.
- **Outils branchés comme fonctions :** vérifier, indice, exercice, mémoire. La mémoire et le tableau de bord se mettent donc à jour pendant le live.
- **Mémoire de l'élève :** SQLite.
- **Mode démo :** tout marche sans clé, avec des données de démo.
- Clé et nom du modèle lus dans `.env`. La clé OpenAI est donnée sur place par les organisateurs.

### App (côté Adam, « Tools + Codex »)
- App Android native, compilée dans Android Studio et testée sur un vrai téléphone (Infinix, Android 12).
- Écran Live : micro ouvert, une image de la caméra par seconde vers `/live`, lecture de la voix du tuteur.
- Conseil : tester avec des écouteurs pour éviter que le micro capte le haut-parleur.

### Hugging Face
- FastRTC peut gérer le flux audio et vidéo en direct et fournir une page de test gratuite.
- Plan de secours open source si besoin : Whisper (voix vers texte), un petit modèle vision-langage (Qwen2.5-VL ou SmolVLM), Kokoro (synthèse vocale).

## 8. Où on en est (12 décembre, 10h)

- Toute la base est dans `main` : serveur, outils, mémoire, mode démo, app Android, tableau de bord.
- L'app marche sur un vrai téléphone en mode démo : Indice, Vérifier et Exercice fonctionnent.
- **PR #24 :** route `/live` sur le serveur, 73 tests passent. Pas encore essayée avec une vraie clé.
- **PR #25 :** brouillon de l'écran Live de l'app, pas encore compilé. Le côté d'Adam le reprend.
- Les deux PR attendent la relecture d'Adam.

## 9. Ce qui reste

1. Relire et fusionner les PR #24 et #25.
2. Compiler l'écran Live dans Android Studio et le tester.
3. Brancher la clé OpenAI reçue sur place et tester le live en vrai.
4. Fixer la liste des notions et des erreurs.
5. Choisir les noms de modèles.
6. Préparer la vraie photo et la vraie question de démo.
7. Définir le format et le responsable de l'envoi de cours (`POST /courses/upload`).
8. Accepter les conditions Meta pour les lunettes, si on choisit la version A.
9. Préparer le pitch du 13 décembre à 16h.

## 10. Risques

- **Écho :** le micro peut capter la voix du tuteur. Solution : écouteurs.
- **Wi-Fi sur place :** le live a besoin d'une connexion stable. Solution : mode démo et boutons de secours.
- **Filtre d'indices :** en live, la voix ne passe pas par notre filtre qui empêche de donner la réponse. Il faut le rappeler dans les instructions du tuteur.
