from app.agent import agent_caricaturiste
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.agents.run_config import RunConfig, StreamingMode
import os

os.environ["GOOGLE_CLOUD_PROJECT"] = "viralmalsale"
os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"

session_service = InMemorySessionService()
session = session_service.create_session_sync(user_id="internal", app_name="test")
runner = Runner(agent=agent_caricaturiste, session_service=session_service, app_name="test")

prompt = "Le joueur a demandé le skin suivant : 'voiture de paul walker'. Si c'est une marque déposée, fais-nous une parodie légalement distincte."

events = list(runner.run(
    new_message=prompt,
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

print(output_text)
