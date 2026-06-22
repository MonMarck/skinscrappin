resource "google_pubsub_topic" "gpu_preemptions" {
  project = var.prod_project_id
  name    = "skinmaker-gpu-preemptions"
}

resource "google_storage_bucket" "skinmaker_assets" {
  project       = var.prod_project_id
  name          = "skinmaker-assets-${var.project_name}"
  location      = var.region
  force_destroy = true
  uniform_bucket_level_access = true

  lifecycle_rule {
    condition {
      age = 7
    }
    action {
      type = "Delete"
    }
  }
}

resource "google_service_account" "pubsub_push_sa" {
  project      = var.prod_project_id
  account_id   = "pubsub-push-sa"
  display_name = "Service Account for PubSub Push Subscription"
}

resource "google_pubsub_subscription" "gpu_preemptions_push" {
  project = var.prod_project_id
  name    = "skinmaker-gpu-preemptions-push"
  topic   = google_pubsub_topic.gpu_preemptions.name

  push_config {
    # URL de l'Agent Engine (Cloud Run). Remplacer par l'URL réelle après le premier déploiement.
    push_endpoint = "https://placeholder-agent-engine-url.a.run.app/api/webhook/preemption"
    oidc_token {
      service_account_email = google_service_account.pubsub_push_sa.email
    }
  }
}
