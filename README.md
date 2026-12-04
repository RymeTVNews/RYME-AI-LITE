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

## Importer des fichiers

Le bouton 📎 (ou le glisser-déposer) ajoute jusqu'à 5 fichiers texte (txt, md, csv, json, code…, 300 Ko max chacun).
PDF, Word et images ne sont pas encore pris en charge. Dans cette version Lite, l'IA ne voit que le début des gros fichiers (6000 caractères) ; la copie complète est dans `RYME_workspace\uploads`.

## Mettre à jour

Relancez la même ligne PowerShell : elle remplace les fichiers du programme et garde votre installation.

## À savoir

- Sur un processeur seul, les réponses sont lentes (quelques mots par seconde) et moins fiables qu'avec un gros modèle.
- Le code Python demandé à l'IA ne s'exécute que si vous cochez la case dans l'interface ; sans Docker, il tourne directement sur votre PC.
- Les scripts d'installation n'ont pas encore été testés sur un vrai Windows : en cas d'erreur, ouvrez une « issue » avec le message affiché.

Mode d'emploi détaillé : `LISEZMOI.txt`.
