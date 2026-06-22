resource "google_service_account" "gpu_vm_sa" {
  project      = var.prod_project_id
  account_id   = "skinmaker-gpu-vm-sa"
  display_name = "Service Account for GPU Spot VMs"
}

resource "google_pubsub_topic_iam_member" "gpu_pubsub_publisher" {
  project = var.prod_project_id
  topic   = google_pubsub_topic.gpu_preemptions.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_service_account.gpu_vm_sa.email}"
}

resource "google_storage_bucket_iam_member" "gpu_storage_admin" {
  bucket = google_storage_bucket.skinmaker_assets.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.gpu_vm_sa.email}"
}

resource "google_compute_instance_template" "gpu_spot_template" {
  project      = var.prod_project_id
  name_prefix  = "skinmaker-gpu-spot-"
  machine_type = "n1-standard-4"
  region       = var.region

  # Configuration Spot/Preemptible
  scheduling {
    preemptible         = true
    automatic_restart   = false
    provisioning_model  = "SPOT"
  }

  # Attachement d'un GPU (ex: T4)
  guest_accelerator {
    type  = "nvidia-tesla-t4"
    count = 1
  }

  disk {
    source_image = "projects/deeplearning-platform-release/global/images/family/common-cu121"
    auto_delete  = true
    boot         = true
    disk_size_gb = 100
  }

  network_interface {
    network = "default"
    access_config {}
  }

  # Injection du script de shutdown et configuration d'installation Nvidia
  metadata = {
    "shutdown-script" = file("../../idle-shutdown.sh")
    "install-nvidia-driver" = "True"
  }

  service_account {
    email  = google_service_account.gpu_vm_sa.email
    scopes = ["cloud-platform"]
  }

  lifecycle {
    create_before_destroy = true
  }
}
