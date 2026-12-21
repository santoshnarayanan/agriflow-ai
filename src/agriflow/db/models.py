"""ORM tables for Farm, Field and Crop.

CCA topics: relational modelling, foreign keys, cascade deletes, UTC timestamps.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agriflow.db.base import Base


class FarmRow(Base):
    __tablename__ = "farms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    region: Mapped[str | None] = mapped_column(String(200))
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    fields: Mapped[list[FieldRow]] = relationship(
        back_populates="farm", cascade="all, delete-orphan", passive_deletes=True
    )


class FieldRow(Base):
    __tablename__ = "fields"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    area_ha: Mapped[float] = mapped_column(Float)
    soil_type: Mapped[str | None] = mapped_column(String(100))

    farm: Mapped[FarmRow] = relationship(back_populates="fields")
    crops: Mapped[list[CropRow]] = relationship(
        back_populates="field", cascade="all, delete-orphan", passive_deletes=True
    )


class CropRow(Base):
    __tablename__ = "crops"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fields.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    variety: Mapped[str | None] = mapped_column(String(100))
    sown_on: Mapped[date | None] = mapped_column(Date)
    harvested_on: Mapped[date | None] = mapped_column(Date)

    field: Mapped[FieldRow] = relationship(back_populates="crops")


class KnowledgeChunkRow(Base):
    """One passage from a document, with its embedding. Searched by cosine distance."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        Index(
            "ix_knowledge_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_title: Mapped[str] = mapped_column(String(200), index=True)
    page: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(1024))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SoilMoistureRow(Base):
    """One soil moisture reading. A TimescaleDB hypertable on observed_at (see the Phase 10 migration).

    The primary key must include observed_at, the partitioning column, so it is part of the key.
    """

    __tablename__ = "soil_moisture_readings"

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fields.id", ondelete="CASCADE"), primary_key=True
    )
    depth_cm: Mapped[int] = mapped_column(Integer, primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    moisture_pct: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(50))


class SoilTemperatureRow(Base):
    """One soil temperature reading. A TimescaleDB hypertable on observed_at (Phase 10 migration)."""

    __tablename__ = "soil_temperature_readings"

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fields.id", ondelete="CASCADE"), primary_key=True
    )
    depth_cm: Mapped[int] = mapped_column(Integer, primary_key=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    temperature_c: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(50))


class IrrigationRow(Base):
    """One watering event for a field. A TimescaleDB hypertable on observed_at (Phase 10 migration)."""

    __tablename__ = "irrigation_events"

    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fields.id", ondelete="CASCADE"), primary_key=True
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    applied_mm: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(50))


class WeatherRow(Base):
    """One hourly weather reading for a farm. A TimescaleDB hypertable on observed_at."""

    __tablename__ = "weather_readings"

    farm_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("farms.id", ondelete="CASCADE"), primary_key=True
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    temp_c: Mapped[float] = mapped_column(Float)
    rain_mm: Mapped[float] = mapped_column(Float)
    humidity_pct: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(50))


class BatchAnswerRow(Base):
    """One field's answer from the nightly batch, with what Claude was sent and what it cost.

    A row is written as pending when the batch is submitted, and finished when collect reads the
    result. Rows are the only copy: the batch writes no files.
    """

    __tablename__ = "batch_answers"
    __table_args__ = (UniqueConstraint("field_id", "batch_id", name="uq_batch_answers_field_batch"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("fields.id", ondelete="CASCADE"), index=True
    )
    batch_id: Mapped[str] = mapped_column(String(100), index=True)
    status: Mapped[str] = mapped_column(String(10))  # pending, saved or failed
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    model: Mapped[str] = mapped_column(String(100))
    field_context: Mapped[str] = mapped_column(Text)  # the text Claude was sent for this field
    summary: Mapped[str | None] = mapped_column(Text)
    urgency: Mapped[str | None] = mapped_column(String(10))
    confidence: Mapped[str | None] = mapped_column(String(10))
    actions: Mapped[list | None] = mapped_column(JSONB)
    data_gaps: Mapped[list | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_write_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float | None] = mapped_column(Float)
