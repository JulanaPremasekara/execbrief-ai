import asyncio

from execbrief.application.services.analytics_text import describe_row
from execbrief.application.services.query_planner import QueryPlanner
from execbrief.application.services.response_planner import ResponsePlanner
from execbrief.application.services.revenue_briefing import revenue_briefing
from execbrief.domain.interfaces.analytics_provider import AnalyticsProvider
from execbrief.domain.interfaces.document_retriever import DocumentRetriever
from execbrief.domain.interfaces.llm_provider import LLMProvider


class AskGroundedUseCase:
    stream_mode = "validated_blocks"

    def __init__(
        self,
        llm: LLMProvider,
        analytics: AnalyticsProvider,
        retriever: DocumentRetriever,
    ):
        self.llm = llm
        self.analytics = analytics
        self.retriever = retriever

    async def execute(self, question, history):
        yield "status", dict(
            stage="planning",
            message="Planning evidence and analytics",
            stream_mode=self.stream_mode,
        )

        planner = QueryPlanner(self.llm)
        plan = await planner.plan(question, history)

        datasets = {}
        sources = {}

        for operation in plan["operations"]:
            dataset = await asyncio.to_thread(
                self.analytics.calculate,
                operation,
                plan["start"],
                plan["end"],
            )
            datasets[operation] = dataset

            for index, row in enumerate(dataset["rows"]):
                source_id = f"{operation}:{index}"
                source_content = describe_row(
                    operation,
                    row,
                    dataset.get("units", ""),
                )
                sources[source_id] = {
                    "id": source_id,
                    "filename": f"Verified {operation} analytics",
                    "content": source_content,
                }

        yield "status", dict(
            stage="retrieving",
            message="Retrieving supporting evidence",
            stream_mode=self.stream_mode,
        )

        if plan["retrieve"]:
            documents = await asyncio.to_thread(
                self.retriever.retrieve,
                question,
            )
        else:
            documents = []

        for index, document in enumerate(documents):
            source_id = f"evidence:{index}"
            sources[source_id] = {
                "id": source_id,
                "filename": document.metadata.get("filename", "Document"),
                "page": document.metadata.get("page"),
                "row": document.metadata.get("row"),
                "content": document.content,
            }

        blocks = []

        if not sources:
            from execbrief.domain.entities.response_block import Block

            blocks = [
                Block(
                    "b1",
                    "text",
                    "Insufficient evidence is available for this question.",
                )
            ]
        else:
            yield "status", dict(
                stage="generating",
                message="Validating the executive briefing",
                stream_mode=self.stream_mode,
            )

            question_text = question.lower()
            revenue = datasets.get("revenue")
            revenue_focus = "revenue" in question_text
            excluded_topics = ("expenses", "turnover", "sales", "projects")

            if revenue_focus:
                for topic in excluded_topics:
                    if topic in question_text:
                        revenue_focus = False
                        break

            if revenue_focus and revenue and revenue["rows"]:
                if "line" in question_text:
                    chart_type = "line"
                else:
                    chart_type = "bar"

                response = revenue_briefing(
                    revenue,
                    sources,
                    chart_type,
                )
            else:
                response = await self.llm.generate(
                    "response",
                    {
                        "question": question,
                        "datasets": datasets,
                        "evidence": sources,
                    },
                )

            trend_terms = (
                "trend",
                "over time",
                "last six months",
                "company performing",
                "overview",
            )
            wants_trend = False

            for term in trend_terms:
                if term in question_text:
                    wants_trend = True
                    break

            if wants_trend and revenue and revenue["rows"]:
                has_revenue_chart = False

                for item in response["blocks"]:
                    if (
                        item["type"] == "chart"
                        and item.get("dataset_id") == "revenue"
                    ):
                        has_revenue_chart = True
                        break

                if not has_revenue_chart and len(response["blocks"]) < 12:
                    response["blocks"].append(
                        {
                            "type": "chart",
                            "dataset_id": "revenue",
                            "chart_type": "line",
                            "x": "month",
                            "y": ["actual_revenue", "target_revenue"],
                        }
                    )

            blocks = ResponsePlanner().resolve(
                response,
                datasets,
                sources,
            )

        used = {}

        for position, block in enumerate(blocks):
            if sources:
                item = response["blocks"][position]
            else:
                item = {}

            if block.type == "text":
                ids = item.get("sources", [])
            else:
                ids = []
                source_prefix = block.spec["dataset_id"] + ":"

                for source_id in sources:
                    if source_id.startswith(source_prefix):
                        ids.append(source_id)

            references = []

            for source_id in dict.fromkeys(ids):
                reference = {}

                for key, value in sources[source_id].items():
                    if key != "content":
                        reference[key] = value

                references.append(reference)

            for reference in references:
                used[reference["id"]] = reference

            yield "block_start", dict(
                block_id=block.id,
                block_type=block.type,
                position=position,
            )

            if block.type == "text":
                yield "text_delta", dict(
                    block_id=block.id,
                    delta=block.content,
                )
            else:
                yield "chart", dict(
                    block_id=block.id,
                    spec=block.spec,
                    dataset=block.dataset,
                )

            yield "block_end", dict(
                block_id=block.id,
                sources=references,
            )

        yield "done", dict(
            outcome="completed",
            sources=list(used.values()),
            stream_mode=self.stream_mode,
        )

