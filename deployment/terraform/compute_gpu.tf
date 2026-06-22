resource "google_compute_instance_template" "gpu_ondemand_template" {
  name_prefix  = "skinmaker-gpu-ondemand-"
  machine_type = "g2-standard-4" # L4 GPU instance type
  region       = var.region

  scheduling {
    preemptible        = false
    automatic_restart  = true
    provisioning_model = "STANDARD"
  }

  disk {
    source_image = "projects/deeplearning-platform-release/global/images/family/common-cu129-ubuntu-2204-nvidia-580"
    auto_delete  = true
    boot         = true
    disk_size_gb = 100
  }

  guest_accelerator {
    type  = "nvidia-l4"
    count = 1
  }

  network_interface {
    network = "default"
    access_config {
      // Ephemeral public IP
    }
  }

  service_account {
    email  = google_service_account.compute_sa.email
    scopes = ["cloud-platform"]
  }

  # Injection du Startup Script dynamique
  metadata = {
    startup-script = <<-EOT
      #!/bin/bash
      echo "🚀 [STARTUP] Initialisation de la Spot VM GPU..."
      
      # Création des répertoires de travail
      mkdir -p /app/scripts
      mkdir -p /assets/vehicles/car01

      # 1. Installation des dépendances système et Python
      apt-get update
      apt-get install -y blender python3-pip
      pip3 install google-cloud-storage google-cloud-pubsub google-cloud-firestore

      # 2. Téléchargement dynamique du code depuis notre bucket GCS sécurisé
      # L'interpolation Terraform $${var.env} permet de cibler le bon bucket
      gsutil cp gs://skinmaker-assets-${var.env}/code/worker.py /app/
      gsutil cp gs://skinmaker-assets-${var.env}/code/bake_texture_mz.py /app/scripts/
      gsutil cp gs://skinmaker-assets-${var.env}/scripts/idle-shutdown.sh /app/scripts/

      # Rendre le script d'extinction exécutable
      chmod +x /app/scripts/idle-shutdown.sh

      # 3. Lancement des démons en arrière-plan
      echo "⚙️ [STARTUP] Lancement du Watchdog FinOps..."
      nohup bash /app/scripts/idle-shutdown.sh > /var/log/idle-shutdown.log 2>&1 &

      echo "⚙️ [STARTUP] Lancement du Worker GPU Pub/Sub..."
      nohup python3 /app/worker.py > /var/log/gpu-worker.log 2>&1 &
      
      echo "✅ [STARTUP] Instance prête."
    EOT
  }

  lifecycle {
    create_before_destroy = true
  }
}
