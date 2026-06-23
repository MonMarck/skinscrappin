resource "google_pubsub_topic" "agent_webhook_topic" {
  name    = "skinmaker-agent-events"
  project = var.project_id
}

resource "google_pubsub_subscription" "agent_webhook_sub" {
  name    = "skinmaker-agent-webhook"
  topic   = google_pubsub_topic.agent_webhook_topic.name
  project = var.project_id

  push_config {
    push_endpoint = "https://placeholder-url.com/webhook"

    # In a real deployment, the Cloud Build pipeline will update this 
    # to the actual Cloud Run URL after deployment
  }
}

resource "google_pubsub_subscription" "gpu_worker_pull" {
  name    = "gpu-worker-pull-sub-${var.env}"
  topic   = google_pubsub_topic.agent_webhook_topic.name
  project = var.project_id

  # Configurations spécifiques pour protéger les Spot VMs :
  ack_deadline_seconds = 600 # Donne 10 minutes à Blender pour finir le rendu
  message_retention_duration = "86400s"
  
  expiration_policy {
    ttl = "86400s" # 24h avant l'expiration si aucune VM n'est en ligne
  }
}
