import asyncio
import json
import uuid
import datetime
from fastapi import FastAPI, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
from app.agent import agent_caricaturiste
from google.genai import types
from google.cloud import storage
import os

app = FastAPI()

# Mount the frontend directory
app.mount("/app", StaticFiles(directory="frontend", html=True), name="frontend")

# Enable CORS for the frontend server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GCS_BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME", "skinmaker-assets-viralmalsale")

@app.get("/api/get-upload-url")
async def get_upload_url(filename: str, request: Request):
    """
    Generates a V4 signed URL for uploading a file to GCS directly from the browser.
    """
    ext = filename.split('.')[-1] if '.' in filename else 'jpg'
    object_name = f"uploads/{uuid.uuid4()}.{ext}"

    storage_client = storage.Client()
    bucket = storage_client.bucket(GCS_BUCKET_NAME)
    blob = bucket.blob(object_name)

    try:
        url = blob.generate_signed_url(
            version="v4",
            expiration=datetime.timedelta(minutes=15),
            method="PUT",
            content_type="application/octet-stream"
        )
    except AttributeError:
        # Fallback for local development (ADC without Service Account Keys)
        # We proxy the upload through the backend locally since ADC can upload but not sign URLs.
        base_url = str(request.base_url).rstrip("/")
        url = f"{base_url}/api/local-upload?object_name={object_name}"

    return {"upload_url": url, "object_name": object_name, "gs_uri": f"gs://{GCS_BUCKET_NAME}/{object_name}"}

@app.put("/api/local-upload")
async def local_upload(object_name: str, request: Request):
    """
    Fallback endpoint for local development to proxy the upload to GCS.
    """
    body = await request.body()
    storage_client = storage.Client()
    bucket = storage_client.bucket(GCS_BUCKET_NAME)
    blob = bucket.blob(object_name)
    blob.upload_from_string(body, content_type="application/octet-stream")
    return {"status": "success"}

@app.get("/api/generate")
async def generate_skin(prompt: str, image_gs_uri: str = None):
    """
    Real SSE endpoint using ADK's Agent Caricaturiste.
    """
    async def event_stream():
        # 1. System initiation
        yield f"data: {json.dumps({'agent': 'sys', 'status': 'UPLINK ESTABLISHED. AWAKENING ADK SWARM...', 'complete': False})}\n\n"
        await asyncio.sleep(0.5)

        # 2. APPEL DU VRAI CERVEAU (GEMINI / ADK)
        yield f"data: {json.dumps({'agent': 'caricaturist', 'status': 'ANALYZING PROMPT & IMAGE FOR COPYRIGHT INFRINGEMENT...', 'complete': False})}\n\n"
        await asyncio.sleep(0.5)

        full_prompt = f"Le joueur a demandé le skin suivant : '{prompt}'. Si c'est une marque déposée, fais-nous une parodie légalement distincte."
        
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from google.adk.agents.run_config import RunConfig, StreamingMode
        
        session_service = InMemorySessionService()
        session = session_service.create_session_sync(user_id="internal", app_name="test")
        runner = Runner(agent=agent_caricaturiste, session_service=session_service, app_name="test")

        if image_gs_uri:
            # Provide multimodal input to Gemini
            new_msg = types.Content(role="user", parts=[
                types.Part.from_uri(file_uri=image_gs_uri, mime_type="image/jpeg"),
                types.Part.from_text(text=full_prompt)
            ])
        else:
            new_msg = full_prompt

        events = list(runner.run(
            new_message=new_msg,
            user_id="internal",
            session_id=session.id,
            run_config=RunConfig(streaming_mode=StreamingMode.NONE)
        ))
            
        output_text = ""
        for event in events:
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        output_text += part.text

        # Stream the agent's actual cynical output
        yield f"data: {json.dumps({'agent': 'caricaturist', 'status': output_text, 'complete': False})}\n\n"
        
        # 3. L'Agent UX/UI s'adapte
        theme_color = "#ff003c" if "paul walker" in prompt.lower() else "#ffb000"
        glow_color = "rgba(255, 0, 60, 0.4)" if "paul walker" in prompt.lower() else "rgba(255, 176, 0, 0.4)"
        yield f"data: {json.dumps({
            'agent': 'ux-ui', 
            'status': 'APPLYING DYNAMIC UX RECALIBRATION...', 
            'ui_theme': {'primaryColor': theme_color, 'glowColor': glow_color}, 
            'complete': False
        })}\n\n"

        await asyncio.sleep(1.0)
        yield f"data: {json.dumps({'agent': 'sys', 'status': 'SUCCESS. RE-LAUNCH WRECKFEST 2 TO CRASH YOUR NEW TOY.', 'complete': True})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")

@app.get("/api/get-download-token")
async def get_download_token(task_id: str):
    return {"token": "JWT_LEVEL_5_CLEARANCE_VALID", "status": "authorized"}

if __name__ == "__main__":
    import vertexai
    # Initialize Vertex AI with the active Application Default Credentials
    vertexai.init()
    port = int(os.environ.get("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
