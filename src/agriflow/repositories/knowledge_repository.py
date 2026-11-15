"""Knowledge repository: the only code that stores passages and runs vector search.

CCA and RAG topics: retrieval happens in the database, close to the data, using an index
(HNSW) rather than comparing every passage in Python.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agriflow.db.models import KnowledgeChunkRow
from agriflow.domain.knowledge import DocumentSummary, SearchHit


class KnowledgeRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_passages(self, rows: list[dict]) -> int:
        self._session.add_all([KnowledgeChunkRow(**row) for row in rows])
        self._session.commit()
        return len(rows)

    def search(self, query_vector: list[float], limit: int) -> list[SearchHit]:
        distance = KnowledgeChunkRow.embedding.cosine_distance(query_vector).label("distance")
        stmt = select(KnowledgeChunkRow, distance).order_by(distance).limit(limit)
        hits = []
        for row, dist in self._session.execute(stmt).all():
            hits.append(
                SearchHit(
                    id=row.id,
                    document_title=row.document_title,
                    page=row.page,
                    text=row.text,
                    similarity=1.0 - float(dist),
                )
            )
        return hits

    def list_documents(self) -> list[DocumentSummary]:
        stmt = (
            select(
                KnowledgeChunkRow.document_title,
                func.count(KnowledgeChunkRow.id),
                func.count(func.distinct(KnowledgeChunkRow.page)),
            )
            .group_by(KnowledgeChunkRow.document_title)
            .order_by(KnowledgeChunkRow.document_title)
        )
        return [
            DocumentSummary(title=title, passages=passages, pages=pages)
            for title, passages, pages in self._session.execute(stmt).all()
        ]
