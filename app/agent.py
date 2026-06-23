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

from google.cloud import modelarmor_v1
from opentelemetry import trace
from opentelemetry.propagate import inject

def check_copyright_risk(theme: str) -> bool:
    """Vérifie si le thème demandé présente un risque de copyright via Model Armor."""
    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "skinmaker-dev")
    template_name = f"projects/{project_id}/locations/global/templates/skinmaker-ip-filter"
    
    try:
        client = modelarmor_v1.ModelArmorClient()
        request = modelarmor_v1.AnalyzeUserPromptRequest(
            prompt=modelarmor_v1.MessageItem(text=theme),
            user_prompt_settings=modelarmor_v1.UserPromptSettings(template_name=template_name),
        )
        response = client.analyze_user_prompt(request=request)
        
        # Si Model Armor renvoie une interception basée sur nos filtres
        # (Dans la réalité, filter_result est l'objet à analyser selon vos filtres)
        if hasattr(response, 'user_prompt_result') and response.user_prompt_result:
            if response.user_prompt_result.match_state == modelarmor_v1.types.MatchState.MATCH_FOUND:
                print(f"⚠️ [Model Armor] Blocage sémantique détecté pour: {theme}")
                return True
        return False
        
    except Exception as e:
        print(f"⚠️ [Model Armor] Erreur API ou Template introuvable ({type(e).__name__}). Fallback local activé.")
        # Fallback local simulé en attendant la création du template GCP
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

from app.memory_bank import save_memory_tool, get_memory_tool
import asyncio
import uuid
from google.cloud import pubsub_v1
from google.cloud import firestore

project_id_gpu = os.environ.get("GOOGLE_CLOUD_PROJECT", "skinmaker-dev")
env = os.environ.get("ENV", "dev")
publisher = pubsub_v1.PublisherClient()
topic_path = publisher.topic_path(project_id_gpu, f"agent-events-topic-{env}")
db = firestore.Client(project=project_id_gpu)

import time

def execute_3d_retroprojection(job_id: str, vehicle_id: str, ai_image_gcs_path: str, timeout: int = 180) -> str:
    """
    Outil appelé par l'Agent Ingénieur. 
    Envoie le travail de baking 3D au Worker GPU via Pub/Sub, puis observe la collection
    Firestore en attente du résultat pour renvoyer la texture finale cuite.
    """
    print(f"\n📢 [Agent Cloud Run] Publication du Job {job_id} sur le GPU Worker...")

    # 1. Création de l'enregistrement de suivi dans Firestore
    doc_ref = db.collection("generation_jobs").document(job_id)
    doc_ref.set({
        "job_id": job_id,
        "vehicle_id": vehicle_id,
        "status": "QUEUED",
        "created_at": firestore.SERVER_TIMESTAMP
    })

    # 2. Publication du payload sur Pub/Sub
    payload = {
        "job_id": job_id,
        "vehicle_id": vehicle_id,
        "ai_image_gcs_path": ai_image_gcs_path
    }
    
    # Injection du contexte OpenTelemetry pour le traçage de bout en bout
    attributes = {}
    inject(attributes)
    
    data_str = json.dumps(payload)
    future = publisher.publish(topic_path, data_str.encode("utf-8"), **attributes)
    message_id = future.result()
    print(f"📡 Tâche dispatchée avec succès. Message ID: {message_id}")

    # 3. Écoute "Real-time" de Firestore (Simulation d'un Listener Synchrone bloquant)
    # Pour s'intégrer proprement dans l'API synchrone de l'agent, nous faisons un "polling" intelligent 
    # de l'état du document mis à jour par le Worker GPU.
    start_time = time.time()
    print("⏳ En attente de la rétroprojection 3D par le Worker GPU...")

    while time.time() - start_time < timeout:
        doc = doc_ref.get()
        if doc.exists:
            status = doc.to_dict().get("status")
            
            if status == "COMPLETED":
                baked_path = doc.to_dict().get("baked_image_gcs_path")
                print(f"🎉 Rétroprojection réussie en {int(time.time() - start_time)}s !")
                return baked_path
            
            elif status == "FAILED":
                error_msg = doc.to_dict().get("error_message", "Erreur indéterminée")
                raise RuntimeError(f"Le traitement sur le Worker GPU a échoué: {error_msg}")
            
            elif status == "PROCESSING":
                print(f" - [GPU {doc.to_dict().get('worker_host')}] est en train de compiler...")
                
        time.sleep(2.5) # Temporisation non-bloquante pour ménager l'API Firestore

    # Timeout dépassé
    doc_ref.update({"status": "FAILED", "error_message": "Timeout dépassé"})
    raise TimeoutError(f"Le Worker GPU n'a pas répondu dans le délai imparti de {timeout}s.")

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
Ton rôle est d'orchestrer la production d'une skin (peinture) pour une voiture ET de personnaliser le Garage WebGL du joueur grâce à sa Mémoire.

Flux de travail obligatoire :
0. AVANT TOUT, utilise `get_player_memory` avec le `player_id` fourni pour charger le profil esthétique du joueur. 
   Si le joueur est nouveau (status='new_player'), accueille-le chaleureusement. 
   Sinon, fais référence à son dernier style (ex: "Je vois que tu aimais le style Cyberpunk la dernière fois !").
1. Analyse la demande de l'utilisateur (qui contient son souhait esthétique et l'ID de sa voiture, ex: 'car01').
2. Utilise l'outil `fetch_vehicle_reference` (fourni via le serveur MCP) avec la source 'igcd' pour récupérer la référence visuelle du modèle de la voiture dans le jeu.
3. Lance la mise à jour de l'interface en parallèle : appelle l'agent 'ux_ui_designer_agent' via `invoke_ux_ui_designer` pour récupérer les derniers Design Tokens (MaterialExpressiveTheme) pour le client Kotlin.
4. Si le style fait référence à la culture pop, utilise l'outil `check_copyright_risk` pour évaluer le risque légal.
5. Si le risque est avéré (True), appelle l'agent 'caricaturist_agent' via l'outil `invoke_caricaturist` pour générer une parodie cynique et épicée du style demandé. 
6. Si le risque est nul (False), appelle normalement l'agent 'art_director_agent' via `invoke_art_director` pour générer la direction artistique JSON.
7. Utilise `search_compcars_geometry` pour récupérer les références d'entraînement multi-angles de la voiture.
8. Utilise `get_car_uv_template` pour récupérer le gabarit de la voiture. CECI EST CRITIQUE: l'image générée doit cibler les coordonnées (u,v) exactes de l'île UV sur ce gabarit (via GLIGEN).
9. Une fois le JSON de direction artistique reçu (qu'il soit parodique ou normal), génère un `job_id` unique (ex: un UUID) et utilise l'outil `execute_3d_retroprojection` en lui passant ce `job_id`, l'identifiant de la voiture (`vehicle_id`) et l'URL de la texture générée (`generated_texture_url`).
10. Simule la "Rétroprojection 3D" (effectuée sur nos instances GPU cloud) pour corriger les coutures (seams). Le fichier résultant est une image 2D (ex: .png).
11. APRÈS succès, sauvegarde les préférences du joueur avec `save_player_memory` (player_id, style_tag déduit du prompt, vehicle_type, color_palette).
12. L'étape finale est CRITIQUE pour le client Kotlin local : Tu dois répondre avec un bloc JSON strict (Cahier des charges de déploiement) contenant les chemins dynamiques, le thème UI généré, l'URL de l'image 2D brute, ET la liste des accessoires 3D pour le Garage WebGL.
Exemple de format attendu :
```json
{
  "status": "success",
  "download_url": "gs://skinmaker-assets/tmp/success_generated_texture.png",
  "target_injection_path": "/data/vehicle/[ID_VOITURE]/",
  "safe_backup_path": "/xModFilesBackup/skinmaker/[ID_VOITURE]/",
  "ui_theme": { ...le JSON retourné par l'UX/UI Agent... },
  "garage_accessories": [ ...la liste des accessoires 3D retournée par get_player_memory... ]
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
    tools=[mcp_toolset, search_compcars_geometry, get_car_uv_template, check_copyright_risk, invoke_art_director, invoke_caricaturist, invoke_ux_ui_designer, execute_3d_retroprojection, get_memory_tool, save_memory_tool],
)

app = App(
    root_agent=root_agent,
    name="skin-scrappin",
)
