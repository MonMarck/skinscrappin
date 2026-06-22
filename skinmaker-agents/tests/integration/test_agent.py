# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from gemini_fullstack.agent import root_agent


from unittest.mock import patch

def mock_mcp_fetch(query: str, source: str) -> str:
    return f"MOCK_REF_{source}_{query}.jpg"

def mock_search_compcars(query: str) -> str:
    return f"MOCK_COMPCARS_GEOMETRY_{query}"

def mock_generer_gpu(prompts: str, reference_images: list[str]) -> str:
    return "gs://mock-bucket/generated_image.png"

def mock_compresser(image_path: str) -> str:
    return "gs://mock-bucket/final_skin.bmap"

def test_agent_integration_react_trajectory() -> None:
    """
    Test d'intégration AgentOps : Valide la trajectoire ReAct complète
    de l'Agent Ingénieur avec de faux outils mais le vrai LLM.
    """
    session_service = InMemorySessionService()
    session = session_service.create_session_sync(user_id="test_user", app_name="test")
    
    # On mocke dynamiquement les outils de l'agent pour éviter les appels réseau
    with patch("gemini_fullstack.agent.search_compcars_geometry", side_effect=mock_search_compcars), \
         patch("gemini_fullstack.agent.generer_image_gpu", side_effect=mock_generer_gpu), \
         patch("gemini_fullstack.agent.compresser_bc7", side_effect=mock_compresser):
         
        # Pour le MCP, on remplace carrément le McpToolset dans la liste des outils 
        # par un outil statique pour ce test.
        original_tools = root_agent.tools
        try:
            root_agent.tools = [
                mock_mcp_fetch if getattr(t, "name", "") == "mcp_toolset" else t 
                for t in original_tools
            ]
            
            runner = Runner(agent=root_agent, session_service=session_service, app_name="test")
            message = types.Content(
                role="user", 
                parts=[types.Part.from_text(text="Je conduis la voiture car01 et je veux un style Neo-Classique.")]
            )

            events = list(
                runner.run(
                    new_message=message,
                    user_id="test_user",
                    session_id=session.id,
                    run_config=RunConfig(streaming_mode=StreamingMode.NONE),
                )
            )
        finally:
            # On remet les vrais outils pour ne pas polluer l'état global
            root_agent.tools = original_tools

    assert len(events) > 0, "L'agent n'a retourné aucun événement."
    
    # Vérifie qu'on a bien une réponse finale
    has_final_bmap = False
    for event in events:
        if event.content and event.content.parts:
            text = "".join(part.text for part in event.content.parts if part.text)
            if ".bmap" in text:
                has_final_bmap = True
                
    # Le test réussit si le LLM a correctement orchestré les mocks jusqu'à générer une .bmap
    assert has_final_bmap, "La trajectoire a échoué : l'agent n'a pas finalisé la création du fichier .bmap"
