# RYME AI LITE

IA 100 % locale pour Windows, **sans carte graphique NVIDIA** (testée sur le papier pour 8 Go de RAM).
Elle tourne entièrement sur votre ordinateur : chat, aide au code, recherche web, lecture et écriture de fichiers.
Pas de génération d'images dans cette version (il faut une carte NVIDIA).

## Installer en une ligne

1. Ouvrez le menu Démarrer, tapez **PowerShell** et ouvrez-le.
2. Collez cette ligne puis appuyez sur Entrée :

```powershell
irm https://raw.githubusercontent.com/RymeTVNews/RYME-AI-LITE/main/install-online.ps1 | iex
```

L'installation télécharge environ 4,5 Go (Python, Ollama, le modèle `qwen3:4b` et le petit modèle rapide `qwen3:1.7b`) dans `C:\Users\<vous>\RYME_AI_LITE`.
Quand elle est finie, un raccourci **RYME AI LITE** apparaît sur le bureau.

## Autre méthode (sans PowerShell)

1. [Téléchargez le zip](https://github.com/RymeTVNews/RYME-AI-LITE/archive/refs/heads/main.zip) et dézippez-le dans `C:\RYME_AI_LITE`.
2. Double-cliquez sur `INSTALLER_RYME_AI_LITE.bat`.

## Utiliser

Double-cliquez sur le raccourci **RYME AI LITE** : le navigateur s'ouvre sur http://127.0.0.1:8000.
Le premier message est lent (chargement du modèle). Pour arrêter, fermez la fenêtre noire du serveur.

## Modes : rapide ou agent
- **Auto** (par défaut) : discussion → mode rapide ; dès que la demande parle de fichiers, du web, de commandes ou de code → mode agent.
- **⚡ Rapide** : petit modèle `qwen3:1.7b`, sans outils, contexte court. Réponses en quelques secondes.
- **🛠 Agent** : modèle principal avec tous les outils (plus lent).
- Choix dans la liste « Mode » en haut de la page, ou avec `/rapide`, `/agent`, `/auto`.
- Si `qwen3:1.7b` n'est pas installé : `ollama pull qwen3:1.7b` (sinon RYME utilise le modèle principal).
- **Recherche web automatique** : avant de répondre à une question, RYME cherche sur internet (DuckDuckGo, sans clé) et s'appuie sur les résultats en citant ses sources. Case « Recherche web » en haut de la page, ou `/web on` / `/web off`. Réglages : `RYME_AUTO_SEARCH=0`, `RYME_SEARCH_RESULTS`. Pas de recherche pour les salutations ni pour les demandes sur vos fichiers.
- RYME répond toujours en français, en 1 à 3 phrases. Réglages : `RYME_FAST_MODEL`, `RYME_MAX_TOKENS`, `RYME_KEEP_ALIVE`.
- Interface claire (fond blanc), réponses mises en forme (titres, listes, tableaux, code avec bouton « Copier »).

## Studio 2D : images et vidéos
- Bouton **🎨 Studio 2D** (en haut de la page), raccourci bureau **RYME Studio 2D** ou `LANCER_STUDIO_2D.bat` (ouvre directement le Studio).
- Décrivez votre idée, puis **Lancer l'agent Image** ou **Lancer l'agent Vidéo** (ou tapez `/image …`, `/video …`).
- Vous pouvez aussi écrire simplement « dessine un chat orange » ou « fais une vidéo d'une fusée » : RYME lance tout seul l'agent Image ou Vidéo (sans recherche web). Réglages : `RYME_STUDIO_MODEL`, `RYME_STUDIO_TOKENS`.
- Image jointe (📎) + « transforme cet avatar en dessin 2D » : RYME décrit votre image avec le petit modèle de vision `moondream` (installé par l'installateur) puis dessine à partir de cette description. Ce n'est pas une copie fidèle : le dessin est une interprétation.
- **Image 2D** : dessin vectoriel SVG (logo, illustration, affiche), téléchargeable en SVG ou PNG.
- **Vidéo 2D** : animation courte (formes, texte, mouvements), **racontée par une voix** (voix française de Windows, hors ligne) avec sous-titres. Téléchargeable en **WebM** (avec la voix ; lecteur VLC, Chrome, Edge) et en **MP4** (lisible partout, grâce à FFmpeg installé automatiquement).
- Si aucune voix française n'est installée dans Windows (Paramètres > Heure et langue > Voix), la vidéo est muette avec sous-titres : RYME le signale.
- **Visionneuse** : cliquez sur « Agrandir » ou sur une création dans « Mes créations » (galerie avec miniatures, flèches ◀ ▶ et touche Échap). Les boutons bleus téléchargent l'image (SVG/PNG) ou la vidéo (WebM/MP4). La vidéo est enregistrée en temps réel : comptez sa durée, puis le téléchargement est immédiat les fois suivantes.
- Rien n'est envoyé sur internet. Sur un PC sans carte graphique, comptez 1 à 3 minutes. Les créations sont dans `RYME_workspace\images` et dans « Mes créations ».
- Ce ne sont pas des images photo-réalistes : ce sont des dessins simples. Les formes sont générées par le modèle ; le résultat dépend de sa qualité.

## Importer des fichiers (tous types)

Le bouton 📎 (ou le glisser-déposer) ajoute jusqu'à 5 fichiers de 15 Mo maximum :

| Type | Lecture |
|---|---|
| Texte, code, csv, json, html, rtf… | contenu complet |
| PDF | texte (60 pages max ; les scans ne sont pas lus) |
| Word (.docx), Excel (.xlsx), PowerPoint (.pptx), OpenDocument, epub | texte extrait |
| zip | liste des fichiers contenus |
| Images | description automatique si le modèle de vision est installé : `ollama pull moondream` (lent, optionnel) |
| Audio, vidéo, autres binaires, anciens .doc/.xls/.ppt | fichier reçu, contenu non lisible |

Le modèle voit le début du texte (6000 caractères en Lite) ; le texte complet est rangé dans le dossier de travail, sous `uploads_ryme`, et l'IA peut le relire par morceaux.

## Fonctions « agent » (inspirées de Claude Code)

- **Outils :** lire, chercher (`find_files`, `search_text`), créer et modifier des fichiers (`write_file`, `edit_file`), lancer des commandes Windows et du Python, chercher sur le web, lire une page web, tenir une liste de tâches.
- **Autorisations :** écrire ou modifier un fichier demande votre accord (carte « Autoriser / Refuser ») sauf si vous cochez « Modifier mes fichiers sans demander ». Lancer une commande ou du Python demande **toujours** votre accord. Affinez outil par outil avec `/permissions` : `autoriser`, `refuser`, `demander` ou `oublier` un outil (règles gardées dans `RYME_workspace\permissions.json`).
- **Dossier de projet :** `/dossier C:\mon\projet` fait travailler l'IA dans votre dossier ; elle ne peut pas sortir de ce dossier.
- **Mémoire du projet :** `/init` crée un fichier `RYME.md` (instructions lues à chaque conversation).
- **Mémoire de conversation :** la conversation est résumée **automatiquement** quand elle approche de la limite (sinon les plus vieux messages sont retirés) ; `/compact` résume à la demande, `/stats` montre l'état de la mémoire.
- **Diagnostic :** `/doctor` vérifie l'installation (Ollama, modèles, ffmpeg, dossier, recherche web, espace disque) et indique quoi corriger.
- **Conversations conservées :** chaque échange est enregistré dans `RYME_workspace\sessions` : rouvrir RYME retrouve la conversation (dossier et réglages compris), et la page réaffiche l'historique. `/reprendre` retrouve une ancienne conversation (après « Nouvelle conversation »), `/reprendre 2` en choisit une autre.
- **Commandes :** `/aide`, `/dossier`, `/init`, `/mode`, `/taches`, `/compact`, `/stats`, `/doctor`, `/permissions`, `/reprendre`, `/nouveau`.

- **Réponses en continu :** le texte s'affiche mot par mot ; le bouton **Arrêter** (à la place d'Envoyer pendant la génération) interrompt la réponse.

Limites honnêtes : sur un processeur, un modèle de 4 milliards de paramètres est lent et se trompe souvent dans les tâches en plusieurs étapes. Gardez les demandes petites, vérifiez ce qu'il propose avant d'autoriser, et ne l'utilisez pas sur des fichiers que vous n'avez pas sauvegardés.

## Menu à gauche

| Groupe | Contenu |
|---|---|
| ✚ **Créer** | Nouvelle conversation, nouveau projet (dossier + `RYME.md`), nouveau fichier, et des modèles de demandes : page web, script Python, document, tableau CSV |
| 🔍 **Rechercher** | Dans les fichiers du projet, dans la conversation, sur le web |
| 📁 **Projet** | Changer de dossier de travail, explorer les fichiers (aperçu, téléchargement), instructions `RYME.md`, importer un fichier |
| 🧩 **Artéfacts** | Les fichiers créés ou modifiés par RYME, avec aperçu (les pages HTML s'affichent dans un cadre isolé, scripts désactivés sauf demande) |
| 🔌 **Plug-ins** | Les commandes ajoutées par les plug-ins (`/relire`, `/expliquer`, `/tests`, `/corriger`, `/commit`, `/resumer`, `/traduire`, `/ameliorer`, `/bilan`, `/todo`) |

## Plug-ins

Un plug-in est un dossier contenant un fichier `plugin.json`, rangé dans `RYME_workspace\plugins`. Il ajoute des commandes `/` qui préparent une demande :

```json
{
  "name": "Mon plug-in",
  "description": "Ce que fait le plug-in",
  "commands": [
    {"name": "bonjour", "description": "Dire bonjour", "default": "le monde",
     "prompt": "Dis bonjour de façon amusante à : {args}"}
  ]
}
```

`{args}` est remplacé par ce que vous tapez après la commande (`/bonjour Marie`), ou par `default` si vous n'écrivez rien. Un plug-in ne contient **aucun code** : il ne peut rien exécuter lui-même, et les autorisations habituelles s'appliquent. Le bouton « Créer un plug-in d'exemple » du menu en crée un pour vous.

## Mettre à jour

Relancez la même ligne PowerShell : elle remplace les fichiers du programme et garde votre installation.

## À savoir

- Sur un processeur seul, les réponses sont lentes (quelques mots par seconde) et moins fiables qu'avec un gros modèle.
- Le code et les commandes demandés à l'IA s'exécutent directement sur votre PC, mais seulement après votre accord.
- Les scripts d'installation n'ont pas encore été testés sur un vrai Windows : en cas d'erreur, ouvrez une « issue » avec le message affiché.

Mode d'emploi détaillé : `LISEZMOI.txt`.
