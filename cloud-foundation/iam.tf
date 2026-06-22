# Compte de service pour l'Agent Ingénieur (ReAct / ADK)
resource "google_service_account" "agent_engineer_sa" {
  project      = var.project_id
  account_id   = "agent-engineer-sa"
  display_name = "Service Account pour l'Agent Ingénieur Python"
  depends_on   = [google_project_service.enabled_apis]
}

# Attribution des rôles (Moindre privilège) pour Vertex AI
resource "google_project_iam_member" "agent_engineer_vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.agent_engineer_sa.email}"
}

# L'agent UX/UI aura besoin d'accéder au Secret Manager pour la clé Figma
resource "google_service_account" "agent_ux_sa" {
  project      = var.project_id
  account_id   = "agent-ux-sa"
  display_name = "Service Account pour l'Agent UX/UI"
  depends_on   = [google_project_service.enabled_apis]
}

resource "google_secret_manager_secret_iam_member" "agent_ux_secret_accessor" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.figma_api_key.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_ux_sa.email}"
}
