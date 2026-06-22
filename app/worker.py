import os
import json
import time
import subprocess
import tempfile
from google.cloud import pubsub_v1
from google.cloud import storage
from google.cloud import firestore

PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "skinmaker-dev")
ENV = os.environ.get("ENV", "prod")
SUBSCRIPTION_ID = f"agent-events-sub-{ENV}" # Assuming subscription name is matched to topic
COLLECTION_NAME = "gpu_tasks"
OUTPUT_BUCKET = f"skinmaker-assets-{ENV}"

def download_from_gcs(gcs_url: str, local_path: str):
    """Télécharge un fichier depuis GCS."""
    storage_client = storage.Client(project=PROJECT_ID)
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

def update_job_status(task_id: str, status: str, texture_url: str = None, error: str = None):
    """Met à jour le document Firestore du job."""
    db = firestore.Client(project=PROJECT_ID)
    doc_ref = db.collection(COLLECTION_NAME).document(task_id)
    update_data = {"status": status}
    if texture_url:
        update_data["texture_url"] = texture_url
    if error:
        update_data["error"] = error
    doc_ref.set(update_data, merge=True)
    print(f"Tâche {task_id} mise à jour avec le statut: {status}")

def process_message(message: pubsub_v1.subscriber.message.Message):
    """Traite un message reçu depuis Pub/Sub."""
    print(f"Message reçu: {message.data}")
    try:
        data = json.loads(message.data.decode("utf-8"))
        task_id = data["task_id"]
        vehicle_id = data["vehicle_id"]
        raw_ai_image_url = data["raw_ai_image_url"]
        
        update_job_status(task_id, "processing")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = os.path.join(tmpdir, "input.png")
            output_path = os.path.join(tmpdir, "output.png")
            
            # 1. Télécharger l'image IA générée
            download_from_gcs(raw_ai_image_url, input_path)
            
            # 2. Exécuter Blender en mode Headless
            script_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts")
            bake_script = os.path.join(script_dir, "bake_texture_mz.py")
            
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
            dest_blob = f"output/{task_id}/final_texture.png"
            final_url = upload_to_gcs(output_path, dest_blob)
            
            # 4. Mettre à jour Firestore
            update_job_status(task_id, "completed", texture_url=final_url)
            
        # Acquitter le message
        message.ack()
        print(f"Message {message.message_id} acquitté avec succès.")
        
    except Exception as e:
        print(f"Erreur lors du traitement: {e}")
        try:
            data = json.loads(message.data.decode("utf-8"))
            if "task_id" in data:
                update_job_status(data["task_id"], "error", error=str(e))
        except Exception:
            pass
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
