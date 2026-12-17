import re

from execbrief.domain.entities.response_block import Block


class ResponsePlanner:
    def resolve(self, response, datasets, sources):
        blocks = []

        for index, item in enumerate(response["blocks"]):
            block_id = f"b{index + 1}"

            if item["type"] == "text":
                content = item["content"]
                citations = item.get("sources", [])

                for citation in citations:
                    if citation not in sources:
                        raise ValueError("Unknown source")

                if content.startswith("Recommendation:"):
                    contains_number = re.search(r"\d", content)

                    if contains_number or not citations:
                        raise ValueError(
                            "Recommendations need evidence and cannot invent numbers"
                        )
                else:
                    if not citations:
                        raise ValueError(
                            "Factual statements must match verified evidence"
                        )

                    has_matching_source = False

                    for citation in citations:
                        if content == sources[citation]["content"]:
                            has_matching_source = True
                            break

                    if not has_matching_source:
                        raise ValueError(
                            "Factual statements must match verified evidence"
                        )

                blocks.append(Block(block_id, "text", content))
                continue

            data = datasets.get(item["dataset_id"])

            if (
                not data
                or not data["rows"]
                or item["chart_type"] not in ("bar", "line")
            ):
                raise ValueError("Unapproved chart")

            if item["x"] not in data["columns"]:
                raise ValueError("Unapproved chart columns")

            if not item["y"]:
                raise ValueError("Unapproved chart columns")

            if not set(item["y"]).issubset(set(data["columns"])):
                raise ValueError("Unapproved chart columns")

            for row in data["rows"]:
                for column in item["y"]:
                    value = row[column]

                    if value is not None and type(value) not in (int, float):
                        raise ValueError("Non-numeric chart series")

            spec = {
                "id": block_id,
                "type": "chart",
                "chart_type": item["chart_type"],
                "title": item["dataset_id"].replace("_", " ").title(),
                "dataset_id": item["dataset_id"],
                "x": item["x"],
                "y": item["y"],
            }

            blocks.append(Block(block_id, "chart", spec=spec, dataset=data))

        return blocks

