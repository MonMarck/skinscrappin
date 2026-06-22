# Dockerfile sécurisé pour le déploiement sur Vertex AI Agent Engine / Cloud Run
FROM python:3.10-slim

# Configuration de l'utilisateur non-root pour la sécurité (DevSecOps)
RUN useradd -m agentuser
USER agentuser

WORKDIR /app

COPY --chown=agentuser:agentuser requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=agentuser:agentuser . .

# Déclaration du port pour A2A (gRPC ou HTTP)
ENV PORT=8080
EXPOSE 8080

CMD ["python", "engineer_agent.py"]
