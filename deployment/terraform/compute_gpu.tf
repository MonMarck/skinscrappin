# ==============================================================================
# WORKER GPU — EN ATTENTE D'APPROBATION DU QUOTA COMPUTE ENGINE
# ==============================================================================
# Ce fichier est désactivé temporairement. Le Worker GPU sera déployé manuellement
# ou via ce fichier une fois le quota "NVIDIA L4 GPUs (Compute Engine)" approuvé.
#
# ACTIONS REQUISES :
#   1. Aller sur : https://console.cloud.google.com/iam-admin/quotas?project=viralmalsale
#   2. Filtrer sur : "NVIDIA L4 GPUs" (service: Compute Engine, PAS Vertex AI)
#   3. Région : global (GPUS_ALL_REGIONS) OU us-east1
#   4. Demander une limite de 1
#
# POUR RÉACTIVER :
#   Renommer ce fichier en "compute_gpu.tf" et relancer `terraform apply`
#
# resource "google_compute_instance" "gpu_worker" {
#   name         = "skinmaker-gpu-worker-spot"
#   machine_type = "g2-standard-4"
#   zone         = var.gpu_zone
#
#   scheduling {
#     preemptible                 = true
#     automatic_restart           = false
#     provisioning_model          = "SPOT"
#     instance_termination_action = "STOP"
#   }
#
#   guest_accelerator {
#     type  = "nvidia-l4"
#     count = 1
#   }
#
#   boot_disk {
#     initialize_params {
#       image = "projects/ubuntu-os-cloud/global/images/family/ubuntu-2204-lts"
#       size  = 100
#       type  = "pd-ssd"
#     }
#   }
#
#   network_interface {
#     network = "default"
#   }
#
#   metadata_startup_script = <<-EOT
#     #!/bin/bash
#     apt-get update
#     apt-get install -y blender python3-pip python3-venv
#     pip3 install --upgrade google-cloud-pubsub google-cloud-storage google-cloud-firestore pillow opentelemetry-sdk opentelemetry-exporter-gcp-trace
#     mkdir -p /app/scripts /app/assets/vehicles
#     gsutil -m cp -r gs://skinmaker-assets-viralmalsale/code/*.py /app/scripts/
#     gsutil -m cp -r gs://skinmaker-assets-viralmalsale/vehicles/* /app/assets/vehicles/
#     nohup python3 /app/scripts/worker.py > /var/log/skinmaker_worker.log 2>&1 &
#     echo "Worker GPU démarré !"
#   EOT
#
#   service_account {
#     scopes = ["cloud-platform"]
#   }
# }
