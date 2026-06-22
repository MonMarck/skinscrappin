import os
import json
import time
import subprocess
import requests
from google.cloud import pubsub_v1
from google.cloud import storage
from google.cloud import firestore

# ==============================================================================
# 1. CONFIGURATION ET INITIALISATION DES CLIENTS GCP
# ==============================================================================
# Ces variables doivent être adaptées à votre environnement GCP
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "viralmalsale")
ENV = os.getenv("ENV", "prod")

# Le Worker écoute une souscription "Pull" dédiée (à créer via Terraform)
SUBSCRIPTION_ID = f"gpu-worker-pull-sub-{ENV}"
BUCKET_NAME = f"skinmaker-assets-{ENV}"

print("🔧 [WORKER GPU] Initialisation des clients GCP...")
subscriber = pubsub_v1.SubscriberClient()
subscription_path = subscriber.subscription_path(PROJECT_ID, SUBSCRIPTION_ID)

storage_client = storage.Client(project=PROJECT_ID)
bucket = storage_client.bucket(BUCKET_NAME)

db = firestore.Client(project=PROJECT_ID)

def download_image(url: str, save_path: str):
    """Télécharge l'image générée par l'IA depuis GCS ou le web."""
    print(f"📥 Téléchargement de l'image source : {url}")
    response = requests.get(url, stream=True)
    response.raise_for_status()
    with open(save_path, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

# ==============================================================================
# 2. FONCTION DE RAPPEL (CALLBACK) LORS DE LA RÉCEPTION D'UNE TÂCHE
# ==============================================================================
def process_task(message: pubsub_v1.subscriber.message.Message):
    """Callback déclenché automatiquement par Pub/Sub à chaque nouveau message."""
    print(f"\n🔔 [WORKER GPU] Ordre reçu ! ID du message : {message.message_id}")
    
    try:
        # Décoder le payload envoyé par Cloud Run
        payload = json.loads(message.data.decode("utf-8"))
        task_id = payload["task_id"]
        vehicle_id = payload["vehicle_id"]
        raw_ai_image_url = payload["raw_ai_image_url"]
        
        print(f"⚙️ Exécution de la tâche {task_id} pour le véhicule {vehicle_id}...")
        
        # Définition des chemins de travail locaux sur la Spot VM
        input_image_path = f"/tmp/{task_id}_raw.png"
        output_baked_image = f"/tmp/{task_id}_baked.png"
        blend_file = f"/assets/vehicles/{vehicle_id}/mesh_template.blend"
        blender_script = "/app/scripts/bake_texture_mz.py"
        
        # Étape A : Récupérer l'image 2D brute
        download_image(raw_ai_image_url, input_image_path)
        
        # Étape B : Lancer la magie Blender Headless avec notre script de rétroprojection
        print("🪄 Lancement du Baking 3D via Blender...")
        command = [
            "blender", "-b", blend_file,
            "-P", blender_script,
            "--", # Les arguments après '--' sont lus par bake_texture_mz.py
            "--input", input_image_path,
            "--output", output_baked_image
        ]
        
        # Subprocess bloque l'exécution jusqu'à ce que Blender termine son rendu
        subprocess.run(command, check=True, capture_output=True, text=True)
        
        # Étape C : Uploader le résultat final (.png cuit et sans coutures) vers GCS
        destination_blob_name = f"ready_for_client/{vehicle_id}_{task_id}_final_c.png"
        blob = bucket.blob(destination_blob_name)
        blob.upload_from_filename(output_baked_image)
        final_gcs_url = f"gs://{BUCKET_NAME}/{destination_blob_name}"
        
        print(f"☁️ Upload réussi vers Cloud Storage : {final_gcs_url}")
        
        # Étape D : Mise à jour de Firestore pour notifier Cloud Run et le WebGL
        db.collection("gpu_tasks").document(task_id).update({
            "status": "completed",
            "texture_url": final_gcs_url,
            "updated_at": firestore.SERVER_TIMESTAMP
        })
        print(f"✅ Tâche {task_id} validée. Le Frontend WebGL va se mettre à jour !")
        
        # Étape E : Nettoyage et acquittement
        os.remove(input_image_path)
        os.remove(output_baked_image)
        message.ack() # Dit à Pub/Sub de retirer le message de la file d'attente

    except Exception as e:
        print(f"❌ [ERREUR CRITIQUE] Échec de la tâche : {str(e)}")
        
        # Mise à jour de Firestore pour éviter un chargement infini côté client web
        if 'task_id' in locals():
            db.collection("gpu_tasks").document(task_id).update({
                "status": "error",
                "error_message": str(e),
                "updated_at": firestore.SERVER_TIMESTAMP
            })
            
        # On acquitte tout de même le message pour éviter une "Poison Pill"
        # (un message qui ferait planter Blender en boucle infinie)
        message.ack()

# ==============================================================================
# 3. BOUCLE D'ÉCOUTE PRINCIPALE
# ==============================================================================
def main():
    print(f"🚀 [WORKER GPU] En écoute sur la file d'attente : {subscription_path}...")
    
    # Ouverture du flux asynchrone "Pull" avec Pub/Sub
    streaming_pull_future = subscriber.subscribe(subscription_path, callback=process_task)
    
    # Maintient le thread actif pour écouter indéfiniment
    with subscriber:
        try:
            streaming_pull_future.result()
        except KeyboardInterrupt:
            streaming_pull_future.cancel()
            print("🛑 [WORKER GPU] Arrêt manuel détecté.")

if __name__ == "__main__":
    main()
