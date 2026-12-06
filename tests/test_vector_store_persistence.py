"""Verify that the SQLite store can reload searchable vectors and metadata."""

from app.knowledge.schemas import DocumentInfo, EmbeddingResult, StoredChunk
from app.knowledge.store import SQLiteVectorStore


def test_similarity_and_metadata_survive_reopening_database(tmp_path):
    database = str(tmp_path / "knowledge.sqlite3")
    store = SQLiteVectorStore(database)
    store.store_document_info(
        DocumentInfo(document_id="fixture", title="SOP sintetis", source="fixture", content_type="text")
    )
    for index, vector in enumerate(([1.0, 0.0], [0.0, 1.0])):
        store.store_chunk(
            StoredChunk(
                chunk_id=f"chunk-{index}",
                document_id="fixture",
                chunk_index=index,
                content="Bukti sintetis",
                start_char=0,
                end_char=14,
                metadata={"page": index + 2, "version": "fixture-1"},
                embedding=EmbeddingResult(vector=vector, dimension=2, model="synthetic"),
            )
        )

    reopened = SQLiteVectorStore(database)
    [(chunk, score)] = reopened.search_similarity([1.0, 0.0], top_k=1)
    assert chunk.chunk_id == "chunk-0"
    assert chunk.metadata == {"page": 2, "version": "fixture-1"}
    assert chunk.embedding.model == "synthetic"
    assert score == 1.0
    assert reopened.search_similarity([1.0, 0.0, 0.0]) == []
