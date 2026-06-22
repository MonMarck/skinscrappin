resource "google_service_account" "compute_sa" {
  account_id   = "skinmaker-compute-sa"
  display_name = "Skinmaker Compute Service Account"
  project      = var.project_id
}

# Grant Vertex AI user role for Gemini API access if required
resource "google_project_iam_member" "compute_sa_roles" {
  for_each = toset([
    "roles/aiplatform.user",
    "roles/iam.serviceAccountTokenCreator"
  ])
  project = var.project_id
  role    = each.key
  member  = "serviceAccount:${google_service_account.compute_sa.email}"
}

resource "google_service_account" "cloudbuild_sa" {
  account_id   = "skinmaker-cloudbuild-sa"
  display_name = "Skinmaker Cloud Build Service Account"
  project      = var.project_id
}

resource "google_project_iam_member" "cloudbuild_sa_roles" {
  for_each = toset([
    "roles/run.admin",
    "roles/iam.serviceAccountUser",
    "roles/artifactregistry.admin"
  ])
  project = var.project_id
  role    = each.key
  member  = "serviceAccount:${google_service_account.cloudbuild_sa.email}"
}
