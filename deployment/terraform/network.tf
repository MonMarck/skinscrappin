resource "google_compute_router" "router" {
  name    = "skinmaker-router"
  region  = var.region
  network = "default"
  project = var.project_id
}

resource "google_compute_router_nat" "nat" {
  name                               = "skinmaker-nat"
  router                             = google_compute_router.router.name
  region                             = google_compute_router.router.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
  project                            = var.project_id
}

# Routeur NAT dédié à la région GPU (us-east1) — séparé du routeur principal
resource "google_compute_router" "gpu_router" {
  name    = "skinmaker-gpu-router"
  region  = var.gpu_region
  network = "default"
  project = var.project_id
}

resource "google_compute_router_nat" "gpu_nat" {
  name                               = "skinmaker-gpu-nat"
  router                             = google_compute_router.gpu_router.name
  region                             = google_compute_router.gpu_router.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
  project                            = var.project_id
}
