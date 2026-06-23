variable "project_id" {
  type        = string
  description = "The Google Cloud Project ID"
  default     = "skinscrappin-global"
}

variable "region" {
  type        = string
  description = "The default compute region"
  default     = "us-east1"
}

variable "zone" {
  type        = string
  description = "The default compute zone"
  default     = "us-east1-c"
}

variable "env" {
  type        = string
  description = "Environment (e.g. dev, prod)"
  default     = "dev"
}
