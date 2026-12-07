"""Database models for tracking vectorization ETL state and worker leases."""

import enum
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.postgres.base import Base, IdMixin, TimestampMixin


class JobStatus(str, enum.Enum):
    """Strict state machine phases for the Vectorization pipeline."""

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    RETRYABLE = "RETRYABLE"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class VectorizationJob(Base, IdMixin, TimestampMixin):
    """SQLAlchemy model managing the state machine and worker claims for Pipeline B."""

    __tablename__ = "vectorization_jobs"

    # Provenance and profile identity
    document_version_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    parse_artifact_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    index_profile_id: Mapped[str] = mapped_column(String(100), nullable=False)
    target_collection: Mapped[str] = mapped_column(String(100), nullable=False)

    # State machine and worker ownership using Native Postgres ENUM
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="vectorization_job_status", native_enum=True),
        nullable=False,
        default=JobStatus.PENDING,
        index=True,
    )
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Leases and scheduling
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Diagnostic metadata
    error_category: Mapped[str | None] = mapped_column(String(50), nullable=True)
    error_detail: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Business timestamp (distinct from TimestampMixin's updated_at)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "document_version_id",
            "parse_artifact_hash",
            "index_profile_id",
            "target_collection",
            name="uq_vectorization_signature",
        ),
    )

    def __repr__(self) -> str:
        return f"<VectorizationJob {self.document_version_id} [{self.status.value}]>"
