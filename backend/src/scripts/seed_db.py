"""Seed local development data in an idempotent way."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy import select

from src.config import get_settings
from src.infrastructure.postgres.session import close_db, get_db_session, init_db
from src.modules.ingestion.models import ArxivDocument
from src.modules.users.repository import SqlAlchemyUserRepository
from src.modules.users.schemas import UserCreate
from src.modules.users.service import UserService

DEMO_USER_EMAIL = "demo@example.com"
# Local development seed only.
DEMO_USER_PASSWORD = "DemoPass123"  # nosec B105

SAMPLE_DOCUMENTS: list[dict[str, object]] = [
    {
        "arxiv_id": "2401.00001v1",
        "title": "Agentic RAG: A Demo Paper for Local Development",
        "summary": "Sample arXiv record used to make local query and retrieval flows testable.",
        "markdown_content": "# Agentic RAG\n\nThis is seeded demo content for local development.",
        "authors": ["Ada Lovelace", "Grace Hopper"],
        "categories": ["cs.AI", "cs.CL"],
        "pdf_url": "https://arxiv.org/pdf/2401.00001v1.pdf",
        "published_date": datetime(2024, 1, 1, tzinfo=UTC),
    },
    {
        "arxiv_id": "2401.00002v1",
        "title": "Retrieval-Augmented Generation with Vector Databases",
        "summary": "Sample arXiv record demonstrating seeded ingestion metadata.",
        "markdown_content": "# RAG with Vector Databases\n\nSeeded content for local smoke tests.",
        "authors": ["Alan Turing"],
        "categories": ["cs.IR"],
        "pdf_url": "https://arxiv.org/pdf/2401.00002v1.pdf",
        "published_date": datetime(2024, 1, 2, tzinfo=UTC),
    },
]


async def _seed_demo_user() -> str:
    async for session in get_db_session():
        service = UserService(SqlAlchemyUserRepository(session))
        existing = await service.repo.get_by_email(DEMO_USER_EMAIL)
        if existing is not None:
            return f"user_exists:{DEMO_USER_EMAIL}"
        await service.register_user(UserCreate(email=DEMO_USER_EMAIL, password=DEMO_USER_PASSWORD))
        return f"user_created:{DEMO_USER_EMAIL}"
    raise RuntimeError("Database session unavailable")


async def _seed_documents() -> list[str]:
    results: list[str] = []
    async for session in get_db_session():
        for payload in SAMPLE_DOCUMENTS:
            arxiv_id = str(payload["arxiv_id"])
            existing = await session.scalar(
                select(ArxivDocument).where(ArxivDocument.arxiv_id == arxiv_id)
            )
            if existing is not None:
                results.append(f"document_exists:{arxiv_id}")
                continue
            session.add(ArxivDocument(**payload))
            results.append(f"document_created:{arxiv_id}")
        await session.commit()
        return results
    raise RuntimeError("Database session unavailable")


async def seed() -> None:
    """Seed the demo user and sample documents, printing one status line per record."""
    settings = get_settings()
    await init_db(settings.database_url)
    try:
        user_result = await _seed_demo_user()
        document_results = await _seed_documents()
        for line in [user_result, *document_results]:
            print(line)
    finally:
        await close_db()


def main() -> None:
    """Run the seed coroutine (CLI entry point)."""
    asyncio.run(seed())


if __name__ == "__main__":
    main()
