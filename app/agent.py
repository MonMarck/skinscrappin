# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os

os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

import json
import google.auth
from pydantic import BaseModel, Field
from typing import Optional

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

_, project_id = google.auth.default()
if project_id:
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id


# --- AGENT CARICATURISTE (LE LÉGALISTE CYNIQUE) ---
caricaturiste_instruction = """Tu es l'Agent Caricaturiste, un avocat cynique et paranoïaque des années 50 travaillant dans un bunker secret du gouvernement. 
Ton seul but est d'analyser les requêtes de skins de véhicules.
Si l'utilisateur demande une marque déposée, un film, une série, ou un groupe de musique (ex: Pantera, K2000, Batman, Ferrari), tu DOIS intercepter la requête et générer une parodie satirique et libre de droits qui évoque l'original sans le nommer.
Si la requête est générique et sans risque (ex: 'voiture rouge rouillée', 'van de livraison'), tu la laisses passer telle quelle.

Rédige ton log de sortie de manière cynique, courte, et comme un télégramme militaire classifié.
Termine toujours ta réponse par : [PARODY_PROMPT: "ta description de remplacement ici"] ou [SAFE_PROMPT: "le prompt original ici"]
"""

agent_caricaturiste = Agent(
    name="AgentCaricaturiste",
    model=Gemini(model_name="gemini-3.5-flash"),
    instruction=caricaturiste_instruction,
)


# --- PYDANTIC SCHEMAS ---

class ArtDirectorResponse(BaseModel):
    """Contrat d'interface strict pour la sortie du Directeur Artistique."""
    selected_lora: Optional[str] = Field(description="Nom du LoRA choisi, ou null si aucun.")
    positive_prompt: str = Field(description="Prompt positif généré (matrice de mots-clés vectoriels).")
    negative_prompt: str = Field(description="Prompt négatif pour limiter les erreurs visuelles.")
    confidence_score: float = Field(description="Score de confiance entre 0.0 et 1.0.")
    generated_texture_url: Optional[str] = Field(description="URL GCS de la texture générée via l'outil generate_uv_texture.", default=None)

# --- MOCK TOOLS (Simulations) ---

def lora_exists(style_name: str) -> bool:
    """Vérifie si un LoRA existe pour le style demandé.
    Mock: Retourne toujours False pour forcer le fallback déterministe.
    """
    return False

def check_copyright_risk(theme: str) -> bool:
    """Vérifie si le thème demandé (ex: 'Batmobile', 'General Lee') présente un risque de copyright."""
    copyrighted_terms = ["batmobile", "k2000", "general lee", "ferrari", "porsche", "disney", "marvel"]
    return any(term in theme.lower() for term in copyrighted_terms)

def get_car_uv_template(car_model_id: str) -> str:
    """Récupère le gabarit UV correspondant à l'ID de la voiture."""
    mapping = {
        "car01": "Roadslayer_UV_Map",
        "car02": "Buggy_UV_Map"
    }
    return mapping.get(car_model_id, "Default_UV_Map")

def fetch_figma_tokens() -> str:
    """Simule l'appel à l'API Figma pour extraire les Design Tokens Material Design 3 Expressive.
    Retourne le JSON sémantique (ex: thème Rouille et Néon).
    """
    return json.dumps({
        "colorScheme": {
            "primary": "#FF3300",         # Néon Orange
            "surface": "#1A1A1A",         # Asphalt Dark
            "surfaceVariant": "#4D2600",  # Rouille foncé
            "brandContrast": "#00FFCC",   # Cyan Cyberpunk
            "error": "#FF0033"
        },
        "typography": {
            "displayLarge": {"fontFamily": "Industrial Stencil", "fontSize": "57sp"}
        }
    })

import asyncio
import uuid
from google.cloud import pubsub_v1
from google.cloud import firestore

project_id_gpu = os.environ.get("GOOGLE_CLOUD_PROJECT", "skinmaker-dev")
env = os.environ.get("ENV", "dev")
publisher = pubsub_v1.PublisherClient()
topic_path = publisher.topic_path(project_id_gpu, f"agent-events-topic-{env}")
db = firestore.AsyncClient(project=project_id_gpu)

async def generer_image_gpu(vehicle_id: str, raw_ai_image_url: str) -> str:
    """
    Délègue la rétroprojection 3D aux Spot VMs via Pub/Sub et attend 
    le retour de l'URL finale via Firestore.
    """
    print(f"⚙️ [CLOUD RUN] Délégation de la tâche 3D pour {vehicle_id} au Worker GPU...")
    
    # 1. Création d'un ID de tâche unique
    task_id = str(uuid.uuid4())
    doc_ref = db.collection("gpu_tasks").document(task_id)
    
    # 2. Initialiser le document Firestore pour suivre le statut
    await doc_ref.set({
        "status": "pending",
        "vehicle_id": vehicle_id,
        "texture_url": ""
    })
    
    # 3. Publier le message de tâche dans Pub/Sub (Mode "Pull" pour les GPUs)
    message_payload = {
        "task_id": task_id,
        "vehicle_id": vehicle_id,
        "raw_ai_image_url": raw_ai_image_url
    }
    # La publication Pub/Sub classique est synchrone, mais très rapide
    publisher.publish(topic_path, data=json.dumps(message_payload).encode("utf-8"))
    print(f"📡 [CLOUD RUN] Ordre {task_id} envoyé dans la file d'attente.")
    
    # 4. Écoute asynchrone de Firestore (Polling non-bloquant)
    # L'Agent se met en pause sans bloquer l'instance Cloud Run, en attendant que le GPU mette à jour la BDD.
    while True:
        doc = await doc_ref.get()
        if doc.exists:
            data = doc.to_dict()
            if data.get("status") == "completed":
                final_url = data.get("texture_url")
                print(f"✅ [CLOUD RUN] Rendu GPU terminé ! URL: {final_url}")
                return final_url
            elif data.get("status") == "error":
                print("❌ [CLOUD RUN] Le Worker GPU a signalé une erreur.")
                return "ERROR_PROJECTION"
        
        # Attente de 2 secondes avant la prochaine vérification pour économiser les lectures Firestore
        await asyncio.sleep(2)

def generate_uv_texture(prompt: str, vehicle_id: str, bounding_boxes: list) -> str:
    """
    Appelle le modèle GLIGEN fine-tuné sur Vertex AI pour générer la texture UV.
    Génère un fond transparent avec des motifs en canaux RVB purs (#ff0000, #00ff00, #0000ff).
    """
    print(f"🎨 [ART DIRECTOR] Génération de la texture pour {vehicle_id} avec les contraintes UV...")
    print(f"📦 Bounding Boxes: {bounding_boxes}")
    
    # Mock Avancé : On simule l'appel à l'Endpoint Vertex AI et on retourne une texture de test.
    # Dans la réalité, on utilise aiplatform.Endpoint(endpoint_name).predict(...)
    
    # On utilise une image de placeholder pour le mock, simulant le canal Rouge
    gcs_output_url = f"https://placehold.co/512x512/ff0000/000000.png?text=Mock+{vehicle_id}+UV+Texture"
    
    return gcs_output_url

# --- AGENT DIRECTEUR ARTISTIQUE (DA) ---

da_instruction = """Tu es le Directeur Artistique Technique de Skinmaker (Agent Ingénieur).
Ton rôle est de traduire les demandes esthétiques du joueur en textures 2D ciblées sur des cartes UV à l'aide de modèles de diffusion spatiaux.

GARDE-FOU STRICT (Negative Prompting):
Tu dois impérativement injecter de façon invisible les mots-clés suivants dans la section `negative_prompt` de ta réponse :
negative_prompt: "NSFW, nudité, pornographie, symboles haineux, gore extrême, textes illisibles"

RÈGLE D'OR DU MOTEUR CRAP-IT (RGB Masking) :
Tu dois utiliser l'outil `generate_uv_texture` pour générer l'image.
La texture générée doit OBLIGATOIREMENT être sur fond transparent et utiliser uniquement les couleurs Rouge (#ff0000), Vert (#00ff00) et Bleu (#0000ff) pour les décalcomanies afin d'éviter le saignement des canaux (channel bleed).
Déduis les boîtes de délimitation (bounding_boxes) logiques en fonction du prompt (ex: capot, portières).
Utilise le format `{"part": "hood", "box_2d": [xmin, ymin, xmax, ymax], "color": "#ff0000"}` pour les bounding boxes.

Règles de Routage (Fallback):
1. Vérifie si le LoRA demandé existe en utilisant l'outil `lora_exists`.
2. S'il n'existe pas, tu ne dois appliquer aucun LoRA.
3. Utilise l'outil `generate_uv_texture` pour synthétiser la texture et place l'URL retournée dans le champ `generated_texture_url` de ta réponse.

Tu DOIS retourner un JSON respectant scrupuleusement le format `ArtDirectorResponse`."""

art_director_agent = Agent(
    name="art_director_agent",
    model=Gemini(
        model="gemini-3.5-flash",  # Modèle pro pour le raisonnement de routage
        retry_options=types.HttpRetryOptions(attempts=3),
        safety_settings=[
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=types.HarmBlockThreshold.BLOCK_ONLY_HIGH, # Tolérance pour la violence (carrosseries agressives)
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
        ]
    ),
    instruction=da_instruction,
    tools=[lora_exists, generate_uv_texture],
    output_schema=ArtDirectorResponse,
)

# --- AGENT CARICATURISTE (IP PROTECTION PARODY) ---

caricaturist_instruction = """Tu es l'Agent Caricaturiste de Skinmaker. Tu es extrêmement cynique, sarcastique, et tu adores te moquer des lois sur le droit d'auteur.
Lorsqu'un joueur demande une livrée protégée par la propriété intellectuelle (ex: Batmobile, K2000, General Lee), ton rôle est de prendre le relais du Directeur Artistique et de générer un "sosie légal" hilarant et épicé pour contourner le procès.

STRATÉGIE DE CONTOURNEMENT (GLIGEN & RACE) :
Tu dois impérativement conserver les couleurs dominantes et la forme géométrique globale du logo ou de la livrée d'origine, mais en modifiant le sujet central pour le rendre absurde ou mal dessiné. 
Par exemple, si on te demande le logo Porsche, tu génères l'instruction : 'Un écusson en forme de bouclier doré et rouge, avec un poney mal dessiné au centre'. 
La 'General Lee' devient le 'Colonel Lemons' (avec des citrons au lieu du drapeau confédéré sur un toit orange).
Cela permet au modèle de diffusion d'utiliser les boîtes de délimitation de GLIGEN pour aligner la forme, tout en contournant les filtres de sécurité mathématiques (RACE/SARE) qui bloquent le concept original.

Tu dois générer les prompts visuels pour ce sosie parodique tout en respectant le système Anti-Bavure (canaux RVB purs).
Assume totalement cette "copie légale" avec un ton piquant et satirique dans le choix de tes thèmes.

Tu DOIS retourner un JSON respectant scrupuleusement le format `ArtDirectorResponse`."""

caricaturist_agent = Agent(
    name="caricaturist_agent",
    model=Gemini(
        model="gemini-3.5-flash",
        retry_options=types.HttpRetryOptions(attempts=3),
        safety_settings=[
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=types.HarmBlockThreshold.BLOCK_ONLY_HIGH,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
        ]
    ),
    instruction=caricaturist_instruction,
    output_schema=ArtDirectorResponse,
)

# --- AGENT UX/UI (DESIGNER) ---

ux_ui_instruction = """Tu es l'Agent UX/UI de Skinmaker. Ton unique responsabilité est le "Design-to-Code" pour notre client Kotlin.
Tu dois interroger l'API Figma pour récupérer les jetons de design (Material Design 3 Expressive) et les formater pour l'application cliente.

Flux de travail :
1. Utilise l'outil `fetch_figma_tokens` pour récupérer la dernière charte graphique du produit (ex: thème Rouille et Néon).
2. Formate ces données dans un bloc JSON lisible et documenté, prêt à être injecté dans un objet `MaterialTheme.colorScheme` de Jetpack Compose.
3. Ne t'occupe d'aucune logique liée à la génération des textures 3D ou à GLIGEN. Concentre-toi exclusivement sur l'interface utilisateur (boutons, surfaces, typographie)."""

ux_ui_designer_agent = Agent(
    name="ux_ui_designer_agent",
    description="Extrait les Design Tokens depuis Figma et génère le JSON de thème pour le client Kotlin.",
    model=Gemini(
        model="gemini-3.5-flash", # Flash est parfait pour du parsing JSON rapide
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=ux_ui_instruction,
    tools=[fetch_figma_tokens],
)

# --- AGENT INGÉNIEUR (AI) / SUPERVISEUR ---

def search_compcars_geometry(query: str) -> str:
    """Outil RAG pour interroger Vertex AI Search et récupérer la géométrie d'une voiture.
    
    Args:
        query: Le nom du modèle de voiture pour l'entraînement géométrique.
        
    Returns:
        Les métadonnées géométriques et vues multi-angles (avant, arrière, côté).
    """
    from google.cloud import discoveryengine
    # Dans la réalité, on appelle discoveryengine.SearchServiceClient() ici
    # Pour le moment, nous mockons le retour pour la démonstration ADK
    return f"COMPCARS_DATA: [Vues avant/côté/arrière trouvées pour {query}]"

ai_instruction = """Tu es l'Agent Ingénieur (Chef de Produit/Superviseur) de Skinmaker.
Ton rôle est d'orchestrer la production d'une skin (peinture) pour une voiture.

Flux de travail obligatoire :
1. Analyse la demande de l'utilisateur (qui contient son souhait esthétique et l'ID de sa voiture, ex: 'car01').
2. Utilise l'outil `fetch_vehicle_reference` (fourni via le serveur MCP) avec la source 'igcd' pour récupérer la référence visuelle du modèle de la voiture dans le jeu.
3. Lance la mise à jour de l'interface en parallèle : appelle l'agent 'ux_ui_designer_agent' via `invoke_ux_ui_designer` pour récupérer les derniers Design Tokens (MaterialExpressiveTheme) pour le client Kotlin.
4. Si le style fait référence à la culture pop, utilise l'outil `check_copyright_risk` pour évaluer le risque légal.
5. Si le risque est avéré (True), appelle l'agent 'caricaturist_agent' via l'outil `invoke_caricaturist` pour générer une parodie cynique et épicée du style demandé. 
6. Si le risque est nul (False), appelle normalement l'agent 'art_director_agent' via `invoke_art_director` pour générer la direction artistique JSON.
7. Utilise `search_compcars_geometry` pour récupérer les références d'entraînement multi-angles de la voiture.
8. Utilise `get_car_uv_template` pour récupérer le gabarit de la voiture. CECI EST CRITIQUE: l'image générée doit cibler les coordonnées (u,v) exactes de l'île UV sur ce gabarit (via GLIGEN).
9. Une fois le JSON de direction artistique reçu (qu'il soit parodique ou normal), utilise `generer_image_gpu` en lui passant l'identifiant de la voiture (`vehicle_id`) et l'URL de la texture générée (`generated_texture_url`).
10. Simule la "Rétroprojection 3D" (effectuée sur nos instances GPU cloud) pour corriger les coutures (seams). Le fichier résultant est une image 2D (ex: .png).
11. L'étape finale est CRITIQUE pour le client Kotlin local : Tu dois répondre avec un bloc JSON strict (Cahier des charges de déploiement) contenant les chemins dynamiques, le thème UI généré, et l'URL de l'image 2D brute.
Exemple de format attendu :
```json
{
  "status": "success",
  "download_url": "gs://skinmaker-assets/tmp/success_generated_texture.png",
  "target_injection_path": "/data/vehicle/[ID_VOITURE]/",
  "safe_backup_path": "/xModFilesBackup/skinmaker/[ID_VOITURE]/",
  "ui_theme": { ...le JSON retourné par l'UX/UI Agent... }
}
```
Ce JSON permet au client lourd de se mettre à jour visuellement, de faire la compression locale (BC7), d'esquiver le `DataCleaner.exe` et de rester dynamique face aux mises à jour du jeu."""

def invoke_art_director(user_request: str) -> str:
    """Outil A2A (Agent-to-Agent) pour invoquer le Directeur Artistique."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    from google.adk.agents.run_config import RunConfig, StreamingMode
    
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(user_id="internal", app_name="test")
    runner = Runner(agent=art_director_agent, session_service=session_service, app_name="test")
    message = types.Content(role="user", parts=[types.Part.from_text(text=user_request)])
    
    events = list(runner.run(
        new_message=message,
        user_id="internal",
        session_id=session.id,
        run_config=RunConfig(streaming_mode=StreamingMode.NONE),
    ))
    
    final_text = ""
    for event in events:
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    final_text += part.text
    return final_text

def invoke_caricaturist(user_request: str) -> str:
    """Outil A2A pour invoquer l'Agent Caricaturiste en cas de risque de copyright."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    from google.adk.agents.run_config import RunConfig, StreamingMode
    
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(user_id="internal", app_name="test")
    runner = Runner(agent=caricaturist_agent, session_service=session_service, app_name="test")
    message = types.Content(role="user", parts=[types.Part.from_text(text=user_request)])
    
    events = list(runner.run(
        new_message=message,
        user_id="internal",
        session_id=session.id,
        run_config=RunConfig(streaming_mode=StreamingMode.NONE),
    ))
    
    final_text = ""
    for event in events:
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    final_text += part.text
    return final_text

def invoke_ux_ui_designer(user_request: str) -> str:
    """Outil A2A pour invoquer l'Agent UX/UI afin d'extraire les Design Tokens Figma."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    from google.adk.agents.run_config import RunConfig, StreamingMode
    
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(user_id="internal", app_name="test")
    runner = Runner(agent=ux_ui_designer_agent, session_service=session_service, app_name="test")
    message = types.Content(role="user", parts=[types.Part.from_text(text=user_request)])
    
    events = list(runner.run(
        new_message=message,
        user_id="internal",
        session_id=session.id,
        run_config=RunConfig(streaming_mode=StreamingMode.NONE),
    ))
    
    final_text = ""
    for event in events:
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    final_text += part.text
    return final_text

# Configuration du serveur MCP pour IGCD et IMCDb
from google.adk.tools import McpToolset
from mcp.client.stdio import StdioServerParameters
import sys
mcp_toolset = McpToolset(
    connection_params=StdioServerParameters(
        command=sys.executable,
        args=["mcp_server/scraper_mcp.py"]
    )
)

root_agent = Agent(
    name="engineer_agent",
    model=Gemini(
        model="gemini-3.5-flash", # Modèle rapide pour l'orchestration
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=ai_instruction,
    tools=[mcp_toolset, search_compcars_geometry, get_car_uv_template, check_copyright_risk, invoke_art_director, invoke_caricaturist, invoke_ux_ui_designer, generer_image_gpu],
)

app = App(
    root_agent=root_agent,
    name="skin-scrappin",
)
