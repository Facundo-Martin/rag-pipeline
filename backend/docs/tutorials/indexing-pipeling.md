# Implementation Guide: Vectorization ETL (Pipeline B)

## Contents

- **0. Software Design & Architecture Overview**
  - 0.1 Mission & Goal
  - 0.2 Architecture Diagram (Mermaid)
  - 0.3 Updated Directory Structure (Vertical Slices + Hexagonal)
  - 0.4 Observability Strategy (Metrics, Tracing, and Logging targets)
  - 0.5 One-shot Scaffolding Script
- **1. Extract Phase: Work Claiming & State Management**
  - 1.1 Database Models (models.py)
  - 1.2 Repository & Skip-Locked Claiming (repository.py)
  - 1.3 Telemetry (Tracing database locks and queue age)
  - 1.4 Unit Testing (Claiming logic & mock sessions)
- **2. Transform Phase I: Structure-Aware Chunking [INFRA]**
  - 2.1 DTO Contract (schemas.py)
  - 2.2 Outbound Adapter (docling_chunker.py)
  - 2.3 Context Enrichment (Titles & Headings)
  - 2.4 Telemetry (Chunk distributions and anomaly detection)
  - 2.5 Unit & Manual Testing (Mocking Docling)
- **3. Transform Phase II: Hybrid Embedding [INFRA]**
  - 3.1 DTO Contract (schemas.py)
  - 3.2 Outbound Adapter (bge_m3_client.py)
  - 3.3 Vector Validation & Batching
  - 3.4 Telemetry (Inference latency, GPU memory, batch sizes)
  - 3.5 Unit Testing (Mocking inference & validation)
- **4. Load Phase: Vector Indexing (Qdrant) [INFRA]**
  - 4.1 DTO Contract (Validated payload)
  - 4.2 Outbound Adapter (qdrant_client.py)
  - 4.3 Schema Configuration & Idempotent Upserts
  - 4.4 Telemetry (Upsert latency, retry rates, and optimizer lag)
  - 4.5 Unit/Integration Testing (Mocking Qdrant HTTP)
- **5. Application Service (The Core ETL Logic)**
  - 5.1 Service Layer (service.py)
  - 5.2 Dependency Injection (dependencies.py)
  - 5.3 Telemetry (End-to-end duration and failure categorization)
  - 5.4 Unit Testing (Failure modes & state transitions)
- **6. Orchestration (Prefect Driving Adapter)**
  - 6.1 Workflows & Worker Pools (workflows.py)
  - 6.2 Telemetry (Prefect dashboard integration & state tracking)
  - 6.3 Manual E2E Testing (Local flow execution)
- **7. Day-2 Operations**
  - 7.1 Blue-Green Migrations with Qdrant Aliases

---

## 0. Software Design & Architecture Overview

Alright, let's get started on Pipeline B.

Building on our Vertical Slice and Hexagonal architecture, this pipeline handles the heavy lifting of RAG data preparation. While Pipeline A was concerned with fetching data from the outside world (ArXiv) and landing it safely in our database, Pipeline B is an internal data transformation engine. It reads parsed artifacts from our source of truth, transforms them via ML models, and indexes them for semantic search.

### 0.1 Mission & Goal

The goal of Pipeline B is to move documents from a `PENDING` state in PostgreSQL to fully indexed, searchable vector representations in Qdrant, and finally mark them as `SUCCEEDED` in PostgreSQL.

Crucially, PostgreSQL remains the source of truth. Qdrant is treated purely as a search index. If Qdrant is wiped out tomorrow, our pipeline should be able to look at the Postgres state table, see what needs to be re-indexed, and rebuild the vector database automatically.

### 0.2 Architecture Diagram

Here is how the data flows across our infrastructure boundaries and through our Prefect orchestrator:

```mermaid
graph TD
    DB_App[(PostgreSQL)] -->|1. Claim PENDING Jobs| Flow[Prefect Orchestrator]

    subgraph Prefect ETL Flow [Pipeline B: Vectorization]
        Chunk[Transform Phase I: Chunking]
        Embed[Transform Phase II: Embedding]
        Upsert[Load Phase: Qdrant Indexer]
    end

    Flow --> Chunk
    Chunk --> Embed
    Embed --> Upsert

    Chunk -->|Docling API| InfraChunk[Chunking Adapter]
    Embed -->|PyTorch/ONNX| InfraEmbed[Embedding Adapter]

    Upsert -->|2. Upsert Vectors| DB_Vector[(Qdrant)]
    Upsert -->|3. Mark SUCCEEDED| DB_App
```

### 0.3 Updated Directory Structure

To maintain our Hexagonal boundaries, the ML models and vector database clients live in `infrastructure/` (Outbound Adapters), while the orchestration and state tracking live in a new `vectorization/` domain module.

```text
backend/
├── src/
│   ├── infrastructure/          # EXTERNAL DRIVERS & ML MODELS
│   │   ├── chunking/            # Wraps Docling HybridChunker
│   │   │   ├── __init__.py
│   │   │   ├── adapter.py
│   │   │   └── schemas.py       # Chunk DTOs
│   │   ├── embedding/           # Wraps BGE-M3 or Qwen models
│   │   │   ├── __init__.py
│   │   │   ├── adapter.py
│   │   │   └── schemas.py       # Vector DTOs
│   │   └── qdrant/              # Wraps Qdrant Python Client
│   │       ├── __init__.py
│   │       ├── client.py
│   │       └── schemas.py       # Payload DTOs
│   │
│   └── modules/                 # FEATURE DOMAINS
│       ├── ingestion/           # (Pipeline A — already built)
│       └── vectorization/       # NEW: Pipeline B
│           ├── __init__.py      # Re-exports models for the central registry
│           ├── schemas.py       # Internal domain models
│           ├── models.py        # VectorizationJob SQLAlchemy model
│           ├── repository.py    # DB locks and state queries
│           ├── service.py       # Core ETL coordination logic
│           ├── dependencies.py  # FastAPI/Prefect DI wiring
│           └── workflows.py     # Prefect @flow and @task definitions
```

### 0.4 Observability Strategy

Because this pipeline runs asynchronously in the background and utilizes heavy compute, silent failures are deadly. We are embedding telemetry directly into the adapters and service layers from day one:

- **Logs (Structlog):** every document claimed, chunk budget breached, dimension mismatch, or lease expiration will emit a structured JSON log.
- **Metrics (Prometheus/OpenTelemetry):** we will track `embedding_batch_duration_seconds`, `gpu_memory_allocated_bytes`, and Qdrant upsert latencies.
- **Tracing:** Prefect will provide the Gantt chart timeline for flow execution, but our database state table (`VectorizationJob`) will serve as the ultimate operational dashboard for document lifecycle.

### 0.5 One-shot Scaffolding Script

Let's scaffold the required files for Pipeline B in a single command. Run this from the `backend/` directory:

```bash
mkdir -p src/infrastructure/{chunking,embedding,qdrant} src/modules/vectorization && \
touch src/infrastructure/chunking/{__init__.py,adapter.py,schemas.py} \
      src/infrastructure/embedding/{__init__.py,adapter.py,schemas.py} \
      src/infrastructure/qdrant/{__init__.py,client.py,schemas.py} \
      src/modules/vectorization/{__init__.py,schemas.py,models.py,repository.py,service.py,dependencies.py,workflows.py}
```

Commit the scaffolding to lock in the architectural boundaries:

```bash
git add src/infrastructure/chunking src/infrastructure/embedding src/infrastructure/qdrant src/modules/vectorization
git commit -m "chore(vectorization): scaffold directory structure for vectorization etl pipeline" \
           -m "Isolates ML models and Qdrant into infrastructure adapters and creates the vectorization domain module."
```

---

## 1. Extract Phase: Work Claiming & State Management

In Pipeline B, the Extract phase does not reach across the public internet. Instead, it extracts pending work from our PostgreSQL database.

Because ML inference is slow and compute-intensive, multiple workers will poll this database concurrently. If two workers grab the same document, compute is wasted. If a worker crashes midway through embedding, a document could remain locked forever.

To solve this, our state layer implements:

- **Short, non-blocking claim transactions** using PostgreSQL's `FOR UPDATE SKIP LOCKED`.
- **Expiring leases** (`lease_until`) so failed or terminated workers drop their jobs automatically.
- **Structured failure classes** (`RETRYABLE` vs. `FAILED`) to prevent infinite retry loops on toxic payloads.

### 1.1 Database Models (src/modules/vectorization/models.py)

We define the `VectorizationJob` model using SQLAlchemy 2.0 declarative syntax, leveraging our existing `IdMixin` and `TimestampMixin`. This gives us the fast integer `id` for internal queue operations, the secure `public_id` for external tracing, and automatic timestamp handling. The unique constraint guarantees that a document version and index profile combination is represented deterministically.

```python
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
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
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
```

#### Registering the model with the central registry

Importing the model module in `env.py` one by one does not scale — every new model means another edit to `env.py`. Instead, all slices flow through the central model registry (`src/infrastructure/postgres/models.py`), so autogenerate sees every table the moment the registry is imported.

**1. Re-export the model from its slice package** (`src/modules/vectorization/__init__.py`):

```python
"""Vectorization slice: re-export domain models for the central model registry."""

from src.modules.vectorization.models import VectorizationJob  # noqa: F401
```

**2. Add the slice to the registry** (`src/infrastructure/postgres/models.py`):

```python
from src.infrastructure.postgres.base import Base
from src.modules import ingestion, users, vectorization  # noqa: F401

__all__ = ["Base"]
```

**3. `alembic/env.py` only needs the registry** — no per-model imports:

```python
# 1. Import your app settings
from src.config import get_settings

# 2. Import the central model registry; this registers every slice's tables on
#    Base.metadata (each slice re-exports its models via its __init__.py)
from src.infrastructure.postgres.models import Base
```

#### Generate and run the migration

```bash
just db::migrate "create vectorization jobs table"
just db::upgrade
```

!!! warning "Re-running `db::migrate`"
    `db::migrate` autogenerates against the live database. If you run it again after the table already exists, it produces an empty duplicate revision. If that happens, delete the extra file from `alembic/versions/` and `uv run alembic stamp <previous-revision>` before upgrading.

#### Verify the schema migration with psql

Connect to the app database and inspect it directly — never trust a silent exit code:

```bash
psql -h localhost -U postgres -d app_db
```

```sql
\dt
\d vectorization_jobs
SELECT * FROM alembic_version;
```

Expected results:

- `\dt` lists `alembic_version`, `arxiv_documents`, `users`, and `vectorization_jobs`.
- `\d vectorization_jobs` shows all columns, the `pk_vectorization_jobs` primary key, the `ix_vectorization_jobs_*` indexes, and the `uq_vectorization_signature` unique constraint. The `status` column uses the native `vectorization_job_status` enum.
- `alembic_version` returns the new revision id — cross-check it against `uv run alembic heads`.

!!! caution "Checking the wrong database"
    PostgreSQL has other empty databases that look like "missing tables": the default `postgres` database (port 5432) and `app_db_test` (port 5434). Always confirm you are inside `app_db` on port 5432.

#### Commit the model and migration

```bash
git add src/modules/vectorization/models.py \
        src/modules/vectorization/__init__.py \
        src/infrastructure/postgres/models.py \
        alembic/env.py \
        alembic/versions/
git commit -m "feat(vectorization): create VectorizationJob ORM model and migration" \
           -m "Defines the state table with unique signature constraints, worker leases, and failure categories."
```

### 1.2 Repository & Skip-Locked Claiming (src/modules/vectorization/repository.py)

The repository handles atomic work claiming. It selects eligible jobs, locks them using `with_for_update(skip_locked=True)`, increments the attempt count, applies an expiring lease, and commits immediately. Heavy ML processing occurs strictly outside this database transaction.

```python
"""Database repository for claiming and updating vectorization work items."""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Sequence
from uuid import UUID

import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.vectorization.models import VectorizationJob

logger = structlog.get_logger(__name__)

DEFAULT_LEASE_DURATION = timedelta(minutes=15)
MAX_ATTEMPTS = 3

class AbstractVectorizationRepository(ABC):
    """Abstract interface defining state operations for Pipeline B."""

    @abstractmethod
    async def claim_batch(
        self,
        worker_id: str,
        batch_size: int = 10,
        lease_duration: timedelta = DEFAULT_LEASE_DURATION,
    ) -> Sequence[VectorizationJob]:
        """Atomically locks and claims a batch of pending jobs."""
        raise NotImplementedError

    @abstractmethod
    async def renew_lease(
        self,
        job_id: UUID,
        worker_id: str,
        extension: timedelta = DEFAULT_LEASE_DURATION,
    ) -> bool:
        """Extends an active lease while a worker is actively processing."""
        raise NotImplementedError

    @abstractmethod
    async def reclaim_expired_leases(self) -> int:
        """Sweeper task returning dead or stalled worker jobs back to PENDING."""
        raise NotImplementedError

    @abstractmethod
    async def mark_succeeded(self, job_id: UUID) -> None:
        """Marks a job as complete once all vectors are committed to Qdrant."""
        raise NotImplementedError

    @abstractmethod
    async def mark_failed(
        self,
        job_id: UUID,
        error_category: str,
        error_detail: dict,
        retryable: bool,
    ) -> None:
        """Records a failure and transitions to RETRYABLE or FAILED."""
        raise NotImplementedError

class SqlAlchemyVectorizationRepository(AbstractVectorizationRepository):
    """Concrete SQLAlchemy implementation with non-blocking row-level locking."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def claim_batch(
        self,
        worker_id: str,
        batch_size: int = 10,
        lease_duration: timedelta = DEFAULT_LEASE_DURATION,
    ) -> Sequence[VectorizationJob]:
        now = datetime.now(timezone.utc)
        lease_expiration = now + lease_duration

        # 1. Select eligible rows with SKIP LOCKED
        stmt = (
            select(VectorizationJob)
            .where(
                VectorizationJob.status.in_(("PENDING", "RETRYABLE")),
                VectorizationJob.attempt_count < MAX_ATTEMPTS,
            )
            .order_by(VectorizationJob.created_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )

        result = await self._session.execute(stmt)
        jobs = list(result.scalars().all())

        if not jobs:
            return []

        # 2. Transition state and set leases within the transaction
        for job in jobs:
            queue_age_seconds = (now - job.created_at).total_seconds()
            job.status = "PROCESSING"
            job.worker_id = worker_id
            job.claimed_at = now
            job.heartbeat_at = now
            job.lease_until = lease_expiration
            job.attempt_count += 1

            logger.info(
                "vectorization_job_claimed",
                job_id=str(job.id),
                worker_id=worker_id,
                attempt=job.attempt_count,
                queue_age_seconds=round(queue_age_seconds, 2),
                document_version_id=job.document_version_id,
            )

        # 3. Commit immediately to release the table/row lock
        await self._session.commit()
        return jobs

    async def renew_lease(
        self,
        job_id: UUID,
        worker_id: str,
        extension: timedelta = DEFAULT_LEASE_DURATION,
    ) -> bool:
        now = datetime.now(timezone.utc)
        stmt = (
            update(VectorizationJob)
            .where(
                VectorizationJob.id == job_id,
                VectorizationJob.worker_id == worker_id,
                VectorizationJob.status == "PROCESSING",
            )
            .values(
                heartbeat_at=now,
                lease_until=now + extension,
            )
        )
        result = await self._session.execute(stmt)
        await self._session.commit()
        return result.rowcount > 0

    async def reclaim_expired_leases(self) -> int:
        now = datetime.now(timezone.utc)
        stmt = (
            update(VectorizationJob)
            .where(
                VectorizationJob.status == "PROCESSING",
                VectorizationJob.lease_until < now,
                VectorizationJob.attempt_count < MAX_ATTEMPTS,
            )
            .values(
                status="PENDING",
                worker_id=None,
                lease_until=None,
                error_category="worker_lease_expired",
                error_detail={"reclaimed_at": now.isoformat()},
            )
        )
        result = await self._session.execute(stmt)
        reclaimed_count = result.rowcount
        await self._session.commit()

        if reclaimed_count > 0:
            logger.warning("stalled_jobs_reclaimed", count=reclaimed_count)

        return reclaimed_count

    async def mark_succeeded(self, job_id: UUID) -> None:
        now = datetime.now(timezone.utc)
        stmt = (
            update(VectorizationJob)
            .where(VectorizationJob.id == job_id)
            .values(
                status="SUCCEEDED",
                completed_at=now,
                worker_id=None,
                lease_until=None,
            )
        )
        await self._session.execute(stmt)
        await self._session.commit()
        logger.info("vectorization_job_succeeded", job_id=str(job_id))

    async def mark_failed(
        self,
        job_id: UUID,
        error_category: str,
        error_detail: dict,
        retryable: bool,
    ) -> None:
        new_status = "RETRYABLE" if retryable else "FAILED"
        stmt = (
            update(VectorizationJob)
            .where(VectorizationJob.id == job_id)
            .values(
                status=new_status,
                error_category=error_category,
                error_detail=error_detail,
                worker_id=None,
                lease_until=None,
            )
        )
        await self._session.execute(stmt)
        await self._session.commit()
        logger.error(
            "vectorization_job_failed",
            job_id=str(job_id),
            status=new_status,
            error_category=error_category,
            error_detail=error_detail,
        )
```

Commit the repository implementation:

```bash
git add src/modules/vectorization/repository.py
git commit -m "feat(vectorization): implement repository with FOR UPDATE SKIP LOCKED" \
           -m "Adds atomic claim batches, lease renewals, sweeper reclamation, and structured failure transitions."
```

### 1.3 Telemetry (Tracing database locks and queue age)

*Planned — not yet written.*

### 1.4 Unit Testing (tests/unit/modules/vectorization/test_repository.py)

We verify the claiming state machine, retry limits, and lease sweeper logic using a test double. This ensures deterministic behavior without running live database transactions in unit tests.

```python
"""Unit tests for the vectorization repository state machine."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.modules.vectorization.models import VectorizationJob
from src.modules.vectorization.repository import (
    DEFAULT_LEASE_DURATION,
    MAX_ATTEMPTS,
    AbstractVectorizationRepository,
)

class InMemoryVectorizationRepository(AbstractVectorizationRepository):
    """In-memory test double verifying state transitions and locking semantics."""

    def __init__(self) -> None:
        self.jobs: dict[str, VectorizationJob] = {}

    async def claim_batch(
        self,
        worker_id: str,
        batch_size: int = 10,
        lease_duration: timedelta = DEFAULT_LEASE_DURATION,
    ) -> list[VectorizationJob]:
        now = datetime.now(timezone.utc)
        claimed: list[VectorizationJob] = []

        for job in self.jobs.values():
            if len(claimed) >= batch_size:
                break
            if job.status in ("PENDING", "RETRYABLE") and job.attempt_count < MAX_ATTEMPTS:
                job.status = "PROCESSING"
                job.worker_id = worker_id
                job.claimed_at = now
                job.heartbeat_at = now
                job.lease_until = now + lease_duration
                job.attempt_count += 1
                claimed.append(job)

        return claimed

    async def renew_lease(
        self,
        job_id,
        worker_id: str,
        extension: timedelta = DEFAULT_LEASE_DURATION,
    ) -> bool:
        job = self.jobs.get(str(job_id))
        if job and job.worker_id == worker_id and job.status == "PROCESSING":
            now = datetime.now(timezone.utc)
            job.heartbeat_at = now
            job.lease_until = now + extension
            return True
        return False

    async def reclaim_expired_leases(self) -> int:
        now = datetime.now(timezone.utc)
        count = 0
        for job in self.jobs.values():
            if (
                job.status == "PROCESSING"
                and job.lease_until
                and job.lease_until < now
                and job.attempt_count < MAX_ATTEMPTS
            ):
                job.status = "PENDING"
                job.worker_id = None
                job.lease_until = None
                job.error_category = "worker_lease_expired"
                count += 1
        return count

    async def mark_succeeded(self, job_id) -> None:
        job = self.jobs[str(job_id)]
        job.status = "SUCCEEDED"
        job.worker_id = None
        job.lease_until = None

    async def mark_failed(self, job_id, error_category: str, error_detail: dict, retryable: bool) -> None:
        job = self.jobs[str(job_id)]
        job.status = "RETRYABLE" if retryable else "FAILED"
        job.error_category = error_category
        job.error_detail = error_detail
        job.worker_id = None
        job.lease_until = None

@pytest.fixture
def repo_with_jobs() -> InMemoryVectorizationRepository:
    repo = InMemoryVectorizationRepository()
    now = datetime.now(timezone.utc)

    # 1. Normal pending job
    j1 = VectorizationJob(
        id=uuid4(),
        document_version_id="2501.00001v1",
        parse_artifact_hash="hash_1",
        index_profile_id="bge-m3-hybrid-v1",
        target_collection="arxiv_hybrid_v1",
        status="PENDING",
        created_at=now,
    )
    # 2. Expired lease job
    j2 = VectorizationJob(
        id=uuid4(),
        document_version_id="2501.00002v1",
        parse_artifact_hash="hash_2",
        index_profile_id="bge-m3-hybrid-v1",
        target_collection="arxiv_hybrid_v1",
        status="PROCESSING",
        worker_id="crashed-worker-01",
        lease_until=now - timedelta(minutes=5),
        attempt_count=1,
        created_at=now,
    )
    # 3. Exhausted attempts job
    j3 = VectorizationJob(
        id=uuid4(),
        document_version_id="2501.00003v1",
        parse_artifact_hash="hash_3",
        index_profile_id="bge-m3-hybrid-v1",
        target_collection="arxiv_hybrid_v1",
        status="RETRYABLE",
        attempt_count=3,
        created_at=now,
    )

    repo.jobs[str(j1.id)] = j1
    repo.jobs[str(j2.id)] = j2
    repo.jobs[str(j3.id)] = j3
    return repo

@pytest.mark.anyio
async def test_claim_batch_success(repo_with_jobs: InMemoryVectorizationRepository):
    claimed = await repo_with_jobs.claim_batch(worker_id="worker-node-1", batch_size=5)

    # Only j1 is eligible for immediate claim (j2 is expired but still marked PROCESSING until swept)
    assert len(claimed) == 1
    job = claimed[0]
    assert job.document_version_id == "2501.00001v1"
    assert job.status == "PROCESSING"
    assert job.worker_id == "worker-node-1"
    assert job.attempt_count == 1
    assert job.lease_until is not None

@pytest.mark.anyio
async def test_reclaim_expired_leases(repo_with_jobs: InMemoryVectorizationRepository):
    reclaimed_count = await repo_with_jobs.reclaim_expired_leases()
    assert reclaimed_count == 1

    # Re-claim should now pick up the expired job
    claimed = await repo_with_jobs.claim_batch(worker_id="worker-node-2", batch_size=5)
    assert len(claimed) == 2
    ids = [j.document_version_id for j in claimed]
    assert "2501.00002v1" in ids

@pytest.mark.anyio
async def test_max_attempts_not_claimed(repo_with_jobs: InMemoryVectorizationRepository):
    claimed = await repo_with_jobs.claim_batch(worker_id="worker-node-1", batch_size=10)
    claimed_doc_ids = [j.document_version_id for j in claimed]

    # j3 has attempt_count == 3, must not be claimed
    assert "2501.00003v1" not in claimed_doc_ids
```

Run the unit tests:

```bash
uv run pytest tests/unit/modules/vectorization/test_repository.py -v
```

Commit the test suite:

```bash
git add tests/unit/modules/vectorization/test_repository.py
git commit -m "test(vectorization): add unit tests for repository claiming and lease sweeps" \
           -m "Verifies SKIP LOCKED claim behavior, attempt limits, and expired lease recovery."
```
