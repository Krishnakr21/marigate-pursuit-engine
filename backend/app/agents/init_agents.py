from app.agents.meeting_intelligence.intelligence import meeting_intelligence_agent
from app.agents.registry import agent_registry
from app.workflows.pursuit import supervisor


def initialize_agents():
    """
    Registers the agents shown on the Agent registry page:
    1. Company Research Agent (account brief from the records on file)
    2. Lead Scoring Agent (rule-based fit score)
    3. Lead Discovery Agent (named contacts on file, best first)
    4. Meeting Intelligence Agent (transcript analysis)

    These are the same objects that do the work, so their status and run counts are real.
    """
    agent_registry.register(supervisor.research_agent)
    agent_registry.register(supervisor.scoring_agent)
    agent_registry.register(supervisor.discovery_agent)
    agent_registry.register(meeting_intelligence_agent)
