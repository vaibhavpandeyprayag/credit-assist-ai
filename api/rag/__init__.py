"""Standalone RAG module (hybrid retrieval, cited answers).

Copy this folder into any project. Needs: pymongo, openai, pydantic,
pydantic-settings (see requirements.txt) and the RAG_* variables from .env.example.
"""
from .config import RagSettings
from .models import Chunk, Citation, RagAnswer, RetrievedChunk, Turn
from .pipeline import RagPipeline

__all__ = ["RagPipeline", "RagSettings", "Chunk", "RetrievedChunk", "Citation", "RagAnswer", "Turn"]
