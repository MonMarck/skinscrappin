"""
memory_bank.py — Module de la "Mémoire du Garage"
Permet à l'Agent Superviseur de sauvegarder et récupérer
les préférences esthétiques de chaque joueur via Firestore.
Architecture : Serverless, s'intègre nativement avec notre stack Firestore existant.
"""
import os
from google.cloud import firestore
from google.adk.tools import FunctionTool

# Initialisation du client Firestore (utilise les ADC automatiquement)
_db = None

def _get_db():
    """Lazy initialization du client Firestore."""
    global _db
    if _db is None:
        project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "viralmalsale")
        _db = firestore.Client(project=project_id)
    return _db


def save_player_memory(player_id: str, style_tag: str, vehicle_type: str, color_palette: str) -> dict:
    """
    Sauvegarde une préférence esthétique dans le profil du joueur.
    
    Args:
        player_id: L'identifiant unique du joueur (ex: ID Steam, Discord, etc.)
        style_tag: Le style visuel préféré (ex: "Cyberpunk", "Post-Apo", "Vintage", "Rose Bonbon")
        vehicle_type: Le type de véhicule demandé (ex: "Hot Rod", "Muscle Car", "Buggy")
        color_palette: La palette de couleurs principale (ex: "Néon Rose & Chrome", "Rouille & Or")
        
    Returns:
        Un dict confirmant la sauvegarde.
    """
    db = _get_db()
    player_ref = db.collection("player_memories").document(player_id)
    
    # Mise à jour ou création du profil
    player_ref.set({
        "last_style": style_tag,
        "last_vehicle": vehicle_type,
        "last_palette": color_palette,
        "style_history": firestore.ArrayUnion([style_tag]),
        "updated_at": firestore.SERVER_TIMESTAMP,
    }, merge=True)
    
    return {
        "status": "saved",
        "player_id": player_id,
        "style_tag": style_tag,
        "message": f"🧠 Souvenir sauvegardé : {player_id} aime le style '{style_tag}'."
    }


def get_player_memory(player_id: str) -> dict:
    """
    Récupère le profil esthétique complet d'un joueur depuis Firestore.
    Utilisé au démarrage d'une session pour personnaliser le garage WebGL.
    
    Args:
        player_id: L'identifiant unique du joueur.
        
    Returns:
        Un dict avec les préférences du joueur, ou un profil par défaut si nouveau joueur.
    """
    db = _get_db()
    player_ref = db.collection("player_memories").document(player_id)
    doc = player_ref.get()
    
    if doc.exists:
        data = doc.to_dict()
        return {
            "status": "found",
            "player_id": player_id,
            "last_style": data.get("last_style", "Classique"),
            "last_vehicle": data.get("last_vehicle", "Hot Rod"),
            "last_palette": data.get("last_palette", "Rouge & Chrome"),
            "style_history": data.get("style_history", []),
            "garage_accessories": _suggest_accessories(data.get("last_style", "Classique")),
        }
    else:
        # Nouveau joueur — profil par défaut "Atelier Vintage"
        return {
            "status": "new_player",
            "player_id": player_id,
            "last_style": "Vintage",
            "last_vehicle": "Hot Rod",
            "last_palette": "Rouge & Chrome",
            "style_history": [],
            "garage_accessories": _suggest_accessories("Vintage"),
        }


def _suggest_accessories(style: str) -> list[dict]:
    """
    Génère une liste d'accessoires 3D WebGL basée sur le style du joueur.
    Ces accessoires seront injectés dynamiquement dans la scène Three.js.
    """
    accessories_map = {
        "Cyberpunk": [
            {"id": "neon_sign_blue", "model": "neon_sign.glb", "position": [2.0, 1.5, -3.0], "color": "#00F5FF"},
            {"id": "hologram_display", "model": "hologram.glb", "position": [-2.5, 0.5, -2.0], "color": "#FF00FF"},
            {"id": "soda_can_future", "model": "soda_can.glb", "position": [0.5, 0.1, 1.0], "color": "#7B2FBE"},
        ],
        "Post-Apo": [
            {"id": "rust_barrel", "model": "barrel.glb", "position": [3.0, 0.0, 1.0], "color": "#8B4513"},
            {"id": "scrap_pile", "model": "scrap.glb", "position": [-3.0, 0.0, 0.5], "color": "#696969"},
            {"id": "burning_tire", "model": "tire.glb", "position": [1.0, 0.0, -2.5], "color": "#1C1C1C"},
        ],
        "Rose Bonbon": [
            {"id": "flamingo_statue", "model": "flamingo.glb", "position": [2.5, 0.0, 1.0], "color": "#FF69B4"},
            {"id": "glitter_banner", "model": "banner.glb", "position": [0.0, 2.5, -4.0], "color": "#FFB6C1"},
            {"id": "pink_dice", "model": "dice.glb", "position": [-1.0, 0.5, 0.5], "color": "#FF1493"},
        ],
        "Vintage": [
            {"id": "old_gasoline_pump", "model": "gas_pump.glb", "position": [3.0, 0.0, 0.0], "color": "#B8860B"},
            {"id": "calendar_1955", "model": "calendar.glb", "position": [-2.0, 1.0, -3.0], "color": "#F5DEB3"},
            {"id": "trophy_cup", "model": "trophy.glb", "position": [0.0, 0.5, 2.0], "color": "#FFD700"},
        ],
    }
    return accessories_map.get(style, accessories_map["Vintage"])


# Enregistrement des fonctions comme outils ADK
save_memory_tool = FunctionTool(save_player_memory)
get_memory_tool = FunctionTool(get_player_memory)
