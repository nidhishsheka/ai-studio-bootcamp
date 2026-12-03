"""Embed chunks and store them in Qdrant with metadata; search them back."""

import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

from common.embeddings import Embedder
from ingest.chunkers import Chunk


class ChunkStore:
    def __init__(self, embedder: Embedder, client: QdrantClient | None = None, collection: str = "manuals"):
        self.embedder, self.collection = embedder, collection
        self.client = client or QdrantClient(":memory:")
        self.chunks: list[Chunk] = []

    def add(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        texts = [c.text for c in chunks]
        self.embedder.fit(texts)
        vecs = self.embedder.encode(texts)
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        self.client.create_collection(self.collection, VectorParams(size=vecs.shape[1], distance=Distance.COSINE))
        self.client.upsert(self.collection, [
            PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{c.source}|{i}")), vector=v.tolist(),
                        payload={"idx": i, "text": c.text, "source": c.source, "page": c.page,
                                 "section": c.section, **c.meta})
            for i, (c, v) in enumerate(zip(chunks, vecs))
        ])

    def search(self, query: str, k: int = 3, source: str | None = None) -> list[tuple[Chunk, float]]:
        flt = Filter(must=[FieldCondition(key="source", match=MatchValue(value=source))]) if source else None
        hits = self.client.query_points(self.collection, query=self.embedder.encode([query])[0].tolist(),
                                        limit=k, query_filter=flt).points
        return [(self.chunks[h.payload["idx"]], h.score) for h in hits]
