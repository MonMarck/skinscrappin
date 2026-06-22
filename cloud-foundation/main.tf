terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  region  = var.region
  project = var.project_id
}

# Activation des APIs nécessaires sur le projet existant
resource "google_project_service" "enabled_apis" {
  project = var.project_id
  for_each = toset([
    "compute.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "iam.googleapis.com",
    "secretmanager.googleapis.com",
    "run.googleapis.com",
    "cloudbuild.googleapis.com",
    "aiplatform.googleapis.com", # Pour Vertex AI Agent Engine
    "sqladmin.googleapis.com",   # Pour Cloud SQL (Audit)
    "apphub.googleapis.com",     # Observabilité avec App Hub
  ])
  service            = each.key
  disable_on_destroy = false
}
