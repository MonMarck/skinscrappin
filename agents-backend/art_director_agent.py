import os
import json
import logging
import vertexai
from vertexai.generative_models import GenerativeModel, GenerationConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ArtDirectorAgent")

class ArtDirectorAgent:
    """
    Agent Directeur Artistique
    Intercepte la requête textuelle simple de l'utilisateur et la traduit en une
    matrice de mots-clés ultra-précis (prompt engineering) pour le modèle de base,
    en sélectionnant le bon LoRA ou en appliquant une stratégie de fallback déterministe.
    """
    
    def __init__(self, project_id: str, location: str = "us-central1"):
        self.project_id = project_id
        self.location = location
        try:
            vertexai.init(project=project_id, location=location)
        except Exception as e:
            logger.warning(f"Vertex AI initialization failed (expected if no default credentials): {e}")
        
        # On utilise gemini-1.0-pro pour la rapidité d'exécution et le parsing JSON
        self.model = GenerativeModel("gemini-1.0-pro")
        
        # Définition stricte du schéma JSON de sortie
        self.response_schema = {
            "type": "OBJECT",
            "properties": {
                "selected_lora": {
                    "type": "STRING",
                    "nullable": True,
                    "description": "Le nom exact du LoRA sélectionné, ou null si aucun ne correspond parfaitement."
                },
                "positive_prompt": {
                    "type": "STRING",
                    "description": "Matrice de mots-clés techniques ultra-précis (textures, éclairage, palette, style). Pas de termes structurels."
                },
                "negative_prompt": {
                    "type": "STRING",
                    "description": "Mots-clés de ce qu'il ne faut pas générer."
                },
                "confidence_score": {
                    "type": "NUMBER",
                    "description": "Score de confiance (0.0 à 1.0) dans le mapping du style."
                }
            },
            "required": ["positive_prompt", "negative_prompt", "confidence_score"]
        }
        
        self.generation_config = GenerationConfig(
            response_mime_type="application/json",
            response_schema=self.response_schema,
            temperature=0.2  # Bas pour garantir le déterminisme
        )
        
        self.system_instruction = """Tu es un Directeur Artistique expert en texturing et rendu 3D.
Ton rôle est de traduire une demande simple en une matrice de mots-clés (prompt) pour un modèle de diffusion.

RÈGLES ABSOLUES :
1. GESTION DU LORA (FALLBACK STRATEGY) :
   - Tu vas recevoir une liste de LoRAs disponibles.
   - Si la demande correspond PARFAITEMENT à un LoRA de la liste, mets son nom dans `selected_lora`.
   - Si la demande NE CORRESPOND PAS à la liste, mets `selected_lora` à `null`. N'hallucine jamais un nom de LoRA.
   - Si `selected_lora` est `null`, tu dois compenser en générant un `positive_prompt` ultra-riche et détaillé correspondant au style demandé.

2. SÉPARATION STRUCTURE/APPARENCE :
   - Ne mentionne JAMAIS de termes liés à la géométrie de l'objet (ex: courbes aérodynamiques, aileron, roues, forme).
   - Limite-toi STRICTEMENT à : l'éclairage, la texture, la palette de couleurs, l'ambiance, les matériaux, les motifs de surface (decals/stickers).

3. FORMAT :
   - Retourne UNIQUEMENT un JSON valide respectant le schéma demandé.
"""

    def process_request(self, user_request: str, available_loras: list[str]) -> dict:
        """
        Traite la requête de l'utilisateur et retourne le JSON structuré.
        """
        logger.info(f"Processing request: '{user_request}' with available LoRAs: {available_loras}")
        
        prompt = f"""
{self.system_instruction}

Loras disponibles : {available_loras}

Requête utilisateur : "{user_request}"
"""
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=self.generation_config
            )
            result = json.loads(response.text)
            logger.info("Successfully generated structured artistic prompt.")
            return result
        except Exception as e:
            logger.error(f"Error during generation: {e}")
            # Fallback absolu de sécurité en cas de crash de l'API ou de parsing
            return {
                "selected_lora": None,
                "positive_prompt": "neutral lighting, base texture",
                "negative_prompt": "low quality, text",
                "confidence_score": 0.0
            }

if __name__ == "__main__":
    # Test d'intégration rapide
    agent = ArtDirectorAgent(project_id=os.getenv("GOOGLE_CLOUD_PROJECT", "skinmaker-prod-12345"))
    loras = ["neo_classique", "as_de_pique", "racing_90s"]
    
    print("
--- Test 1 : Match Parfait ---")
    res1 = agent.process_request("Je veux un skin style as de pique bien sombre", loras)
    print(json.dumps(res1, indent=2, ensure_ascii=False))
    
    print("
--- Test 2 : Fallback (Cyberpunk) ---")
    res2 = agent.process_request("Je veux un style Cyberpunk 2077 avec des néons roses", loras)
    print(json.dumps(res2, indent=2, ensure_ascii=False))
