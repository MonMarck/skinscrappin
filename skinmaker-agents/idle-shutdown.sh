#!/bin/bash
# Script d'arrêt et de sauvegarde d'urgence pour les instances GPU Spot de Skinmaker
# A configurer dans les métadonnées de l'instance via la clé 'shutdown-script'

LOG_FILE="/var/log/idle-shutdown.log"
IDLE_THRESHOLD_MINUTES=20
IDLE_COUNTER=0
UTILIZATION_THRESHOLD=10

# Bucket Cloud Storage pour la récupération
RECOVERY_BUCKET="gs://skinmaker-assets/recovery"
WORKSPACE_DIR="/workspace/data"
PUBSUB_TOPIC="skinmaker-gpu-preemptions"

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

emergency_backup() {
    log "⚠️ AVIS DE PRÉEMPTION OU D'ARRÊT REÇU (SIGTERM) ! Début de la sauvegarde d'urgence..."
    
    BACKUP_FILE="/tmp/skinmaker-backup-$(hostname)-$(date +%s).tar.gz"
    
    if [ -d "$WORKSPACE_DIR" ]; then
        log "Archivage du répertoire $WORKSPACE_DIR..."
        
        # On archive tout le dossier data/ pour préserver la structure vitale du moteur ROMU
        tar -czf "$BACKUP_FILE" -C "/workspace" data/
        
        log "Upload de l'archive vers $RECOVERY_BUCKET..."
        gsutil cp "$BACKUP_FILE" "$RECOVERY_BUCKET/"
        
        log "✅ Sauvegarde d'urgence terminée avec succès."
    else
        log "Aucun dossier $WORKSPACE_DIR trouvé. Aucune sauvegarde GCS nécessaire."
        BACKUP_FILE="NONE"
    fi
    
    log "Notification Pub/Sub au Superviseur..."
    gcloud pubsub topics publish "$PUBSUB_TOPIC" \
        --message "{\"status\": \"preempted\", \"hostname\": \"$(hostname)\", \"backup\": \"$RECOVERY_BUCKET/$(basename $BACKUP_FILE)\"}"
    
    log "Arrêt imminent de l'instance."
    exit 0
}

# Intercepter le signal SIGTERM (ACPI Soft Off) envoyé par GCP 120 secondes avant la préemption
trap 'emergency_backup' SIGTERM

log "Démarrage du daemon de surveillance GPU (Seuil inactivité: ${IDLE_THRESHOLD_MINUTES} min)"

# Boucle infinie de surveillance
while true; do
    # Vérifier l'utilisation du GPU (moyenne si plusieurs GPUs)
    if command -v nvidia-smi &> /dev/null; then
        # Récupère l'utilisation sous forme d'entier (ex: 4 pour 4%)
        GPU_UTIL=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits | awk '{ sum += $1 } END { if (NR > 0) print sum / NR }' | awk '{print int($1+0.5)}')
        
        if [ "$GPU_UTIL" -lt "$UTILIZATION_THRESHOLD" ]; then
            IDLE_COUNTER=$((IDLE_COUNTER + 1))
            log "GPU inactif ($GPU_UTIL%). Compteur: $IDLE_COUNTER / $IDLE_THRESHOLD_MINUTES"
        else
            if [ "$IDLE_COUNTER" -gt 0 ]; then
                log "Activité GPU détectée ($GPU_UTIL%). Remise à zéro du compteur."
            fi
            IDLE_COUNTER=0
        fi

        if [ "$IDLE_COUNTER" -ge "$IDLE_THRESHOLD_MINUTES" ]; then
            log "Seuil d'inactivité atteint. Déclenchement de l'arrêt de la machine (Guest-Initiated Shutdown)..."
            shutdown -h now
            exit 0
        fi
    else
        log "Erreur: nvidia-smi introuvable. La machine n'a pas de GPU Nvidia ou les drivers ne sont pas installés."
        # Optionnel: on pourrait s'éteindre pour ne pas payer une machine mal configurée.
    fi

    # Attendre 1 minute (la commande sleep peut être interrompue par le trap)
    sleep 60 & wait $!
done
