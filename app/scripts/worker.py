import os
import json
import time
import subprocess
import tempfile
from google.cloud import pubsub_v1
from google.cloud import storage
from google.cloud import firestore

PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "skinmaker-dev")
SUBSCRIPTION_ID = "skinmaker-agent-webhook"
COLLECTION_NAME = "generation_jobs"
OUTPUT_BUCKET = "skinmaker-assets-viralmalsale"

def download_from_gcs(gcs_url: str, local_path: str):
    """Télécharge un fichier depuis GCS."""
    storage_client = storage.Client(project=PROJECT_ID)
    # gcs_url format: gs://bucket-name/path/to/blob
    if not gcs_url.startswith("gs://"):
        raise ValueError(f"Invalid GCS URL: {gcs_url}")
    
    parts = gcs_url[5:].split("/", 1)
    bucket_name = parts[0]
    blob_name = parts[1]
    
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(blob_name)
    blob.download_to_filename(local_path)
    print(f"Téléchargé {gcs_url} vers {local_path}")

def upload_to_gcs(local_path: str, destination_blob_name: str) -> str:
    """Upload un fichier vers GCS et retourne l'URL gs://."""
    storage_client = storage.Client(project=PROJECT_ID)
    bucket = storage_client.bucket(OUTPUT_BUCKET)
    blob = bucket.blob(destination_blob_name)
    blob.upload_from_filename(local_path)
    gcs_url = f"gs://{OUTPUT_BUCKET}/{destination_blob_name}"
    print(f"Uploadé {local_path} vers {gcs_url}")
    return gcs_url

def update_job_status(job_id: str, status: str, result_url: str = None, error: str = None):
    """Met à jour le document Firestore du job."""
    db = firestore.Client(project=PROJECT_ID)
    doc_ref = db.collection(COLLECTION_NAME).document(job_id)
    update_data = {"status": status, "updated_at": firestore.SERVER_TIMESTAMP}
    if result_url:
        update_data["result_url"] = result_url
    if error:
        update_data["error"] = error
    doc_ref.set(update_data, merge=True)
    print(f"Job {job_id} mis à jour avec le statut: {status}")

def process_message(message: pubsub_v1.subscriber.message.Message):
    """Traite un message reçu depuis Pub/Sub."""
    print(f"Message reçu: {message.data}")
    try:
        data = json.loads(message.data.decode("utf-8"))
        job_id = data["job_id"]
        vehicle_id = data["vehicle_id"]
        generated_texture_url = data["generated_texture_url"]
        
        update_job_status(job_id, "processing")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = os.path.join(tmpdir, "input.png")
            output_path = os.path.join(tmpdir, "output.png")
            
            # 1. Télécharger l'image IA générée
            download_from_gcs(generated_texture_url, input_path)
            
            # 2. Exécuter Blender en mode Headless
            script_dir = os.path.dirname(os.path.abspath(__file__))
            bake_script = os.path.join(script_dir, "bake_texture_mz.py")
            
            # Remarque: Dans un cas réel, un fichier .blend spécifique au véhicule serait chargé
            blender_cmd = [
                "blender",
                "-b",
                "--python", bake_script,
                "--",
                "--input", input_path,
                "--output", output_path
            ]
            
            print(f"Exécution de: {' '.join(blender_cmd)}")
            result = subprocess.run(blender_cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                print(f"Erreur Blender: {result.stderr}")
                raise RuntimeError(f"Échec de l'exécution Blender: {result.stderr}")
            
            # 3. Uploader le résultat final vers GCS
            dest_blob = f"output/{job_id}/final_texture.png"
            final_url = upload_to_gcs(output_path, dest_blob)
            
            # 4. Mettre à jour Firestore
            update_job_status(job_id, "completed", result_url=final_url)
            
        # Acquitter le message
        message.ack()
        print(f"Message {message.message_id} acquitté avec succès.")
        
    except Exception as e:
        print(f"Erreur lors du traitement: {e}")
        # En cas d'erreur, on met à jour Firestore si on a pu parser le job_id
        try:
            data = json.loads(message.data.decode("utf-8"))
            if "job_id" in data:
                update_job_status(data["job_id"], "failed", error=str(e))
        except Exception:
            pass
        # On n'acquitte pas forcément si on veut un retry, ou on acquitte pour éviter la boucle infinie.
        # Ici on acquitte pour éviter le poison message.
        message.ack()

def main():
    subscriber = pubsub_v1.SubscriberClient()
    subscription_path = subscriber.subscription_path(PROJECT_ID, SUBSCRIPTION_ID)
    
    print(f"Écoute des messages sur {subscription_path}...\n")
    streaming_pull_future = subscriber.subscribe(subscription_path, callback=process_message)
    
    try:
        streaming_pull_future.result()
    except KeyboardInterrupt:
        streaming_pull_future.cancel()
        streaming_pull_future.result()

if __name__ == "__main__":
    main()
