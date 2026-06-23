resource "google_compute_instance" "gpu_worker" {
  name         = "skinmaker-gpu-worker-spot"
  machine_type = "g2-standard-4" # Machine idéale avec 1 GPU NVIDIA L4
  zone         = var.zone

  scheduling {
    preemptible                 = true
    automatic_restart           = false
    provisioning_model          = "SPOT" # Économie FinOps de 60-91%
    instance_termination_action = "STOP"
  }

  guest_accelerator {
    type  = "nvidia-l4"
    count = 1
  }

  boot_disk {
    initialize_params {
      image = "projects/ubuntu-os-cloud/global/images/family/ubuntu-2204-lts"
      size  = 100
      type  = "pd-ssd"
    }
  }

  network_interface {
    network = "default"
    # access_config {} supprimé car l'accès externe est bloqué par la politique GCP. Cloud NAT sera utilisé.
  }

  # Injection du script de démarrage de l'infrastructure à la volée
  metadata_startup_script = <<-EOT
    #!/bin/bash
    echo "⚙️ Initialisation du worker GPU..."
    
    # 1. Mise à jour système et installation de Blender en mode Headless (sans écran graphique)
    apt-get update
    apt-get install -y blender python3-pip python3-venv

    # 2. Installation des SDKs Google Cloud requis pour le script python
    pip3 install --upgrade google-cloud-pubsub google-cloud-storage google-cloud-firestore pillow

    # 3. Création des répertoires de l'application
    mkdir -p /app/scripts
    mkdir -p /app/assets/vehicles

    # 4. Téléchargement récursif de vos assets de véhicules et de votre code depuis votre bucket sécurisé
    gsutil -m cp -r gs://skinmaker-assets-viralmalsale/code/*.py /app/scripts/
    gsutil -m cp -r gs://skinmaker-assets-viralmalsale/vehicles/* /app/assets/vehicles/

    # 5. Lancement de votre Worker GPU asynchrone en tâche de fond (redirection des logs vers syslog)
    nohup python3 /app/scripts/worker.py > /var/log/skinmaker_worker.log 2>&1 &
    
    echo "🎉 Worker GPU configuré et démarré avec succès !"
  EOT

  service_account {
    scopes = ["cloud-platform"] # Donne l'accès nécessaire à Pub/Sub, Storage et Firestore
  }
}
