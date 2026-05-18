from services.agent.deploy.state import deploy_agent_state, get_agent_status


def test_deploy_agent_state_persists_runtime_status():
    result = deploy_agent_state("agent-1", {"temperature": 0.4})

    assert result["agent_id"] == "agent-1"
    assert result["status"] == "running"
    assert get_agent_status("agent-1")["status"] == "running"
