# RYME AI LITE — version en ligne (contenue, prête à servir sur le réseau)
FROM python:3.12-slim

WORKDIR /app

# Dépendances du serveur (pas de compilation lourde)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code de RYME AI LITE
COPY ryme ./ryme

# Variables de configuration en ligne (à ajuster au lancement, voir `docker run`)
#   RYME_ONLINE=1          active le mode en ligne (0.0.0.0 + token)
#   RYME_TOKEN=<votre token> token d'accès requis
#   RYME_OLLAMA_URL=...    Ollama local (http://host.docker.internal:11434) ou distant
#   RYME_LITE=1            version LITE (petit modèle, pas d'images)
ENV RYME_ONLINE=1 \
    RYME_TOKEN=changer-ce-token \
    RYME_OLLAMA_URL=http://host.docker.internal:11434 \
    RYME_LITE=1 \
    RYME_WORKSPACE=/data/ryme_workspace

# Dossier de travail (artéfacts, fichiers du projet, uploads)
RUN mkdir -p /data/ryme_workspace
VOLUME ["/data/ryme_workspace"]

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "ryme.main:app", "--host", "0.0.0.0", "--port", "8000"]
