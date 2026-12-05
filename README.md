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

L'installation télécharge environ 3 Go (Python, Ollama, le modèle `qwen3:4b`) dans `C:\Users\<vous>\RYME_AI_LITE`.
Quand elle est finie, un raccourci **RYME AI LITE** apparaît sur le bureau.

## Autre méthode (sans PowerShell)

1. [Téléchargez le zip](https://github.com/RymeTVNews/RYME-AI-LITE/archive/refs/heads/main.zip) et dézippez-le dans `C:\RYME_AI_LITE`.
2. Double-cliquez sur `INSTALLER_RYME_AI_LITE.bat`.

## Utiliser

Double-cliquez sur le raccourci **RYME AI LITE** : le navigateur s'ouvre sur http://127.0.0.1:8000.
Le premier message est lent (chargement du modèle). Pour arrêter, fermez la fenêtre noire du serveur.

## Interface et conversation

L'affichage est une **page web sur fond blanc**, claire et lisible. Toutes les conversations sont en **français**, et les réponses de RYME AI LITE sont **directes et courtes** (une ou deux phrases maximum, sans préambule).

### Agent de conversation rapide

Le bouton **⚡ Agent rapide** (en haut à droite, ou la commande `/rapide`) active un agent optimisé pour la vitesse :

- **Modèle plus petit** (`qwen3:8b` au lieu de `qwen3:14b`, configurable via `RYME_FAST_MODEL`) ;
- **réflexion désactivée** (pas de `think`) ;
- **contexte réduit** (`RYME_FAST_NUM_CTX`, défaut 2048) et **moins d'étapes** (`RYME_FAST_MAX_STEPS`, défaut 4).

Idéal pour les questions simples où la rapidité prime.

## Version en ligne

Une version de RYME AI LITE qui fonctionne **en ligne** (accessible depuis le réseau ou Internet) est fournie.

### Activer le mode en ligne

Lancez `LANCER_RYME_AI_ONLINE.bat` (Windows), ou lancez le serveur avec les variables d'environnement :

```powershell
$env:RYME_ONLINE = "1"
$env:RYME_TOKEN  = "votre-token-secret"
# Ollama local sur ce serveur, ou un Ollama distant :
$env:RYME_OLLAMA_URL = "http://127.0.0.1:11434"
.venv\Scripts\python.exe -m uvicorn ryme.main:app --host 0.0.0.0 --port 8000
```

Le serveur s'écoute alors sur **`0.0.0.0:8000`** (accessible depuis l'extérieur via l'adresse IP du serveur).

### Sécurité en ligne

- **Token d'accès obligatoire** : toutes les routes (chat, API, fichiers) exigent le token, envoyé via le header `X-RYME-Token` (ou `Authorization: Bearer …`). L'interface web demande le token au premier chargement.
- **Exécution de commandes désactivée** : `run_command` et `run_python` sont retirés du modèle en ligne (risque d'exécution arbitraire sur le serveur). Pour les réactiver sur un serveur de confiance : `RYME_ONLINE_TOOLS=1`.
- **Fichiers servis via `/api/download`** (authentifié, avec en-têtes de sécurité), jamais en direct via `/files`. Les outils de fichiers restent confinés au dossier de travail (sable).
- **`web_fetch`** refuse déjà les adresses privées (anti-SSRF).

### Conteneur (Docker)

Un `Dockerfile` est fourni pour déployer en ligne :

```bash
docker build -t ryme-ai-lite .
docker run -d -p 8000:8000 \
  -e RYME_TOKEN="votre-token-secret" \
  -e RYME_OLLAMA_URL="http://host.docker.internal:11434" \
  -v ryme_data:/data/ryme_workspace \
  ryme-ai-lite
```

Puis ouvrez `http://<adresse-IP>:8000` et entrez le token.

> Remarque : en ligne, un modèle local sur un serveur distant est plus lent qu'en local. Pour une bonne latence, hébergez l'Ollama sur le même serveur (ou à proximité) et pointez `RYME_OLLAMA_URL` dessus.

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
- **Autorisations :** écrire ou modifier un fichier demande votre accord (carte « Autoriser / Refuser ») sauf si vous cochez « Modifier mes fichiers sans demander ». Lancer une commande ou du Python demande **toujours** votre accord.
- **Dossier de projet :** `/dossier C:\mon\projet` fait travailler l'IA dans votre dossier ; elle ne peut pas sortir de ce dossier.
- **Mémoire du projet :** `/init` crée un fichier `RYME.md` (instructions lues à chaque conversation).
- **Mémoire de conversation :** les vieux messages sont retirés automatiquement ; `/compact` résume la conversation.
- **Commandes :** `/aide`, `/rapide`, `/dossier`, `/init`, `/mode`, `/taches`, `/compact`, `/nouveau`.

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

- Sur un processeur seul, les réponses sont lentes (quelques mots par seconde) et moins fiables qu'avec un gros modèle. Utilisez **⚡ Agent rapide** pour accélérer les conversations simples.
- Le code et les commandes demandés à l'IA s'exécutent directement sur votre PC, mais seulement après votre accord.
- Les scripts d'installation n'ont pas encore été testés sur un vrai Windows : en cas d'erreur, ouvrez une « issue » avec le message affiché.

Mode d'emploi détaillé : `LISEZMOI.txt`.
