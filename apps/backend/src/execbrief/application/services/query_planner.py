from execbrief.domain.analytics import OPERATIONS


class QueryPlanner:
    def __init__(self, llm):
        self.llm = llm

    async def plan(self, question, history):
        context = {
            "question": question,
            "history": history,
            "operations": list(OPERATIONS),
            "reporting_period": "2026-05 through 2026-10",
        }

        plan = await self.llm.generate("plan", context)
        unapproved_operations = set(plan["operations"]) - OPERATIONS.keys()

        if unapproved_operations:
            raise ValueError("Unapproved query plan")

        if not "2026-05" <= plan["start"] <= plan["end"] <= "2026-10":
            raise ValueError("Unapproved query plan")

        return plan

