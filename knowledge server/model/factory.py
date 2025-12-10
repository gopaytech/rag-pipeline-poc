from config.config import EmbeddingsConfig, LLMConfig
from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings, ChatOllama
from model.model_garden import ModelGarden


class EmbeddingsFactory:
    @staticmethod
    def get_embeddings(config: EmbeddingsConfig) -> Embeddings:
        if config.source == "ollama":
            return OllamaEmbeddings(model=config.model)
        elif config.source == "model_garden":
            return ModelGarden(config)
        # Add other embedding sources as needed
        raise ValueError(f"Unsupported embeddings source: {config.source}")


class LLMFactory:
    @staticmethod
    def get_llm(config: LLMConfig):
        if config.source == "ollama":
            return ChatOllama(model=config.model)
        # Add other LLM sources as needed
        raise ValueError(f"Unsupported LLM source: {config.source}")
