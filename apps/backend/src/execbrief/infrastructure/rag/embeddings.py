from langchain_huggingface import HuggingFaceEmbeddings

from execbrief.core.data_config import ROOT


def build_embeddings():
    model_name = "sentence-transformers/all-MiniLM-L6-v2"
    cache_folder = ROOT / ".cache" / "embeddings"
    model_kwargs = {"device": "cpu"}
    encode_kwargs = {"normalize_embeddings": True}

    return HuggingFaceEmbeddings(
        model_name=model_name,
        cache_folder=str(cache_folder),
        model_kwargs=model_kwargs,
        encode_kwargs=encode_kwargs,
    )

