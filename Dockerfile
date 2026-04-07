# Dockerfile
# ==========
# Image Docker pour déploiement sur Edge (Raspberry Pi 4 / ARM64)
# ou sur n'importe quel serveur Linux.
#
# Build :  docker build -t clim-agent .
# Run   :  docker run -d --name clim-agent \
#            --env-file .env \
#            -p 8000:8000 \
#            -v $(pwd)/data:/app/data \
#            -v $(pwd)/logs:/app/logs \
#            clim-agent

# ── Image de base ──────────────────────────────────────────────────
# python:3.11-slim-bullseye = légère, compatible ARM64 (Raspberry Pi 4)
FROM python:3.11-slim-bullseye

# ── Métadonnées ────────────────────────────────────────────────────
LABEL maintainer="Cabinet Médical Clim-AI"
LABEL description="Agent de climatisation intelligente"
LABEL version="1.0.0"

# ── Variables d'environnement ──────────────────────────────────────
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV APP_HOME=/app

# ── Répertoire de travail ──────────────────────────────────────────
WORKDIR ${APP_HOME}

# ── Dépendances système ────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ── Dépendances Python ─────────────────────────────────────────────
# Copier requirements en premier (cache Docker si pas changé)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ── Code source ────────────────────────────────────────────────────
COPY . .

# ── Créer les répertoires nécessaires ─────────────────────────────
RUN mkdir -p data logs

# ── Utilisateur non-root (sécurité) ───────────────────────────────
RUN useradd -m -u 1000 agentuser && \
    chown -R agentuser:agentuser ${APP_HOME}
USER agentuser

# ── Port exposé (dashboard API) ───────────────────────────────────
EXPOSE 8000

# ── Health check ──────────────────────────────────────────────────
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# ── Commande de démarrage ─────────────────────────────────────────
CMD ["python", "main.py", "--mode=simulation"]

# ── Pour Raspberry Pi (ARM64), builder avec :
# docker buildx build --platform linux/arm64 -t clim-agent-rpi .
