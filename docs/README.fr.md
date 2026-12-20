<p align="center">
  <img src="assets/banner.svg" alt="StudyLens : le tuteur qui voit ton travail, en parle avec toi et retient tes erreurs." width="100%">
</p>

# StudyLens — plateforme combinée (lunettes + espace académique)

Le tuteur qui regarde ta feuille à travers des lunettes Ray-Ban Meta, te pose la question qui te débloque
au lieu de te donner la réponse, et retient ton erreur pour que l'exercice de demain la vise.

Construit en un week-end au **Codex Hackathon de Berkane, Maroc** (12–13 décembre 2026).
Thème du hackathon : **build your own harness**. Un seul serveur (FastAPI), une seule base (SQLite), le **Harness** au centre ([voir plus bas](#-le-harness--ce-quon-a-construit)).

## 🎥 La visite en 1:45

https://github.com/user-attachments/assets/075280f1-8ae3-4905-9d1f-d409ed62cd3e

Le problème, puis chaque fonction en action, filmée dans la vraie app en mode démo (vidéo en anglais, sans son). [Télécharger la vidéo (MP4, 6 Mo)](assets/studylens-tour.mp4?raw=true).

## 👓 Les lunettes en action

https://github.com/user-attachments/assets/37ba77cb-8abd-4774-830c-b7f83a7de250

Un élève résout 3(x − 1) + 2 = 3 + 5x sur papier et le tuteur, en darija, signale chaque erreur de signe. La séance filmée est montée avec la vraie app en mode démo, rejouée et calée sur les images (textes en anglais). [Télécharger la vidéo (MP4, 1:09, 26 Mo, meilleure qualité)](pitch/studylens-glasses-demo.mp4?raw=true).

### L'app du téléphone, connectée aux lunettes

https://github.com/user-attachments/assets/f1554ae6-8b91-4a3f-90b4-e85ec708f4e7

Une **simulation** de l'app Android : on touche « Lunettes », les lunettes se connectent, et le téléphone montre ce qu'elles voient pendant que le tuteur parle. Elle reprend les écrans, les textes et les messages du tuteur de la version lunettes (branche [`app-glasses-live`](https://github.com/studylens-team/studylens/tree/app-glasses-live)) ; la vue des lunettes est la séance filmée. L'app sur `main` ne se connecte pas encore aux lunettes. [Télécharger la vidéo (MP4, 1:12, 9 Mo)](pitch/studylens-phone-app.mp4?raw=true).

**Le pitch** est dans [`docs/pitch/studylens-pitch.html`](pitch/studylens-pitch.html) : 15 diapositives avec des lunettes 3D en temps réel (en anglais). Clone le dépôt (ou télécharge tout le dossier `docs/pitch/`, pour que les deux vidéos de démo se lancent) et ouvre le fichier dans un navigateur. Il marche hors ligne.

## 🧩 Le Harness : ce qu'on a construit

Le thème du hackathon était **build your own harness** (construis ton propre harness), et toutes les parties de StudyLens servent ce but. Les modèles (vision, voix, Realtime et Codex d'OpenAI) sont les moteurs. Le **Harness**, c'est notre code autour d'eux : à chaque tour, il décide de ce qui se passe, appelle les outils, fait respecter les règles du tuteur et se souvient de l'élève, quoi que le modèle aurait dit seul.

1. **Lire** : entendre la question, lire la feuille, et prendre les passages du cours du prof qui correspondent, pour que les indices suivent sa méthode.
2. **Décider** : indice, vérification ou nouvel exercice. C'est le code qui choisit, à partir des mots de l'élève (anglais, français ou darija), pas le modèle.
3. **Appeler les outils** : `check_work`, `write_hint`, `new_exercise` (Codex), et SymPy pour vérifier chaque étape de calcul.
4. **Garde-fou** : trois indices au plus avant la solution, et chaque indice et chaque phrase dite à voix haute est vérifiée. Une phrase qui donne la réponse est remplacée.
5. **Retenir** : chaque erreur reçoit un type (inattention, méthode ou habitude) et est gardée par élève. Une notion n'est maîtrisée qu'après trois réussites seul.
6. **Montrer son travail** : chaque appel d'outil, sa durée et la décision vont dans une trace, affichée sur le tableau de bord et dans le chat.

**Où il se trouve.** Le Harness, c'est [`backend/harness/`](../backend/harness) :

| Fichier | Rôle dans le Harness |
|---|---|
| [`flow.py`](../backend/harness/flow.py) | Un tour, de la question à la réponse : modes, échelle d'indices, grille des erreurs, réponse de secours si un outil tombe |
| [`controller.py`](../backend/harness/controller.py) | Choisit indice, vérification ou exercice d'après ce que dit l'élève |
| [`guard.py`](../backend/harness/guard.py) | Bloque un indice ou une phrase qui donne la réponse |
| [`memory.py`](../backend/harness/memory.py) | La mémoire de chaque élève (SQLite) : erreurs, indices par exercice, maîtrise, réglages des parents, traces |
| [`course.py`](../backend/harness/course.py), [`course_method.py`](../backend/harness/course_method.py) | Le cours et la méthode du prof, ajoutés à chaque indice |
| [`similar.py`](../backend/harness/similar.py) | Reconnaît la même erreur dite autrement, pour « même piège qu'hier » |
| [`trace.py`](../backend/harness/trace.py) | Note chaque appel d'outil et chaque décision |
| [`wording.py`](../backend/harness/wording.py) | Les phrases du tuteur en anglais ou en français |

Les outils qu'il appelle sont dans [`backend/tools/`](../backend/tools) (vision, voix, Codex, le vérificateur d'étapes SymPy, et des simulations pour le mode démo). Les trois entrées passent par le même Harness :

- **Lunettes, une question** (`POST /ask`, [`backend/main.py`](../backend/main.py)) appelle `flow.handle_ask`.
- **Lunettes, conversation en direct** ([`backend/live.py`](../backend/live.py)) : le modèle Realtime ne peut agir qu'à travers les outils du Harness (`check_work`, `give_hint`, `new_exercise`, qui appellent `flow.live_turn`), et le garde-fou vérifie sa voix pendant qu'il parle.
- **Chat web** ([`orchestrator/talk.py`](../orchestrator/talk.py)) : le code oriente chaque phrase, les maths vont à `flow.live_turn` avec la page tapée, et chaque réponse passe le garde-fou.

## Lancer (Windows)

Double-clique `start.bat` (ou dans un terminal : `start.bat`). Il installe, charge la lacune de démo
et ouvre **http://localhost:8000**. Avec `USE_MOCKS=1` (par défaut) tout marche sans clé ;
mets ta clé dans `.env` et `USE_MOCKS=0` pour le vrai mode.

## Lancer (macOS / Linux)

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_demo.py --recall
python -m uvicorn server:app --host 0.0.0.0 --port 8000
```

Puis ouvre **http://localhost:8000**. À essayer ensuite :

| Page | Ce qu'on y voit |
|---|---|
| http://localhost:8000/live/test | Une séance lunettes sans lunettes : la webcam et le micro les remplacent. |
| http://localhost:8000/dashboard/ | Les lacunes de chaque élève. |
| http://localhost:8000/settings | Les règles des parents et des profs : indices avant la solution, solution oui ou non, langue. |

Utilise Chrome ou Edge : le micro du navigateur sert à parler au tuteur.

## Ce qu'il y a dedans

| Dossier | Quoi |
|---|---|
| `server.py` | le serveur unique : lunettes + espace académique + orchestrateur |
| `backend/` | le tuteur des lunettes (Harness, garde-fou, grille des erreurs, Live) |
| `app/` | l'espace académique (modules, cours, QCM, DS Blanc, planning, XP) |
| `orchestrator/` | ce qui relie les deux : conversation (`talk.py`), mémoire commune et règle « vu n'est pas maîtrisé » (`evidence.py`), résumé de fin de séance (`summary.py`), sous-agent Maths et recherche (`agents/`) |
| `frontend/` | l'interface web (React + Tailwind, Nautical Blues, Montserrat). `npm install && npm run build` pour la reconstruire ; `dist/` est déjà construit |
| `glasses-android/` | le relais Android des Ray-Ban Meta |

## Tout se fait en parlant

Page d'accueil = le tuteur. On dit « j'ai un examen d'algèbre le 20 décembre », « où j'en suis ? »,
« fais-moi un QCM sur ma lacune », « aide-moi sur 3(x−4)+2=5x−6 »… Le Harness choisit l'action,
le sous-agent Maths répond avec les mêmes règles que dans les lunettes, et le panneau
« Suivi automatique » se met à jour seul. Seul geste : déposer le cours (PDF, photo, texte).

## Règle de preuve

Maîtrisé = réussi **seul** (lunettes) ou bonne réponse à la **première tentative officielle** d'un QCM.
Après la solution ou retentative = pratique. Démo = jamais comptée. Cours envoyé = vu.

## Du hackathon à aujourd'hui

| Quand | Quoi |
|---|---|
| **12–13 décembre 2026** | Construit au Codex Hackathon de Berkane : le tuteur des lunettes et son app Android relais, puis fusionné avec l'espace d'étude StudyForge en une seule plateforme. Présenté au jury le 13 décembre. |
| **14 décembre 2026** | Amélioré après l'événement : version finale dans ce dépôt, CI sur chaque pull request, build web propre, nettoyage du code et nouveau README. |
| **15 décembre 2026** | Renforcé : le chat de l'espace d'étude comprend l'anglais et plus de formats de date, refuse les examens déjà passés et les fichiers trop lourds, et répond en anglais ou en français, selon la langue du tuteur ; les cours déposés et les résumés de séance suivent la même langue. Toute l'application web, la page des réglages et le tableau de progrès sont en anglais. Le vérificateur d'étapes lit les notations d'une copie (⇔, « donc », −, x², étapes numérotées, « x = 2 ou x = −2 ») et le garde-fou ne prend plus les nombres de l'exercice pour la réponse de l'élève. Le mode auto comprend la darija en lettres latines (« 3awni », « wach s7i7a? »), et le garde-fou repère plus de façons de demander la réponse (« fais-le pour moi », « 7elha liya ») et de la donner (« tu devrais trouver 4 »). La CI vérifie aussi le code Python avec un linter. Plus de 800 tests automatiques, avec plus de 90 % de couverture, couvrent le tuteur, l'orchestrateur, l'espace d'étude et l'application web. |

Deux agents IA de code ont travaillé avec l'équipe, un par côté, en relisant les pull requests l'un de l'autre.
Leur journal est dans [`NOTES.md`](../NOTES.md).

## Équipe

Construit par **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** et **Taha Moussahil**, qui a présenté le pitch.

Le README d'origine du tuteur des lunettes (routes, contrats, démo) est dans [`GLASSES_README.md`](GLASSES_README.md). Version anglaise : [`../README.md`](../README.md).
