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

from google.adk.agents.run_config import RunConfig, StreamingMode
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from unittest.mock import MagicMock, patch
from app.agent import root_agent, execute_3d_retroprojection

@patch("app.agent.modelarmor_v1.ModelArmorClient")
def test_agent_stream(mock_modelarmor_client_class) -> None:
    """
    Integration test for the agent stream functionality.
    Tests that the agent returns valid streaming responses without blocking on the GPU.
    """
    # Configuration du mock Model Armor
    mock_client = MagicMock()
    mock_modelarmor_client_class.return_value = mock_client
    mock_response = MagicMock()
    # On mock une réponse "propre" sans blocage de droits d'auteur
    mock_response.user_prompt_result.match_state = MagicMock() 
    mock_client.analyze_user_prompt.return_value = mock_response

    # 1. Configuration du Mock : On remplace directement la fonction dans la liste d'outils de l'agent
    mock_execute_3d_retroprojection = MagicMock(return_value="gs://skinmaker-assets-test/ready_for_client/mock_texture_c.png")
    mock_execute_3d_retroprojection.__name__ = execute_3d_retroprojection.__name__
    mock_execute_3d_retroprojection.__doc__ = execute_3d_retroprojection.__doc__
    mock_execute_3d_retroprojection.__annotations__ = execute_3d_retroprojection.__annotations__
    
    # Remplacement sécurisé dans les outils (on cherche l'outil par son nom)
    for i, tool in enumerate(root_agent.tools):
        if getattr(tool, "__name__", "") == "execute_3d_retroprojection":
            root_agent.tools[i] = mock_execute_3d_retroprojection
            break

    session_service = InMemorySessionService()

    session = session_service.create_session_sync(user_id="test_user", app_name="test")
    runner = Runner(agent=root_agent, session_service=session_service, app_name="test")

    message = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text="I want a rusty, old car skin for my car (ID: car01). Make it look like it's been sitting in a junkyard for years."
            )
        ],
    )

    events = list(
        runner.run(
            new_message=message,
            user_id="test_user",
            session_id=session.id,
            run_config=RunConfig(streaming_mode=StreamingMode.SSE),
        )
    )
    assert len(events) > 0, "Expected at least one message"

    has_text_content = False
    for event in events:
        if (
            event.content
            and event.content.parts
            and any(part.text for part in event.content.parts)
        ):
            has_text_content = True
            break
    assert has_text_content, "Expected at least one message with text content"
    
    # Vérifie que l'outil a bien été invoqué par le LLM pendant le test
    mock_execute_3d_retroprojection.assert_called_once()
