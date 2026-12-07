"""Unit tests for the vectorization repository state machine."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.modules.vectorization.models import JobStatus, VectorizationJob
from src.modules.vectorization.repository import (
    DEFAULT_LEASE_DURATION,
    MAX_ATTEMPTS,
    AbstractVectorizationRepository,
)


class InMemoryVectorizationRepository(AbstractVectorizationRepository):
    """In-memory test double verifying state transitions and locking semantics."""

    def __init__(self) -> None:
        self.jobs: dict[int, VectorizationJob] = {}

    async def claim_batch(
        self,
        worker_id: str,
        batch_size: int = 10,
        lease_duration: timedelta = DEFAULT_LEASE_DURATION,
    ) -> list[VectorizationJob]:
        """Claims up to ``batch_size`` eligible jobs and marks them PROCESSING."""
        now = datetime.now(UTC)
        claimed: list[VectorizationJob] = []

        for job in self.jobs.values():
            if len(claimed) >= batch_size:
                break
            # Note: handle the Enum `.value` correctly
            if job.status.value in ("PENDING", "RETRYABLE") and job.attempt_count < MAX_ATTEMPTS:
                job.status = JobStatus.PROCESSING
                job.worker_id = worker_id
                job.claimed_at = now
                job.heartbeat_at = now
                job.lease_until = now + lease_duration
                job.attempt_count += 1
                claimed.append(job)

        return claimed

    async def renew_lease(
        self,
        job_id: int,
        worker_id: str,
        extension: timedelta = DEFAULT_LEASE_DURATION,
    ) -> bool:
        """Extends the lease for a job owned by ``worker_id`` if still PROCESSING."""
        job = self.jobs.get(job_id)
        if job and job.worker_id == worker_id and job.status.value == "PROCESSING":
            now = datetime.now(UTC)
            job.heartbeat_at = now
            job.lease_until = now + extension
            return True
        return False

    async def reclaim_expired_leases(self) -> int:
        """Returns expired PROCESSING jobs to PENDING and reports how many were swept."""
        now = datetime.now(UTC)
        count = 0
        for job in self.jobs.values():
            if (
                job.status.value == "PROCESSING"
                and job.lease_until
                and job.lease_until < now
                and job.attempt_count < MAX_ATTEMPTS
            ):
                job.status = JobStatus.PENDING
                job.worker_id = None
                job.lease_until = None
                job.error_category = "worker_lease_expired"
                count += 1
        return count

    async def mark_succeeded(self, job_id: int) -> None:
        """Marks a job SUCCEEDED and releases its lease."""
        job = self.jobs[job_id]
        job.status = JobStatus.SUCCEEDED
        job.worker_id = None
        job.lease_until = None

    async def mark_failed(
        self, job_id: int, error_category: str, error_detail: dict, retryable: bool
    ) -> None:
        """Records the failure and transitions to RETRYABLE or FAILED."""
        job = self.jobs[job_id]
        job.status = JobStatus.RETRYABLE if retryable else JobStatus.FAILED
        job.error_category = error_category
        job.error_detail = error_detail
        job.worker_id = None
        job.lease_until = None


@pytest.fixture
def repo_with_jobs() -> InMemoryVectorizationRepository:
    """Returns a repository seeded with pending, expired-lease, and exhausted jobs."""
    repo = InMemoryVectorizationRepository()
    now = datetime.now(UTC)

    # 1. Normal pending job
    j1 = VectorizationJob(
        id=1,
        public_id=uuid4(),
        document_version_id="2501.00001v1",
        parse_artifact_hash="hash_1",
        index_profile_id="bge-m3-hybrid-v1",
        target_collection="arxiv_hybrid_v1",
        status=JobStatus.PENDING,
        attempt_count=0,
        created_at=now,
    )
    # 2. Expired lease job
    j2 = VectorizationJob(
        id=2,
        public_id=uuid4(),
        document_version_id="2501.00002v1",
        parse_artifact_hash="hash_2",
        index_profile_id="bge-m3-hybrid-v1",
        target_collection="arxiv_hybrid_v1",
        status=JobStatus.PROCESSING,
        worker_id="crashed-worker-01",
        lease_until=now - timedelta(minutes=5),
        attempt_count=1,
        created_at=now,
    )
    # 3. Exhausted attempts job
    j3 = VectorizationJob(
        id=3,
        public_id=uuid4(),
        document_version_id="2501.00003v1",
        parse_artifact_hash="hash_3",
        index_profile_id="bge-m3-hybrid-v1",
        target_collection="arxiv_hybrid_v1",
        status=JobStatus.RETRYABLE,
        attempt_count=3,
        created_at=now,
    )

    repo.jobs[j1.id] = j1
    repo.jobs[j2.id] = j2
    repo.jobs[j3.id] = j3
    return repo


@pytest.mark.asyncio
async def test_claim_batch_success(  # pylint: disable=redefined-outer-name
    repo_with_jobs: InMemoryVectorizationRepository,
):
    """A single PENDING job is claimed while the expired PROCESSING job is skipped."""
    claimed = await repo_with_jobs.claim_batch(worker_id="worker-node-1", batch_size=5)

    # Only j1 is eligible: j2 is expired but still PROCESSING until the sweeper runs.
    assert len(claimed) == 1
    job = claimed[0]
    assert job.document_version_id == "2501.00001v1"
    assert job.status.value == "PROCESSING"
    assert job.worker_id == "worker-node-1"
    assert job.attempt_count == 1
    assert job.lease_until is not None


@pytest.mark.asyncio
async def test_reclaim_expired_leases(  # pylint: disable=redefined-outer-name
    repo_with_jobs: InMemoryVectorizationRepository,
):
    """After reclaiming, the expired job is claimable alongside the pending one."""
    reclaimed_count = await repo_with_jobs.reclaim_expired_leases()
    assert reclaimed_count == 1

    # Re-claim should now pick up the expired job
    claimed = await repo_with_jobs.claim_batch(worker_id="worker-node-2", batch_size=5)
    assert len(claimed) == 2
    ids = [j.document_version_id for j in claimed]
    assert "2501.00002v1" in ids


@pytest.mark.asyncio
async def test_max_attempts_not_claimed(  # pylint: disable=redefined-outer-name
    repo_with_jobs: InMemoryVectorizationRepository,
):
    """A RETRYABLE job that hit MAX_ATTEMPTS is never claimed."""
    claimed = await repo_with_jobs.claim_batch(worker_id="worker-node-1", batch_size=10)
    claimed_doc_ids = [j.document_version_id for j in claimed]

    # j3 has attempt_count == 3, must not be claimed
    assert "2501.00003v1" not in claimed_doc_ids
