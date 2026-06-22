import asyncio
import json
import time
import hmac
import hashlib
import base64
import uuid
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI()

# Enable CORS for the frontend server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SECRET_KEY = "area51_super_secret_key"  # Simulated Secret Manager key

def create_jwt(payload: dict, secret: str) -> str:
    """Creates a basic JWT using only standard Python libraries."""
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = base64.urlsafe_b64encode(json.dumps(header).encode()).decode().rstrip('=')
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip('=')
    
    signature = hmac.new(
        secret.encode(),
        f"{header_b64}.{payload_b64}".encode(),
        hashlib.sha256
    ).digest()
    signature_b64 = base64.urlsafe_b64encode(signature).decode().rstrip('=')
    
    return f"{header_b64}.{payload_b64}.{signature_b64}"

@app.get("/api/get-download-token")
def get_download_token(task_id: str):
    """
    Génère un JWT sécurisé et éphémère (5 minutes) pour authentifier le client Kotlin local.
    """
    payload = {
        "task_id": task_id,
        "exp": time.time() + 300,  # Expire dans 5 minutes
        "iss": "skinscrappin.com",
        "scope": "download_assets"
    }
    token = create_jwt(payload, SECRET_KEY)
    
    # Custom URI that the browser will invoke
    custom_uri = f"agent+local://download?task_id={task_id}&token={token}"
    return {"token": token, "uri": custom_uri}

async def agent_mock_generator(prompt: str):
    # Simulate network latency
    await asyncio.sleep(1.0)
    yield f"data: {json.dumps({'agent': 'SYS', 'status': 'UPLINK ESTABLISHED WITH GOOGLE CLOUD INSTANCE.'})}\n\n"
    
    await asyncio.sleep(2.0)
    
    # Check if the prompt triggers the Roswell Easter Egg
    is_roswell = "k2000" in prompt.lower() or "roswell" in prompt.lower()
    
    if is_roswell:
        yield f"data: {json.dumps({'agent': 'CARICATURIST', 'status': 'WARNING: RESTRICTED ASSET DETECTED. INITIATING COPYRIGHT BYPASS... CLONING AS K-8000: DEPRESSIVE AI.'})}\n\n"
    else:
        yield f"data: {json.dumps({'agent': 'CARICATURIST', 'status': 'ANALYZING VEHICLE SPECIFICATIONS AND EXTRACTION REQUIREMENTS...'})}\n\n"
        
    await asyncio.sleep(2.5)
    yield f"data: {json.dumps({'agent': 'ART-DIRECTOR', 'status': 'INJECTING RUST, NOSTALGIA, AND SHRAPNEL TO TEXTURE MAPS...'})}\n\n"
    
    await asyncio.sleep(2.0)
    yield f"data: {json.dumps({'agent': 'UX-UI', 'status': 'RECALIBRATING VISUAL INTERFACE CHROMATICS...'})}\n\n"
    
    # Send dynamic UI Theme based on the prompt
    await asyncio.sleep(1.0)
    if is_roswell:
        theme = {
            "primaryColor": "#ff0000",   # Red Alert
            "textColor": "#ff4d4d",      # Bright red text
            "glowColor": "rgba(255, 0, 0, 0.4)"
        }
        yield f"data: {json.dumps({'agent': 'SYS', 'status': 'ALERT: ROSWELL PROTOCOL ENGAGED.'})}\n\n"
    else:
        theme = {
            "primaryColor": "#00ff00",   # Radioactive Green
            "textColor": "#66ff66",
            "glowColor": "rgba(0, 255, 0, 0.4)"
        }
        yield f"data: {json.dumps({'agent': 'SYS', 'status': 'TOXIC THEME APPLIED.'})}\n\n"
        
    yield f"data: {json.dumps({'ui_theme': theme})}\n\n"
    
    await asyncio.sleep(3.0)
    yield f"data: {json.dumps({'agent': 'MECANO', 'status': 'COMPILING BC7 FORMAT SILENTLY ON USER MACHINE...'})}\n\n"
    
    await asyncio.sleep(1.5)
    
    # -------------------------------------------------------------
    # WEBGL 3D MOCK: Send the AI texture to the Frontend Proxy Cube
    # We use a placeholder image service to mock the generated skin
    # -------------------------------------------------------------
    texture_url = "https://placehold.co/512x512/ff0000/000000.png?text=Mock+Pantera+Skin" if is_roswell else "https://placehold.co/512x512/00ff00/000000.png?text=Mock+Toxic+Skin"
    yield f"data: {json.dumps({'type': 'scene_metadata', 'vehicle_proxy_id': 'mock_tourbus', 'ai_texture_url': texture_url, 'environment_props': {}})}\n\n"
    
    await asyncio.sleep(2.0)
    yield f"data: {json.dumps({'agent': 'SYS', 'status': 'SUCCESS. RE-LAUNCH WRECKFEST 2 TO CRASH YOUR NEW TOY.', 'complete': True})}\n\n"


@app.get("/api/generate")
async def generate(prompt: str = ""):
    return StreamingResponse(agent_mock_generator(prompt), media_type="text/event-stream")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
