# Démo StudyLens : la marche à suivre

Pour le jour du pitch (13 décembre, 16h). Le live a été testé en mode démo, pas encore avec la vraie clé :
faites l'étape 2 avant de monter sur scène.

## 1. Lancer le serveur (portable)

```
pip install -r requirements.txt
cp .env.example .env          # une seule fois
python scripts/seed_demo.py   # met « l'erreur d'hier » en mémoire pour l'élève s1
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Dans `.env` (jamais dans Git, jamais dans Slack) :

- `OPENAI_API_KEY=` la clé donnée par les organisateurs ;
- `USE_MOCKS=0` pour le vrai tuteur, `USE_MOCKS=1` pour le mode démo sans clé ;
- `OPENAI_REALTIME_MODEL` et `OPENAI_REALTIME_VOICE` : vides = `gpt-realtime-2.1-mini` et `marin`.

`http://localhost:8000/health` dit si le serveur est en mode démo (`"mocks": true`).

## 2. Vérifier la clé avant la démo

```
python scripts/smoke_real.py
```

Il essaie chaque outil une fois avec la vraie clé, sans afficher la clé. Puis ouvrez la page de test (étape 3)
et posez une question : si le journal dit « Mode réel », le tuteur OpenAI répond. S'il dit « Erreur
(realtime_unavailable) » ou « (no_api_key) », regardez le terminal du serveur : la ligne `live:` donne la cause
(clé refusée, nom de modèle faux, pas de réseau).

## 3. Ouvrir le live

- **Page de test (portable) :** `http://localhost:8000/live/test`. Webcam + micro, bouton « Envoyer une photo
  nette ». Le navigateur n'autorise la caméra que sur `localhost`, donc cette page sert sur le portable du serveur.
- **App Android (téléphone ou lunettes) :** l'écran Live est dans la PR #25, pas encore compilée. Une fois
  compilée dans Android Studio, mettez l'adresse du portable (`http://IP_DU_PORTABLE:8000`), même Wi-Fi.
- **Tableau de bord :** `python -m http.server 8080` à la racine, puis
  `http://localhost:8080/dashboard/?api=http://localhost:8000&student=s1`.
- **Écouteurs** pour l'élève : sans eux, le micro entend la voix du tuteur.

## 4. Le scénario (2 minutes)

Exercice écrit à la main : **3(x − 4) + 2 = 5x − 6** (solution x = −2). On filme la feuille et on parle.

1. **0:00** Live allumé. « Je dois résoudre cette équation. »
2. **0:15 Inattention.** Écrire `3x − 12 + 2 = 5x − 6` puis `3x − 14 = 5x − 6`. Se taire 4 secondes : le tuteur
   intervient seul, en une phrase (−12 + 2). Corriger en `3x − 10 = 5x − 6`.
3. **0:45 Habitude.** Écrire `3x − 5x = −6 − 10`. Le tuteur : « tu refais le même piège qu'hier » (le signe qui
   change de côté). Corriger en `−6 + 10`.
4. **1:15 Méthode.** Écrire `−2x = 4` puis `x = 4 + 2`. Le tuteur fait une pause et réexplique : on divise les
   deux côtés par −2.
5. **1:40 Fin.** Écrire `x = −2`. Le tuteur confirme. Montrer le tableau de bord : trois erreurs, rangées par
   catégorie.

Le tuteur parle au plus une fois toutes les 15 secondes de lui-même : laissez ce temps entre deux erreurs.
Une question à voix haute (« Est-ce que c'est juste ? ») déclenche une réponse tout de suite.

En mode démo, les réponses suivent ce scénario dans l'ordre (`fixtures/demo/scenario.json`), quoi que filme
la caméra, et la voix est celle du navigateur ou du téléphone.

## 5. Si la caméra lit mal la feuille

Le flux live est en basse qualité. Quand le tuteur ne lit pas la feuille, il le dit à voix haute et le bouton
« Envoyer une photo nette » devient orange. L'élève l'appuie : une photo en pleine résolution part, le tuteur
la lit pendant 45 secondes, répond à la question en attente, puis le live continue. On peut aussi l'appuyer
avant, sans attendre qu'il demande.

## 6. Si quelque chose lâche

- **Clé refusée, mauvais modèle ou réseau coupé :** le serveur bascule tout seul en mode démo dans la même
  séance. L'écran affiche l'erreur, puis « mode démo », et le scénario continue avec la voix du navigateur.
  Rien à relancer.
- **Wi-Fi de la salle instable :** mettez `USE_MOCKS=1` dans `.env`, relancez le serveur, et faites la démo en
  mode démo depuis le partage de connexion d'un téléphone (ou en local sur le portable avec la page de test).
- **Le live ne marche pas du tout :** les boutons de l'app (Indice, Vérifier, Exercice) passent par `POST /ask`
  et marchent aussi en mode démo.
- **La mémoire d'hier a disparu :** relancez `python scripts/seed_demo.py`.
