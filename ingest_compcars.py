import os
import argparse
from google.cloud import discoveryengine

def ingest_compcars_dataset(
    project_id: str,
    location: str,
    data_store_id: str,
    gcs_uri: str
):
    """
    Ingère le dataset CompCars (fichiers JSONL avec les URI des images) dans Vertex AI Search.
    
    Args:
        project_id: L'ID du projet Google Cloud (ex: 'ingo-scan-3d').
        location: La région de Vertex AI Search (ex: 'global' ou 'eu').
        data_store_id: L'ID du Data Store multimodal créé dans la console.
        gcs_uri: Le chemin GCS contenant les métadonnées (ex: 'gs://skinmaker-assets/compcars/*.jsonl').
    """
    # Initialisation du client Discovery Engine
    client = discoveryengine.DocumentServiceClient()

    # Le chemin complet vers la branche par défaut du Data Store
    parent = client.branch_path(
        project=project_id,
        location=location,
        data_store=data_store_id,
        branch="default_branch",
    )

    # Configuration de la source GCS
    gcs_source = discoveryengine.GcsSource(
        input_uris=[gcs_uri], 
        data_schema="custom" # Schéma JSONL
    )

    # Création de la requête d'importation
    request = discoveryengine.ImportDocumentsRequest(
        parent=parent,
        gcs_source=gcs_source,
        reconciliation_mode=discoveryengine.ImportDocumentsRequest.ReconciliationMode.INCREMENTAL,
    )

    print(f"🚀 Lancement de l'ingestion vectorielle depuis {gcs_uri} vers le Data Store '{data_store_id}'...")
    
    # Exécution de l'opération longue (LRO)
    operation = client.import_documents(request=request)
    
    print("⏳ En attente de la finalisation de l'indexation (cela peut prendre du temps pour 170k images)...")
    
    try:
        response = operation.result()
        print("✅ Ingestion terminée avec succès !")
        # Affichage des métadonnées de l'importation
        if response.error_samples:
            print("⚠️ Quelques erreurs mineures ont été rencontrées (voir logs Cloud Logging).")
            
        return response
    except Exception as e:
        print(f"❌ Erreur lors de l'ingestion : {e}")
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Script d'ingestion RAG pour CompCars (Vertex AI Search)")
    parser.add_argument("--project_id", type=str, default="ingo-scan-3d", help="ID du projet Google Cloud")
    parser.add_argument("--location", type=str, default="global", help="Région du Data Store")
    parser.add_argument("--data_store_id", type=str, required=True, help="ID du Data Store (ex: compcars-datastore-123)")
    parser.add_argument("--gcs_uri", type=str, default="gs://skinmaker-assets/compcars_metadata/*.jsonl", help="URI GCS des fichiers JSONL")
    
    args = parser.parse_args()
    
    ingest_compcars_dataset(
        project_id=args.project_id,
        location=args.location,
        data_store_id=args.data_store_id,
        gcs_uri=args.gcs_uri
    )
