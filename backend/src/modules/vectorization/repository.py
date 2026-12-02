"""Database repository for claiming and updating vectorization work items."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import structlog
from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.vectorization.models import JobStatus, VectorizationJob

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
        job_id: int,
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
    async def mark_succeeded(self, job_id: int) -> None:
        """Marks a job as complete once all vectors are committed to Qdrant."""
        raise NotImplementedError

    @abstractmethod
    async def mark_failed(
        self,
        job_id: int,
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
        now = datetime.now(UTC)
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
            job.status = JobStatus.PROCESSING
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
        job_id: int,
        worker_id: str,
        extension: timedelta = DEFAULT_LEASE_DURATION,
    ) -> bool:
        now = datetime.now(UTC)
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
        result = cast(CursorResult[Any], await self._session.execute(stmt))
        await self._session.commit()
        return result.rowcount > 0

    async def reclaim_expired_leases(self) -> int:
        now = datetime.now(UTC)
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
        result = cast(CursorResult[Any], await self._session.execute(stmt))
        reclaimed_count = result.rowcount
        await self._session.commit()

        if reclaimed_count > 0:
            logger.warning("stalled_jobs_reclaimed", count=reclaimed_count)

        return reclaimed_count

    async def mark_succeeded(self, job_id: int) -> None:
        now = datetime.now(UTC)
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
        job_id: int,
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
