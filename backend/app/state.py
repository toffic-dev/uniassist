"""Shared components created once at start-up (models are expensive to load)."""
from dataclasses import dataclass

from fastapi import Request

from .config import Settings
from .nlp.classifier import IntentClassifier
from .nlp.llm import make_adapter
from .nlp.pipeline import Pipeline
from .nlp.retriever import HybridRetriever


@dataclass
class AppState:
    settings: Settings
    embedder: object
    classifier: IntentClassifier
    retriever: HybridRetriever
    llm: object
    pipeline: Pipeline


def build_state(settings: Settings, embedder=None, classifier=None, llm=None) -> AppState:
    if embedder is None:
        from .nlp.embedder import Embedder
        embedder = Embedder(settings.embedding_model)
    classifier = classifier or IntentClassifier(settings.intent_model_path)
    llm = llm or make_adapter(settings)
    retriever = HybridRetriever(embedder, settings.top_k, settings.category_boost, settings.is_postgres)
    return AppState(settings, embedder, classifier, retriever, llm,
                    Pipeline(classifier, retriever, llm, settings))


def get_state(request: Request) -> AppState:
    return request.app.state.uniassist
