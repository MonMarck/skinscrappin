variable "project_id" {
  description = "L'ID du projet GCP existant"
  type        = string
  default     = "ingo-scan-3d" # Projet sélectionné dans la console
}

variable "region" {
  description = "La région GCP par défaut"
  type        = string
  default     = "europe-west1"
}
