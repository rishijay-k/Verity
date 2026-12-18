from functools import cached_property

from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client import models

from app.indexing.config import (
    DENSE_MODEL,
    MODEL_CACHE,
    SPARSE_MODEL,
)


class EmbeddingEngine:
    @cached_property
    def dense_model(self):
        return TextEmbedding(
            model_name=DENSE_MODEL,
            cache_dir=str(MODEL_CACHE),
            threads=2,
        )

    @cached_property
    def sparse_model(self):
        return SparseTextEmbedding(
            model_name=SPARSE_MODEL,
            cache_dir=str(MODEL_CACHE),
            threads=2,
        )

    def dense_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.dense_model.passage_embed(texts)]

    def sparse_documents(self, texts: list[str]) -> list[models.SparseVector]:
        return [
            models.SparseVector(
                indices=vector.indices.tolist(),
                values=vector.values.tolist(),
            )
            for vector in self.sparse_model.embed(texts)
        ]

    def dense_query(self, text: str) -> list[float]:
        vector = next(iter(self.dense_model.query_embed(text)))

        return vector.tolist()

    def sparse_query(self, text: str) -> models.SparseVector:

        vector = next(iter(self.sparse_model.query_embed(text)))

        return models.SparseVector(
            indices=vector.indices.tolist(),
            values=vector.values.tolist(),
        )
