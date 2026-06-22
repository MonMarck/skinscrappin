#!/bin/bash
# Script démon d'optimisation des coûts (Phase 5)
# Objectif : Envoyer un signal ACPI G2 aux Spot VMs GPU inactives pour limiter la facturation.

IDLE_TIME_THRESHOLD=900 # 15 minutes en secondes
GPU_UTIL_THRESHOLD=5    # 5% d'utilisation GPU

echo "Démarrage du démon idle-shutdown..."

while true; do
  # Simulation de vérification via nvidia-smi
  # (ex: gpu_util=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits))
  gpu_util=0 
  
  if [ "$gpu_util" -lt "$GPU_UTIL_THRESHOLD" ]; then
    echo "Activité GPU < 5%. VM considérée comme inactive."
    # Dans un environnement réel, on vérifierait si cet état dure plus de IDLE_TIME_THRESHOLD
    echo "Envoi du signal ACPI G2 pour arrêter l'instance Spot de l'Agent Mécano..."
    
    # Commande d'arrêt Linux :
    # sudo poweroff
    
    # Pour ne pas arrêter votre PC local lors du test, on sort juste de la boucle.
    exit 0
  fi
  sleep 60
done
