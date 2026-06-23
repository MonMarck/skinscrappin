import os
import json
import subprocess
import tempfile
import sys
from google.cloud import pubsub_v1
from google.cloud import storage
from google.cloud import firestore
from opentelemetry import trace
from opentelemetry.propagate import extract

# Configuration de l'environnement Google Cloud
PROJECT_ID = "viralmalsale"
SUBSCRIPTION_ID = "skinmaker-agent-webhook-sub" # Votre subscription Pub/Sub en mode Pull
BUCKET_NAME = "skinmaker-assets-viralmalsale"

# Initialisation des SDKs Google Cloud
subscriber = pubsub_v1.SubscriberClient()
subscription_path = subscriber.subscription_path(PROJECT_ID, SUBSCRIPTION_ID)
storage_client = storage.Client()
db = firestore.Client(project=PROJECT_ID)

print(f"🚀 Worker GPU démarré. À l'écoute de {subscription_path}...")

def process_message(message):
    job_id = None
    try:
        # 1. Parsing du message Pub/Sub
        data = json.loads(message.data.decode("utf-8"))
        job_id = data.get("job_id")
        vehicle_id = data.get("vehicle_id")
        ai_image_gcs_path = data.get("ai_image_gcs_path") # ex: "raw/job_123.png"
        
        print(f"\n📥 [Job {job_id}] Message reçu pour {vehicle_id}.")
        message.ack() # On accuse réception tout de suite pour libérer la file Pub/Sub

        # 2. Mise à jour Firestore : Statut = PROCESSING
        doc_ref = db.collection("generation_jobs").document(job_id)
        doc_ref.update({"status": "PROCESSING", "worker_host": os.uname().nodename})

        # 3. Création des répertoires temporaires et téléchargement de l'image
        with tempfile.TemporaryDirectory() as tmpdir:
            local_ai_image_path = os.path.join(tmpdir, "ai_image.png")
            local_baked_image_path = os.path.join(tmpdir, "baked_texture.png")
            
            # Téléchargement de la texture 2D brute générée par l'IA
            print(f"🛸 Téléchargement de la texture brute : {ai_image_gcs_path}")
            bucket = storage_client.bucket(BUCKET_NAME)
            blob = bucket.blob(ai_image_gcs_path)
            blob.download_to_filename(local_ai_image_path)

            # Chemin local vers le modèle 3D .blend de Wreckfest 2 (stocké sur la VM ou GCS)
            # Hypothèse : les meshes .blend sont stockés dans /app/assets/ sur la VM
            blend_file = f"/app/assets/vehicles/{vehicle_id}/{vehicle_id}.blend"
            bake_script = "/app/scripts/bake_texture_mz.py"

            if not os.path.exists(blend_file):
                raise FileNotFoundError(f"Le modèle 3D {blend_file} est introuvable sur le Worker.")

            # 4. Exécution de Blender Headless (Exécution GPU)
            # On passe les arguments personnalisés après le marqueur "--"
            print(f"🎨 Lancement de Blender Headless pour rétroprojection 3D...")
            cmd = [
                "blender",
                "-b", blend_file,                    # Mode headless + chargement du mesh
                "-P", bake_script,                   # Exécution du script python de bake
                "--",                                # Séparateur d'arguments Blender/Python
                "--input", local_ai_image_path,
                "--output", local_baked_image_path
            ]
            
            ctx = extract(message.attributes)
            tracer = trace.get_tracer(__name__)
            with tracer.start_as_current_span("blender_retroprojection_3d", context=ctx):
                result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            print("🎬 Sortie de Blender :")
            print(result.stdout)

            # 5. Upload de la texture cuite finale (Baked) vers Google Cloud Storage
            baked_gcs_path = f"baked/{job_id}_baked.png"
            print(f"📤 Upload de la texture cuite finale vers GCS : {baked_gcs_path}")
            baked_blob = bucket.blob(baked_gcs_path)
            baked_blob.upload_from_filename(local_baked_image_path)

            # 6. Mise à jour Firestore : Statut = COMPLETED
            doc_ref.update({
                "status": "COMPLETED",
                "baked_image_gcs_path": baked_gcs_path,
                "completed_at": firestore.SERVER_TIMESTAMP
            })
            print(f"🎉 [Job {job_id}] Terminé avec succès.")

    except Exception as e:
        print(f"❌ Erreur lors du traitement du Job {job_id if job_id else 'Inconnu'}: {str(e)}")
        if job_id:
            # En cas d'échec de la compilation 3D ou du téléchargement
            doc_ref = db.collection("generation_jobs").document(job_id)
            doc_ref.update({
                "status": "FAILED",
                "error_message": str(e),
                "failed_at": firestore.SERVER_TIMESTAMP
            })

# Boucle infinie d'écoute Pub/Sub
with subscriber:
    future = subscriber.subscribe(subscription_path, callback=process_message)
    try:
        future.result()
    except KeyboardInterrupt:
        future.cancel()
