output "project_id" {
  value = var.project_id
}

output "agent_engineer_sa_email" {
  value = google_service_account.agent_engineer_sa.email
}

output "agent_ux_sa_email" {
  value = google_service_account.agent_ux_sa.email
}

output "figma_secret_name" {
  value = google_secret_manager_secret.figma_api_key.name
}
