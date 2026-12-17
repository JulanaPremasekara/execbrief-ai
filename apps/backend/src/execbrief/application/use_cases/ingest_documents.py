from pathlib import Path

from execbrief.domain.interfaces.document_ingestion import (
    DocumentLoader,
    DocumentSplitter,
    DocumentStore,
)


class IngestDocumentsUseCase:
    def __init__(
        self,
        loaders: dict[str, DocumentLoader],
        splitter: DocumentSplitter,
        store: DocumentStore,
    ):
        self.loaders = loaders
        self.splitter = splitter
        self.store = store

    def execute(self, root: Path):
        result = {}

        for extension, loader in self.loaders.items():
            matching_paths = sorted(root.rglob("*" + extension))

            for path in matching_paths:
                loaded_documents = loader.load(path)
                documents = self.splitter.split(loaded_documents)
                relative_path = path.relative_to(root).as_posix()

                result[path.name] = self.store.replace_source(
                    relative_path,
                    documents,
                )

        return result

