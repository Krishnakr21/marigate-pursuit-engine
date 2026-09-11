from typing import Any

from app.agents.base import BaseAgent
from app.domain.schemas.schemas import GoalExecutionPlan, TaskStep


class PlannerAgent(BaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="planner_agent",
            name="Planner Agent",
            version="1.0.0",
            capabilities=["goal_decomposition", "structured_task_planning"],
            supported_tasks=["create_pursuit_plan"]
        )

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        company_name = payload.get("company_name", "Target Account")
        goal = payload.get("goal", f"Pursue account {company_name}")

        tasks: list[TaskStep] = [
            TaskStep(step_id=1, agent_name="Company Research Agent", task_name="research_company", description=f"Build a brief on {company_name} from the records on file and list what is missing"),
            TaskStep(step_id=2, agent_name="Lead Discovery Agent", task_name="discover_leads", description=f"List the named contacts on file for {company_name}, best first"),
            TaskStep(step_id=3, agent_name="Lead Scoring Agent", task_name="score_lead", description="Work out the fit score (0-100) and classification from fixed rules"),
            TaskStep(step_id=4, agent_name="Outreach Agent", task_name="draft_outreach", description="Draft one LinkedIn or email message to the best contact"),
            TaskStep(step_id=5, agent_name="Human Approval Gate", task_name="request_approval", description="Hold the draft until a reviewer approves or rejects it")
        ]

        plan = GoalExecutionPlan(
            goal=goal,
            company_name=company_name,
            tasks=tasks,
            status="READY"
        )
        return plan.model_dump()
