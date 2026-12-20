<p align="center">
  <img src="assets/banner.svg" alt="StudyLens : le tuteur qui voit ton travail, en parle avec toi et retient tes erreurs." width="100%">
</p>

<p align="center"><a href="../README.md">English version</a></p>

# StudyLens

**Un tuteur qui regarde tes devoirs à travers des lunettes connectées et t'aide à trouver la réponse toi-même.**

Tu travailles sur papier, avec des lunettes Ray-Ban Meta. Quand tu bloques, tu poses ta question à voix haute. StudyLens voit ta feuille, entend ta question et te répond à l'oreille, mais avec un **indice, pas la réponse**. Il retient tes erreurs, pour que tes prochains exercices visent exactement ce qui n'allait pas.

La plupart des applis d'IA donnent directement la réponse, et on n'apprend rien. Avec StudyLens, c'est toi qui réfléchis.

## 🎥 En vidéo

### Une vraie séance avec les lunettes

https://github.com/user-attachments/assets/37ba77cb-8abd-4774-830c-b7f83a7de250

Un élève résout 3(x − 1) + 2 = 3 + 5x sur papier. Le tuteur parle dans les lunettes (en darija) et signale chaque erreur de signe sans donner la réponse. Les écrans sont la vraie app en mode démo, calée sur la séance filmée (textes en anglais). [Télécharger (MP4, 26 Mo, meilleure qualité)](pitch/studylens-glasses-demo.mp4?raw=true).

### Toute l'app en 1:45

https://github.com/user-attachments/assets/075280f1-8ae3-4905-9d1f-d409ed62cd3e

Chaque fonction, filmée dans la vraie app (vidéo en anglais, sans son). [Télécharger (MP4, 6 Mo)](assets/studylens-tour.mp4?raw=true).

### L'app du téléphone, connectée aux lunettes

https://github.com/user-attachments/assets/f1554ae6-8b91-4a3f-90b4-e85ec708f4e7

Une **simulation** de l'app Android pendant que les lunettes lui envoient l'image. L'app qui se connecte aux vraies lunettes est sur la branche [`app-glasses-live`](https://github.com/studylens-team/studylens/tree/app-glasses-live), pas encore sur `main`. [Télécharger (MP4, 9 Mo)](pitch/studylens-phone-app.mp4?raw=true).

## 🎬 Une séance, étape par étape

1. **Les lunettes regardent** ta feuille.
2. **Tu demandes** à voix haute : « Je me suis trompé où ? »
3. **Le tuteur donne un indice.** Jusqu'à trois indices, et la solution complète seulement après. La réponse ne sort jamais trop tôt.
4. **Il retient** l'erreur. La fois suivante, il te la rappelle, et il écrit un nouvel exercice qui la vise.

## ✨ Ce qu'il fait aussi

- **Pas de lunettes ? Une webcam** ou la caméra du téléphone suffit.
- **Un espace d'étude à qui tu parles :** dis « j'ai un examen d'algèbre le 20 décembre » et il planifie tes révisions. Dépose un cours (PDF, photo ou texte) et obtiens des QCM et des examens blancs chronométrés.
- **Des progrès honnêtes :** une notion n'est maîtrisée que si tu la réussis seul, pas après avoir vu la solution.
- **Les parents et les profs fixent les règles :** combien d'indices, solution ou pas, quelle langue.

## 🚀 L'essayer sur ton ordinateur

Ça marche **sans clé d'IA**, en mode démo. Il te faut Python 3.

**Windows :** double-clique `start.bat`. Il installe tout et ouvre http://localhost:8000.

**macOS / Linux :**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_demo.py --recall
python -m uvicorn server:app --port 8000
```

Puis ouvre http://localhost:8000 dans Chrome ou Edge, et parle au tuteur avec ton micro. À essayer aussi :

- http://localhost:8000/live/test : une séance lunettes, la webcam à la place des lunettes
- http://localhost:8000/dashboard/ : ce que chaque élève rate encore
- http://localhost:8000/settings : les règles des parents et des profs

Pour les vrais modèles d'IA, mets une clé OpenAI dans `.env` et `USE_MOCKS=0`.

## 🛠️ Comment c'est construit

Un serveur Python (FastAPI) contient tout : le tuteur, l'espace d'étude et la mémoire de l'élève. Une app web (React) et une app Android lui parlent. Les modèles d'OpenAI lisent la feuille, écoutent et parlent ; **Codex** écrit les nouveaux exercices ; **SymPy** vérifie les calculs.

Les règles (indices avant la réponse, mémoire des erreurs) sont imposées par notre propre code autour des modèles d'IA, pas laissées aux modèles. Ce code, c'est le **Harness**, le thème du hackathon où StudyLens est né.

Développeurs : les parties, le Harness et l'histoire du projet sont dans **[Comment marche StudyLens](HOW_IT_WORKS.fr.md)**.

## 👥 Équipe

Construit en un week-end au **Codex Hackathon de Berkane, Maroc** (12–13 décembre 2026), par **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** et **Taha Moussahil**, avec deux agents IA de code. Leur journal commun est dans [`NOTES.md`](../NOTES.md).

**Aussi :** [le pitch](pitch/studylens-pitch.html) (15 diapositives, en anglais ; télécharge le dossier `docs/pitch/` et ouvre-le dans un navigateur) · [routes et contrats du tuteur des lunettes](GLASSES_README.md) · [l'idée de départ](IDEA.md)
