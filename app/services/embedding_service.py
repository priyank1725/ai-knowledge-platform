from sentence_transformers import SentenceTransformer

from app.core.config import settings


class EmbeddingService:
    model_name = settings.embedding_model
    embedding_dimensions = 384
    _model: SentenceTransformer | None = None

    def _get_model(self) -> SentenceTransformer:
        if self.__class__._model is None:
            self.__class__._model = SentenceTransformer(self.model_name)

        return self.__class__._model

    def generate_embedding(self, text: str) -> list[float]:
        embedding = self._get_model().encode(text)
        values = [float(value) for value in embedding.tolist()]

        if len(values) != self.embedding_dimensions:
            raise ValueError(
                f"Expected {self.embedding_dimensions} embedding dimensions, got {len(values)}"
            )

        return values

    def to_pgvector(self, embedding: list[float]) -> str:
        return "[" + ",".join(str(value) for value in embedding) + "]"
