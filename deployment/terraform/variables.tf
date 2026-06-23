variable "project_id" {
  type        = string
  description = "The Google Cloud Project ID"
  default     = "skinscrappin-global"
}

variable "region" {
  type        = string
  description = "The default compute region"
  default     = "northamerica-northeast1"
}

variable "zone" {
  type        = string
  description = "The default compute zone"
  default     = "northamerica-northeast1-a"
}

variable "env" {
  type        = string
  description = "Environment (e.g. dev, prod)"
  default     = "dev"
}

# La machine G2 avec GPU L4 n'existe QUE dans certaines zones spécifiques.
# northamerica-northeast1 ne supporte PAS g2-standard-4.
# La zone GPU reste us-east1-b (où les L4 sont disponibles).
variable "gpu_zone" {
  type        = string
  description = "Zone dédiée au Worker GPU (g2-standard-4 + NVIDIA L4)"
  default     = "us-east1-b"
}

variable "gpu_region" {
  type        = string
  description = "Région dédiée au Worker GPU"
  default     = "us-east1"
}
