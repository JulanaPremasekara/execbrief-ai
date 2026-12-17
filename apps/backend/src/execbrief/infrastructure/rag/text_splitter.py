from langchain_text_splitters import RecursiveCharacterTextSplitter

from execbrief.domain.entities.document import Document


class TextSplitter:
    def __init__(self):
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
        )

    def split(self, documents):
        result = []

        for document in documents:
            if document.metadata["kind"] == "csv":
                parts = [document.content]
            else:
                parts = self.splitter.split_text(document.content)

            for index, part in enumerate(parts):
                metadata = {**document.metadata, "chunk_index": index}
                result.append(Document(part, metadata))

        return result

