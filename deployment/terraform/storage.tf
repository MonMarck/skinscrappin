resource "google_storage_bucket" "skinmaker_assets" {
  name                        = "skinmaker-assets-${var.project_id}"
  location                    = var.region
  force_destroy               = true
  uniform_bucket_level_access = true

  # Standard class in the same region ensures highest performance/lowest latency
  storage_class = "STANDARD"

  versioning {
    enabled = true
  }

  # Removed 30-day deletion rule to preserve valuable generations
  lifecycle_rule {
    condition {
      num_newer_versions = 5
    }
    action {
      type = "Delete"
    }
  }

  # CORS configuration to allow direct high-performance uploads/downloads from frontend
  cors {
    origin          = ["*"]
    method          = ["GET", "HEAD", "PUT", "POST", "DELETE"]
    response_header = ["*"]
    max_age_seconds = 3600
  }
}

# Grant the compute service account objectAdmin to the bucket
resource "google_storage_bucket_iam_member" "compute_sa_bucket_access" {
  bucket = google_storage_bucket.skinmaker_assets.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.compute_sa.email}"
}
