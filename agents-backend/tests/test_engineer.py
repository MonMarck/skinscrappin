import os
import sys

# Ajout du chemin parent pour pouvoir importer l'agent
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from engineer_agent import EngineerAgent

def test_engineer_agent_planning():
    """AgentOps: Évaluation quantitative de la capacité de planification de l'Agent Ingénieur"""
    agent = EngineerAgent(project_id="test-project")
    steps = agent.plan("Générer une texture de voiture premium M3")
    
    assert "fetch_context" in steps
    assert "compile_bmap" in steps
    assert len(steps) == 4

def test_engineer_agent_execution():
    """AgentOps: Évaluation de l'exécution de la tâche bmap"""
    agent = EngineerAgent(project_id="test-project")
    # Mock / Test de la compilation
    success = agent.execute_step("compile_bmap")
    assert success == True
