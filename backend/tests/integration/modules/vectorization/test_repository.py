"""Integration tests for the Vectorization repository concurrency."""

import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete

from src.infrastructure.postgres.session import get_db_session, init_db
from src.modules.vectorization.models import JobStatus, VectorizationJob
from src.modules.vectorization.repository import SqlAlchemyVectorizationRepository


@pytest.fixture(autouse=True)
async def setup_test_db():
    """Ensures the test database is initialized before tests run."""
    # Matches the db-test service from docker-compose.yml
    test_db_url = os.environ.get(
        "DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5434/app_db_test"
    )
    await init_db(test_db_url)

    # Clean slate before the test
    async for session in get_db_session():
        await session.execute(delete(VectorizationJob))
        await session.commit()

    yield

    # Teardown after the test
    async for session in get_db_session():
        await session.execute(delete(VectorizationJob))
        await session.commit()


@pytest.mark.asyncio
async def test_concurrent_claim_batch_avoids_collisions():
    """
    Proves that FOR UPDATE SKIP LOCKED prevents concurrent workers
    from claiming the same documents during a race condition.
    """
    # 1. Seed 5 pending jobs
    async for session in get_db_session():
        now = datetime.now(UTC)
        jobs = [
            VectorizationJob(
                public_id=uuid4(),
                document_version_id=f"2501.000{i}v1",
                parse_artifact_hash=f"hash_{i}",
                index_profile_id="test-profile",
                target_collection="test-collection",
                status=JobStatus.PENDING,
                created_at=now,
            )
            for i in range(5)
        ]
        session.add_all(jobs)
        await session.commit()

    # 2. Define a worker routine that uses its own independent DB session
    async def worker_claim(worker_id: str, batch_size: int):
        async for worker_session in get_db_session():
            repo = SqlAlchemyVectorizationRepository(worker_session)
            claimed = await repo.claim_batch(worker_id=worker_id, batch_size=batch_size)
            # Extract IDs before the session closes
            return [job.id for job in claimed]

    # 3. ACT: Fire two workers simultaneously, both asking for 5 jobs.
    # Without SKIP LOCKED, this would deadlock or result in overlapping claims.
    results = await asyncio.gather(
        worker_claim(worker_id="worker-A", batch_size=5),
        worker_claim(worker_id="worker-B", batch_size=5),
    )

    claimed_by_a = set(results[0])
    claimed_by_b = set(results[1])

    # 4. ASSERT: The 5 jobs should be split cleanly between the workers.
    total_claimed = len(claimed_by_a) + len(claimed_by_b)

    assert total_claimed == 5, f"Expected 5 total claims, got {total_claimed}"

    # The most critical assertion: No overlap whatsoever
    assert claimed_by_a.isdisjoint(claimed_by_b), (
        "Workers claimed overlapping jobs! SKIP LOCKED failed.\n"
        f"Worker A: {claimed_by_a}\nWorker B: {claimed_by_b}"
    )
