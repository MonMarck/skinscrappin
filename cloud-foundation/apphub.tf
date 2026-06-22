# ==============================================================================
# Observabilité Centralisée : Google Cloud App Hub
# ==============================================================================

# Note : L'API App Hub s'active au niveau du projet. L'enregistrement se fait 
# en attachant des workloads/services par la suite.

# 1. Définition unifiée de l'Application "Skinmaker"
resource "google_apphub_application" "skinmaker_app" {
  application_id = "skinmaker-premium"
  location       = var.region
  project        = var.project_id

  display_name = "Skinmaker Premium App"
  description  = "Génération multi-agents de textures Wreckfest 2 (Cloud Run, Vertex AI)"
  
  scope {
    type = "REGIONAL"
  }

  attributes {
    environment {
      type = "PRODUCTION"
    }
    business_owners {
      display_name = "Équipe DevSecOps"
      email        = "ops@skinmaker.local"
    }
  }
}
