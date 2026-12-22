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

Un élève résout 3(x − 1) + 2 = 3 + 5x sur papier. Le tuteur parle dans les lunettes (en darija) et signale chaque erreur de signe sans donner la réponse. Les écrans sont la vraie app en mode démo, calée sur la séance filmée (textes en anglais). [Télécharger (MP4, 32 Mo, meilleure qualité)](pitch/studylens-glasses-demo.mp4?raw=true).

> La vidéo est une simulation pour montrer l'idée. En vrai, seule la personne qui porte les lunettes entend la voix.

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

## 🧩 Le Harness : le cœur de StudyLens

StudyLens a été construit pour un hackathon dont le thème était **« Build your own harness »** (construis ton propre harness).

**C'est quoi, un harness ?** Un modèle d'IA seul répond à ce qu'on lui demande : demande-lui la réponse, il la donne. Le **Harness**, c'est le code qu'on a écrit *autour* des modèles d'IA. À chaque tour, notre code décide de ce qui se passe, appelle les bons outils, vérifie chaque réponse et se souvient de l'élève. Les modèles lisent, écoutent et parlent ; le Harness fait respecter les règles du tuteur, toujours.

**Comment il marche, étape par étape.** Chaque fois que l'élève parle :

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#0A2472','primaryTextColor':'#FFFFFF','primaryBorderColor':'#A6E1FA','lineColor':'#0E6BA8','secondaryColor':'#DCF1FD','tertiaryColor':'#EFF8FE','edgeLabelBackground':'#0E6BA8','clusterBkg':'#EFF8FE','clusterBorder':'#0E6BA8','fontFamily':'Inter, Segoe UI, sans-serif'}}}%%
flowchart LR
    Q["🎙️ Question<br/>+ feuille"] --> R["1 · Lire<br/>voix, feuille,<br/>cours du prof"]
    R --> D["2 · Décider<br/>indice, vérif<br/>ou exercice"]
    D --> T["3 · Outils<br/>vision, Codex,<br/>SymPy"]
    T --> G["4 · Garde-fou<br/>pas de réponse<br/>donnée"]
    G --> M["5 · Retenir<br/>type d'erreur,<br/>maîtrise"]
    M --> A["🔊 Réponse"]
    D -.-> L["6 · Trace<br/>chaque appel<br/>et décision"]
```

1. **Lire.** Transformer la voix de l'élève en texte, lire la feuille à travers les lunettes, et trouver le passage du cours du prof qui correspond.
2. **Décider.** Choisir quoi faire : donner un indice, vérifier le travail ou écrire un nouvel exercice. C'est notre code qui choisit, à partir des mots de l'élève (anglais, français ou darija), pas le modèle d'IA.
3. **Utiliser les outils.** Appeler le bon outil : la vision pour lire le travail, **SymPy** pour vérifier chaque étape de calcul, **Codex** pour écrire un nouvel exercice.
4. **Garde-fou.** Vérifier chaque réponse avant que l'élève l'entende. Si elle donne la réponse, elle est réécrite ou remplacée par un indice sans risque. La solution ne vient qu'après trois indices (les parents peuvent changer ce nombre, ou couper la solution).
5. **Retenir.** Garder l'erreur et son type (étourderie, problème de méthode, ou habitude qui revient). Une notion n'est maîtrisée qu'après trois réussites de suite, seul.
6. **Montrer son travail.** Noter chaque décision et chaque appel d'outil, pour que les parents, les profs et l'équipe voient pourquoi le tuteur a fait ce qu'il a fait.

**Un exemple.** L'élève dit « donne-moi juste la réponse ». Le Harness voit qu'il veut la réponse, pas de l'aide, et demande un indice à la place. Si le modèle d'IA écrit quand même « x = −2 », le garde-fou l'attrape avant qu'il soit dit et le remplace par un indice.

**Où il se trouve.** Dans [`backend/harness/`](../backend/harness) : [`flow.py`](../backend/harness/flow.py) fait un tour, [`controller.py`](../backend/harness/controller.py) décide, [`guard.py`](../backend/harness/guard.py) bloque les réponses, [`memory.py`](../backend/harness/memory.py) se souvient de l'élève. Les lunettes, la conversation en direct et le chat web passent tous par ce même Harness.

## 🛠️ Comment c'est construit

Un serveur Python (FastAPI) contient tout : le Harness, l'espace d'étude et la mémoire de l'élève (SQLite). Une app web (React) et une app Android pour les lunettes lui parlent. Les modèles d'OpenAI lisent la feuille, écoutent et parlent.

Développeurs : toutes les parties, le Harness fichier par fichier et l'histoire du projet sont dans **[Comment marche StudyLens](HOW_IT_WORKS.fr.md)**.

## 👥 Équipe

Construit en un week-end au **Codex Hackathon de Berkane, Maroc** (12–13 décembre 2026), par **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** et **Taha Moussahil**, avec deux agents IA de code. Leur journal commun est dans [`NOTES.md`](../NOTES.md).

**Aussi :** [le pitch](pitch/studylens-pitch.html) (15 diapositives, en anglais ; télécharge le dossier `docs/pitch/` et ouvre-le dans un navigateur) · [routes et contrats du tuteur des lunettes](GLASSES_README.md) · [l'idée de départ](IDEA.md)
