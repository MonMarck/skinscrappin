#!/bin/bash
# Script de shutdown pour éteindre la VM Spot en cas d'inactivité
# Ce script vérifie si worker.py travaille (CPU, etc.) et l'éteint si inactif.

echo "Démarrage du watchdog FinOps (idle shutdown)..."

# Configuration
IDLE_THRESHOLD_MINUTES=15
CHECK_INTERVAL_SECONDS=60

idle_count=0
max_idle_count=$((IDLE_THRESHOLD_MINUTES * 60 / CHECK_INTERVAL_SECONDS))

while true; do
  # Vérifier si blender tourne
  if pgrep -x "blender" > /dev/null; then
    idle_count=0
  else
    idle_count=$((idle_count+1))
  fi

  if [ $idle_count -ge $max_idle_count ]; then
    echo "Inactivité détectée pendant $IDLE_THRESHOLD_MINUTES minutes. Extinction de la VM..."
    sudo poweroff
    exit 0
  fi

  sleep $CHECK_INTERVAL_SECONDS
done
