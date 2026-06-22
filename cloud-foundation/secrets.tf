# Secret pour l'API Figma (utilisé par l'Agent UX/UI)
resource "google_secret_manager_secret" "figma_api_key" {
  project   = var.project_id
  secret_id = "figma-api-key"
  
  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled_apis]
}

# Injection de la clé API fournie
resource "google_secret_manager_secret_version" "figma_api_key_version" {
  secret      = google_secret_manager_secret.figma_api_key.id
  secret_data = "AIzaSyAeTBuWaMDqwhkrsZV6rfQhQ5HrbAxR5sE"
}
