import os
import json
import logging
import asyncio
import time
from tenacity import retry, wait_exponential, stop_after_attempt

# On importe l'Agent Directeur Artistique que l'on vient de créer
from art_director_agent import ArtDirectorAgent

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ProductManagerAgent")

class ProductManagerAgent:
    """
    Agent Chef de Produit (Superviseur / Routeur Asynchrone)
    Orchestre la préparation des données de rendu. Parallélise la récupération des
    fichiers structurels (UV) et l'appel LLM pour le style.
    """
    
    def __init__(self, project_id: str):
        self.project_id = project_id
        # On initialise le sous-agent
        self.art_director = ArtDirectorAgent(project_id=self.project_id)
        
        # Base de données locale/déterministe des modèles de voiture (mock)
        self.car_registry = {
            "car01": {
                "name": "Mustang GT",
                "uv_map_path": "gs://skinmaker-assets/uv_maps/car01_base.png",
                "controlnet_geometry": "gs://skinmaker-assets/models/car01_depth.pth"
            },
            "car02": {
                "name": "VW Golf",
                "uv_map_path": "gs://skinmaker-assets/uv_maps/car02_base.png",
                "controlnet_geometry": "gs://skinmaker-assets/models/car02_depth.pth"
            }
        }
        
        self.available_loras = ["neo_classique", "as_de_pique", "racing_90s"]

    async def _fetch_structural_data(self, car_model_id: str) -> dict:
        """
        Tâche I/O : Récupère les chemins des fichiers UV/ControlNet de manière déterministe.
        Simule une latence réseau (téléchargement ou requête DB).
        """
        logger.info(f"Début de la recherche des données structurelles pour {car_model_id}...")
        await asyncio.sleep(2.0) # Simulation de latence I/O (ex: Cloud Storage)
        
        if car_model_id not in self.car_registry:
            logger.error(f"Modèle de voiture inconnu: {car_model_id}. Utilisation du fallback générique.")
            return {
                "uv_map_path": "gs://skinmaker-assets/uv_maps/generic_fallback.png",
                "controlnet_geometry": None
            }
            
        logger.info(f"Données structurelles trouvées pour {car_model_id}.")
        return self.car_registry[car_model_id]

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        reraise=True
    )
    async def _call_art_director_with_retry(self, user_request: str) -> dict:
        """
        Tâche Compute : Appelle l'API LLM via l'ArtDirectorAgent avec logique de Retry.
        L'appel étant synchrone dans le SDK actuel, on l'isole dans un thread pour ne pas bloquer l'event loop.
        """
        logger.info(f"Appel de l'Art Director pour le style : '{user_request}'")
        # Exécution de la fonction synchrone dans un thread séparé
        result = await asyncio.to_thread(
            self.art_director.process_request, 
            user_request, 
            self.available_loras
        )
        return result

    async def compile_render_payload(self, car_model_id: str, user_request: str) -> dict:
        """
        Assemble le "paquet de données blindé" final en exécutant les tâches en parallèle.
        """
        start_time = time.time()
        logger.info("=== Début de l'orchestration asynchrone ===")
        
        try:
            # asyncio.gather lance les deux processus EN MÊME TEMPS
            structural_data, artistic_data = await asyncio.gather(
                self._fetch_structural_data(car_model_id),
                self._call_art_director_with_retry(user_request)
            )
        except Exception as e:
            logger.error(f"Échec critique de l'orchestration après retries: {e}")
            # Fast fail final : Fallback de sécurité ultime
            structural_data = self.car_registry.get(car_model_id, {"uv_map_path": "fallback.png"})
            artistic_data = {
                "selected_lora": None,
                "positive_prompt": "neutral base texture",
                "negative_prompt": "glitch",
                "confidence_score": 0.0
            }

        payload = {
            "routing": {
                "car_model": car_model_id,
                "structure": structural_data,
            },
            "generation": artistic_data,
            "status": "READY_FOR_GPU"
        }
        
        elapsed = time.time() - start_time
        logger.info(f"=== Orchestration terminée en {elapsed:.2f} secondes ===")
        return payload

async def main():
    # On utilise l'ID de projet fourni par l'utilisateur via la capture d'écran !
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "ingo-scan-3d")
    agent = ProductManagerAgent(project_id=project_id)
    
    print("\n--- Test Orchestration Asynchrone ---")
    # L'appel asynchrone va "cacher" les 2 secondes d'attente I/O derrière l'appel Vertex AI
    payload = await agent.compile_render_payload(
        car_model_id="car01",
        user_request="Je veux un style as de pique bien sombre"
    )
    print("\n[PAYLOAD FINAL PRÊT POUR GPU]")
    print(json.dumps(payload, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
