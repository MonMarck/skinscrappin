import json
import asyncio
from app.agent import root_agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from google.adk.agents.run_config import RunConfig, StreamingMode

def test_skinmaker_pipeline():
    print("=== DEBUT DU TEST D'INTEGRATION SKINMAKER (ADK) ===\n")
    
    request = "Je conduis la voiture car01 et je veux un style Neo-Classique avec beaucoup de dorures et de filigranes."
    
    print(f"[REQUETE] : '{request}'\n")
    
    print("[EXECUTION] Lancement de l'Agent Ingenieur (root_agent)...")
    try:
        session_service = InMemorySessionService()
        session = session_service.create_session_sync(user_id="test_user", app_name="test")
        runner = Runner(agent=root_agent, session_service=session_service, app_name="test")
        message = types.Content(role="user", parts=[types.Part.from_text(text=request)])
        
        events = list(runner.run(
            new_message=message,
            user_id="test_user",
            session_id=session.id,
            run_config=RunConfig(streaming_mode=StreamingMode.NONE),
        ))
        
        final_text = ""
        for event in events:
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        final_text += part.text
        
        print("\n[SUCCES] REPONSE FINALE DU CHEF DE PRODUIT :")
        print("--------------------------------------------------")
        print(final_text)
        print("--------------------------------------------------")
        
        print("\n=== TEST TERMINE AVEC SUCCES ===")
        
    except Exception as e:
        print("\n[ERREUR] LORS DU TEST :")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_skinmaker_pipeline()

