Note: I was very frustrated with Gemini since it was not breaking down the process for me, so I talked with Perplexity and asked it for a prompt to paste into any LLM to get an accurate representation of what a vectorization pipeline may look like.

The prompt is the following:

I’m designing an embeddings ingestion pipeline for documents. I do not want a full RAG architecture and I do not want query-time retrieval, reranking, generation, prompting, citations, or application/UI concerns.

Create a concise, implementation-oriented file-tree map of the core concepts involved in turning source documents into embedded, searchable chunk records.

The tree must have only 3 to 5 top-level categories. It should follow the real ingestion sequence and avoid overwhelming detail.

The results produced were much much better:

Vectorization Pipeline (Pipeline B)
│
├── Executive summary
│
├── 1. Document preparation
│ ├── 1.1 Source selection and loading
│ ├── 1.2 Structured content extraction
│ ├── 1.3 Normalization and canonical serialization
│ ├── 1.4 Source document versioning
│ └── 1.5 References
│
├── 2. Chunking
│ ├── 2.1 Chunking strategy overview
│ ├── 2.2 Splitter selection
│ ├── 2.3 Token budget and chunk sizing
│ ├── 2.4 Structure preservation
│ ├── 2.5 Chunk context construction
│ ├── 2.6 Chunk metadata construction
│ └── 2.7 References
│
├── 3. Embedding
│ ├── 3.1 Embedding representation
│ ├── 3.2 Embedding model and tokenizer selection
│ ├── 3.3 Embedding generation and batching
│ ├── 3.4 Vector normalization and validation
│ ├── 3.5 Embedding model versioning
│ └── 3.6 References
│
├── 4. Indexing and storage
│ ├── 4.1 Canonical chunk records
│ ├── 4.2 Vector collection and schema
│ ├── 4.3 Vector point IDs and idempotent upserts
│ ├── 4.4 Payload metadata and filter indexes
│ ├── 4.5 Reindexing, updates, and deletion
│ └── 4.6 References
│
└── 5. Orchestration and state management
├── 5.1 Flow and task composition
├── 5.2 Work discovery, claiming, and concurrency
├── 5.3 Per-document processing state
├── 5.4 Retries, failure handling, and recovery
├── 5.5 Batch checkpoints and observability
├── 5.6 Pipeline versioning and migrations
└── 5.7 References

Without further ado, let's get f\*cking started…

Research: Vectorization Pipeline (Pipeline B)

0. Introduction

0.1 Mission & Scope

The goal of a vectorization ETL pipeline is to transform a corpus of parsed, well-structured documents into accurate, highly queryable vector embeddings for a Retrieval-Augmented Generation (RAG) system.

We assume an upstream ingestion process has already extracted raw documents and persisted them as lossless JSON artifacts. This phase fetches those documents, semantically chunks them, generates embeddings, and loads them into a vector database.

This phase is responsible for:

Fetching those canonical JSON documents and their metadata.

Chunking them into semantically coherent units that respect document structure.

Generating embeddings (dense, and optionally sparse) for each chunk using a chosen model.

Loading the resulting vectors and metadata into a vector database in an idempotent, concurrent, and observable way.

This document provides a practical, production-oriented framework for designing and operating this pipeline. The principles here apply regardless of specific libraries (LangChain, LlamaIndex, Docling, Qdrant, Milvus, etc.) and are intended to help you avoid common failure modes in real-world RAG systems.

0.2 Common Industry Challenges

Vectorization pipelines are a major source of “garbage in, garbage out” failures in RAG. Many systems underperform not because the LLM is weak, but because the ingestion pipeline destroys semantic structure before data ever reaches the vector index.

Engineering reports, benchmarks, and post-mortems consistently highlight three recurring failure modes:

Chunking blindness
Blindly slicing text by character or token limits severs tables from headers, equations from their definitions, and sections from their context. The resulting chunks are semantically ambiguous, which directly harms retrieval quality and increases hallucination risk.

Context loss
Isolated chunks such as “This method showed a 20% improvement” are useless to a retrieval system if they lack metadata or surrounding text to resolve what “this method” or “the baseline” refers to. Without explicit context, embeddings conflate unrelated passages and retrieval becomes noisy.

State management failures
Without strict idempotency and version tracking, document updates cause duplicate vectors, wasted GPU/compute runs, and inconsistent indexes. Workers may reprocess the same document, create conflicting point IDs, or leave orphaned vectors behind when documents are updated or deleted.

These issues are amplified in production settings with large corpora, frequent updates, and multiple concurrent workers. A well-structured pipeline explicitly addresses each of these risks through design, not ad-hoc scripts.

0.3 Problem Decomposition

When a RAG system fails to retrieve the right passage, the root cause is rarely obvious. If the ingestion pipeline is a monolithic script with tangled logic, diagnosing whether a failure stems from poor chunk boundaries, parsing artifacts, weak embeddings, or indexing bugs becomes nearly impossible.

A more robust approach is to decompose the vectorization pipeline into clear, modular stages with well-defined contracts. This creates explicit failure boundaries and makes debugging systematic rather than guesswork.

A practical 6-stage taxonomy:

Vectorization Pipeline
│
├── 1. Document preparation
│ ├── 1.1 Source selection, artifact loading, and work claiming
│ ├── 1.2 Canonical parsed-document loading
│ ├── 1.3 Canonical serialization and derived-text normalization
│ └── 1.4 Source document versioning
│
├── 2. Chunking
│ ├── 2.1 Chunking strategy overview
│ ├── 2.2 Splitter selection
│ ├── 2.3 Token budget and chunk sizing
│ ├── 2.4 Structure preservation
│ ├── 2.5 Chunk context construction
│ ├── 2.6 Chunk metadata and Deterministic IDs
│ └── 2.7 Chunking evaluation and selection
│
├── 3. Embedding
│ ├── 3.1 Embedding representation
│ ├── 3.2 Embedding model and tokenizer selection
│ ├── 3.3 Embedding generation and batching
│ ├── 3.4 Vector normalization and validation
│ └── 3.5 Embedding model versioning
│
├── 4. Indexing and storage
│ ├── 4.1 Canonical chunk records
│ ├── 4.2 Vector collection and schema
│ ├── 4.3 Vector point IDs and idempotent upserts
│ ├── 4.4 Payload metadata and filter indexes
│ └── 4.5 Reindexing, updates, and deletion
│
├── 5. Orchestration and state management
│ ├── 5.1 Flow and task composition
│ ├── 5.2 Work discovery, claiming, and concurrency
│ ├── 5.3 Per-document processing state
│ ├── 5.4 Retries, failure handling, and recovery
│ ├── 5.5 Batch checkpoints
│ └── 5.6 Pipeline versioning and migrations
│
└── 6. Observability and telemetry
├── 6.1 Chunk inspection and tracing
├── 6.2 Embedding latency and GPU utilization
├── 6.3 Vector database indexing metrics
└── 6.4 Drift and anomaly detection

Observability is a first-class concern, not an afterthought. Each stage should emit structured logs, metrics, and traces that allow engineers to reconstruct how a specific chunk was produced and why a query succeeded or failed.

0.4 Success Criteria

A vectorization ETL pipeline is considered successful and production-ready when it achieves the following:

Structural integrity
Complex scientific layouts (tables, code blocks, mathematical equations, nested sections) are preserved and never blindly severed during chunking. Retrieved chunks remain interpretable by both humans and LLMs.

Idempotency
The pipeline tracks exact document and configuration hashes (parse artifact, chunker profile, embedding profile, target collection). Re-running the pipeline on an unchanged document costs zero additional compute and creates zero duplicate vectors.

Concurrent throughput
Multiple workers can claim batches and process computationally heavy embeddings in parallel without causing database locks, memory bottlenecks, or inconsistent state. Work claiming uses safe patterns (e.g., row-level locks with SKIP LOCKED or equivalent) to avoid contention.

Observability
Engineers can trace any vector back to its source document, chunking configuration, and embedding model version. Latency, error rates, and drift are monitored, and anomalies (e.g., sudden changes in chunk size distribution or embedding statistics) are detectable.

These criteria map directly to the challenges in Section 0.2: structural integrity addresses chunking blindness and context loss; idempotency and concurrency address state management failures; observability enables systematic debugging and continuous improvement.

0.5 Testing & Validation

Testing a vectorization pipeline does not require deep academic metrics from day one; it starts with practical engineering validation.

Visual inspection
Can a human read an isolated chunk and understand what it’s about? If a chunk looks like broken gibberish (e.g., half a table, an equation without context, a sentence fragment with unresolved references), it will behave similarly for an LLM. Spot-checking raw chunk outputs is a fast way to catch catastrophic chunking bugs.

Offline retrieval testing
Before deploying, set up a small test harness: for example, 20 source papers and 50 realistic questions that engineers or users might ask. Run the pipeline and perform a simple check: did the system actually fetch the paragraph or section containing the answer?

If it consistently misses the evidence, your chunking strategy, context construction, or embedding representation likely needs adjustment before you invest in LLM generation logic.

This “does it find the needle?” test is more important than sophisticated generation metrics in early iterations.

Quantitative metrics (next step)
Once the basic harness passes, teams typically add quantitative metrics such as recall@k, mean reciprocal rank (MRR), or nDCG to track improvements systematically and compare chunking/embedding configurations.

This pragmatic approach ensures you fix the biggest problems first (structure and context) before optimizing finer details.

0.6 Engineering Prioritization & Sensitivity Decomposition

Not all architectural decisions in a vectorization pipeline have equal impact on end-to-end RAG performance. Some “knobs” dominate retrieval quality; others mostly affect infrastructure, cost, or developer experience.

The following breakdown ranks pipeline components by their downstream sensitivity, based on common patterns in RAG engineering, embedding benchmark literature, and contextual retrieval research.

Feature / Decision

Priority

Impact on RAG System

Chunking strategy & structure

Critical

Determines whether context is logically coherent. Severing tables, equations, or section headers guarantees semantically ambiguous chunks and increases hallucination risk. Structure-aware chunking consistently outperforms naive fixed-size splitting in retrieval benchmarks.

Embedding representation

Critical

Dense vs. hybrid (dense + sparse). Determines whether exact terminology, acronyms, and math symbols can be retrieved accurately. Dense-only vectors often underperform on keyword-heavy, technical queries; hybrid representations add lexical signals that improve exact-match retrieval.

Chunk contextualization

High

Prepending metadata (e.g., title, section path) disambiguates isolated chunks (e.g., resolving what “this method” refers to). Anthropic’s “Contextual Retrieval” guidance shows that adding context to chunks can substantially reduce retrieval failure rates (reported up to ~49% in top-k failure metrics in their examples).

Embedding model selection

Medium

Upgrading models yields incremental semantic gains, provided the pipeline allows easy versioning and swappability. Model choice matters, but its impact is bounded by chunking and representation decisions.

Splitter / chunker tooling

Medium

The specific library (e.g., Docling vs. LlamaIndex vs. LangChain) is an execution detail for the chosen chunking strategy. Tooling affects ergonomics and features, not the fundamental retrieval math.

Vector database selection

Low

Choosing between Qdrant, Milvus, Pinecone, etc. primarily affects infrastructure, latency, feature set (filters, hybrid search, sparse vectors), and DevOps. It has limited impact on the core retrieval quality determined by embeddings and chunking.

Key takeaways:

Chunking and representation are the big levers. Investing effort here (structure-aware chunking, hybrid embeddings, context enrichment) yields the largest gains in retrieval quality.

Model upgrades are secondary. Switching from one strong embedding model to another helps, but cannot fix fundamentally broken chunk boundaries or missing context.

Vector DB choice is mostly infra. It matters for scale, latency, and features, but not for the core semantic matching problem.

This prioritization helps teams avoid spending weeks tuning database parameters while ignoring the fact that their chunks are semantically incoherent.

1. Document preparation

Document preparation bridges the gap between raw document ingestion and downstream chunking. Since upstream processes (Pipeline A) have already extracted the PDFs into structured, versioned Docling JSON artifacts, this phase does not parse original PDFs or immediately produce embeddings.

This phase is responsible for:

Identifying the correct parsed artifact from upstream ingestion.

Claiming the document safely for processing without concurrent worker collisions.

Validating the artifact's structural identity and schema.

Exposing a stable, structured representation to the downstream chunking stage.

The fundamental design decision is to treat the parsed document as an immutable, versioned artifact. This gives the vectorization process a stable input and allows us to distinguish upstream document changes from downstream changes to chunking, embedding, or indexing configuration.

A useful mental model is:

Plaintext

Source document version
|
v
Canonical parsed artifact
|
+--> artifact hash
|
v
Index profile
(parser-independent chunker + embedding + collection configuration)
|
v
Vectorization work item

Pipeline B should be reproducible from the canonical artifact and the selected index profile. If either changes, the system should be able to explain why reprocessing is required.

1.1 Source selection and work claiming

In order to scale processing across multiple concurrent workers without wasting GPU compute on duplicate jobs, we must coordinate work assignment. Before a worker even attempts to download or load a massive document into memory, it must explicitly claim the rights to process it.

One way to handle this is by creating a VectorizationState table in PostgreSQL that manages job orchestration by tracking a few core fields: the document's version ID, the exact hashes of the artifact and chunking profile, and the current processing status.

Python

from datetime import datetime, timezone
from sqlalchemy import (
CheckConstraint,
Column,
DateTime,
Integer,
String,
UniqueConstraint,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class VectorizationState(Base):
**tablename** = "vectorization_state"

    id = Column(Integer, primary_key=True)

    document_version_id = Column(String, index=True, nullable=False)
    parse_artifact_hash = Column(String, nullable=False)
    chunker_profile_hash = Column(String, nullable=False)
    embedding_profile_hash = Column(String, nullable=False)
    target_collection = Column(String, nullable=False)

    status = Column(String, nullable=False, default="PENDING")
    worker_id = Column(String, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    claimed_at = Column(DateTime(timezone=True), nullable=True)
    lease_until = Column(DateTime(timezone=True), nullable=True)
    heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    attempt_count = Column(Integer, nullable=False, default=0)
    error_detail = Column(String, nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "document_version_id",
            "parse_artifact_hash",
            "chunker_profile_hash",
            "embedding_profile_hash",
            "target_collection",
            name="uq_vectorization_signature",
        ),
        CheckConstraint(
            "status IN "
            "('PENDING', 'PROCESSING', 'RETRYABLE', 'SUCCEEDED', 'FAILED')",
            name="ck_vectorization_status",
        ),
    )

One major thing to watch out for is database lock contention. Since we are running Pipeline B asynchronously, we need to prevent multiple workers from locking up the database while they wait to claim the same document. The transaction that acquires the row locks must remain short. A worker should:

Select a batch of pending documents.

Lock those rows with FOR UPDATE SKIP LOCKED.

Update their processing state to PROCESSING.

Record the worker ID, claim time, and increment the attempt count.

Commit the transaction.

Only then begin the heavy lifting of normalization, chunking, or embedding generation.

A conceptual SQLAlchemy query that implements this safe locking behavior looks like this:

Python

import datetime
from sqlalchemy import select

BATCH_SIZE = 10
LEASE_DURATION = datetime.timedelta(minutes=15)
current_worker_id = "worker-node-01"
now = datetime.datetime.now(datetime.timezone.utc)

async with session.begin(): # 1 & 2: Select and lock pending rows, skipping ones already locked by other workers
result = await session.execute(
select(VectorizationState)
.where(VectorizationState.status == "PENDING")
.order_by(VectorizationState.created_at, VectorizationState.id)
.limit(BATCH_SIZE)
.with_for_update(skip_locked=True)
)
documents = result.scalars().all()

    # 3 & 4: Update state inside the same short transaction
    for document in documents:
        document.status = "PROCESSING"
        document.worker_id = current_worker_id
        document.claimed_at = now
        document.lease_until = now + LEASE_DURATION
        document.attempt_count += 1

# 5: The transaction ends and commits here.

# 6: Heavy processing (chunking, embedding) begins outside the lock.

Worker recovery and leases While SKIP LOCKED prevents workers from waiting on rows locked by another active transaction, it does not, by itself, recover a document if a worker crashes after committing the PROCESSING state.

For that reason, the processing state includes a time-bound lease (lease_until). A separate recovery task can sweep the database and return expired records to the PENDING state if their lease has passed. That update must be conditional, ensuring a late heartbeat from an old worker cannot overwrite a newer claim.

Python

from sqlalchemy import update

async def reclaim_expired_leases(session):
"""Sweeper task to reclaim jobs where the worker died or hung."""
now = datetime.datetime.now(datetime.timezone.utc)

    stmt = (
        update(VectorizationState)
        .where(
            VectorizationState.status == "PROCESSING",
            VectorizationState.lease_until < now,
            VectorizationState.attempt_count < 3
        )
        .values(
            status="PENDING",
            worker_id=None,
            lease_until=None,
            error_detail="Lease expired - reclaimed by sweeper",
        )
    )

    async with session.begin():
        await session.execute(stmt)

Work claiming and recovery lifecycle:

Plaintext

      PENDING
         |
         |  FOR UPDATE SKIP LOCKED
         |  update state + commit
         v
     PROCESSING
         |
         +--> successful indexing --> SUCCEEDED
         |
         +--> deterministic error --> FAILED
         |
         +--> transient error ------> RETRYABLE
         |
         +--> lease expires --------> PENDING

To prevent infinite retry loops on permanently invalid artifacts, workers distinguish failure classes. We assign these states dynamically in a try-except block wrapping the core execution logic:

Retryable: Temporary database errors, network timeouts, rate limits, recoverable GPU failures, or unexpected processing exceptions.

Reclaimable: Worker termination, lease expiry, or heartbeat loss (handled by the sweeper task above).

Non-retryable: Malformed canonical artifacts, unsupported schemas, invalid configuration, or deterministic model-input failures.

Python

import httpx
import datetime

async def process_document_with_error_handling(session, job: VectorizationState):
"""Executes the heavy processing with explicit failure categorization."""
now = datetime.datetime.now(datetime.timezone.utc)

    try:
        # 1. Attempt to load and chunk the document
        chunks = load_and_validate_artifact(job.parse_artifact_hash)

        # 2. Attempt to embed chunks and upsert to Qdrant
        embeddings = await generate_embeddings(chunks)
        await upsert_to_qdrant(embeddings)

        # 3. Mark success
        job.status = "SUCCEEDED"
        job.completed_at = now

    except httpx.TimeoutException as exc:
        # Retryable: Transient network issue
        job.status = "RETRYABLE"
        job.error_detail = f"Network timeout: {exc}"

    except ValueError as exc:
        # Non-retryable: Schema, token limit, or validation failure
        job.status = "FAILED"
        job.error_detail = f"Deterministic failure: {exc}"

    except Exception as exc:
        # Retryable: Unexpected infrastructure or processing failures
        job.status = "RETRYABLE"
        job.error_detail = f"Unexpected processing failure: {exc}"

    finally:
        # Always clear the lease so the row is no longer owned
        job.lease_until = None
        job.worker_id = None
        await session.commit()

Because there is no single distributed transaction covering both PostgreSQL and Qdrant, SUCCEEDED simply means all expected chunks were successfully written to Qdrant, and the resulting representation was recorded as complete in PostgreSQL.

If the process crashes after Qdrant upserts the vectors but before the PostgreSQL commit, the system will eventually retry the job. The pipeline safely tolerates this sequence because the chunk point IDs in Qdrant are deterministic—the retry simply overwrites the exact same data without creating duplicates.

1.2 Document loading

Document loading involves fetching the parsed artifact into memory and validating its structure so that it is ready for the chunking stage. The goal is to load the document’s content together with the structural and provenance information extracted by Pipeline A, without flattening that structure before chunking.

In the context of our system, Pipeline A already used Docling to extract the papers and save them as structured JSON. That step preserved hierarchical information such as reading order, tables, and formulas. Because Pipeline A already produced this canonical JSON artifact, Pipeline B can load the stored content directly into memory without repeating expensive PDF extraction.

The main consideration here is ensuring that the hierarchical elements (like headers, paragraphs, and tables) are recognized intrinsically by our internal data models before passing them to the chunking logic. If we flatten these JSON structural boundaries into plain text too early, we risk losing context that helps the chunker create coherent retrieval units.

1.3 Normalization and canonical serialization

Normalization standardizes text into a uniform, predictable format before it hits the chunker. It acts as a sanitization layer between extraction and chunking.

Because our canonical representation is the versioned Docling JSON artifact emitted by Pipeline A, it is inherently structured and standardized. For the native Docling path, we bypass generic text normalization because the chunker consumes the structured DoclingDocument directly.

A fallback Markdown-based profile may still require conservative normalization of its derived Markdown export (like standardizing line endings or Unicode). That normalization must never mutate the canonical JSON artifact.

1.4 Source document versioning

Source document versioning ensures we track the exact state of a document as it flows through the system, allowing the pipeline to manage updates, handle deletions, and avoid redundant processing.

arXiv papers can receive updated versions when authors submit replacements or corrections (e.g., v1 to v2). If a paper’s indexed content changes, the vectors associated with the previous representation should be marked stale or replaced, and the new content should be indexed.

To handle this, we combine arXiv's native version IDs with a cryptographic content hash (SHA-256) of the parsed Docling JSON artifact and the active IndexProfile. The processing state records the arXiv version identifier, the JSON artifact hash, and the specific chunker/embedding configuration used.

from dataclasses import dataclass
from sqlalchemy import select

@dataclass(frozen=True)
class IndexProfile:
chunker_profile_hash: str
embedding_profile_hash: str
target_collection: str

async def should_process_document(
session,
document_version_id: str,
parse_artifact_hash: str,
index_profile: IndexProfile,
) -> bool: # Check if this exact JSON artifact + chunking + embedding combination succeeded
stmt = select(VectorizationState).where(
VectorizationState.document_version_id == document_version_id,
VectorizationState.parse_artifact_hash == parse_artifact_hash,
VectorizationState.chunker_profile_hash == index_profile.chunker_profile_hash,
VectorizationState.embedding_profile_hash == index_profile.embedding_profile_hash,
VectorizationState.target_collection == index_profile.target_collection,
VectorizationState.status == "SUCCEEDED",
)

    existing_record = await session.scalar(stmt)
    return existing_record is None # If None, hash mismatch or new document: proceed to vectorization

The primary benefit is strict idempotency. When a worker picks up a document, it hashes the configuration and checks if this specific JSON signature has already been vectorized under the current profile. If the hashes match our processing state, we short-circuit the pipeline and save expensive compute. If the JSON content or the indexing profile differs, the document is reprocessed and its corresponding Qdrant points are updated or replaced using deterministic point identifiers.

1.5 References

PostgreSQL Documentation: SELECT FOR UPDATE / SKIP LOCKED

PostgreSQL Documentation: Explicit Locking

arXiv API User's Manual

Pydantic Documentation

Qdrant Documentation: Point Management and Upserts

1.5 References

PostgreSQL Documentation: SELECT FOR UPDATE / SKIP LOCKED

PostgreSQL Documentation: Explicit Locking

arXiv API User's Manual

Pydantic Documentation

Qdrant Documentation: Point Management and Upserts

2. Chunking

Chunking is the process of breaking a document into smaller retrieval units that can be embedded, searched, inspected, and supplied to a downstream LLM. The goal is not merely to satisfy an embedding model’s maximum input length; it is to create units that remain semantically coherent when retrieved independently.

Chunking is one of the most consequential and frequently underestimated stages in a RAG pipeline. Many retrieval failures originate before embedding generation, when the pipeline separates text from the structural or referential context needed to interpret it. Blindly cutting across a table, equation, or section boundary can make the resulting vector ambiguous or incomplete. If a retrieved chunk lacks its headings or logical context, the LLM is more likely to misinterpret the evidence, answer incompletely, or generate an unsupported inference.

A successful chunking strategy must achieve three core objectives:

A successful chunking strategy must achieve three core objectives:

Preserves structure: Tables, lists, and code blocks remain intact.

Preserves context: Sub-chunks retain the hierarchical context of their parent sections.

Respects token limits: Fits safely within the embedding model's optimal retrieval window without diluting the semantic meaning.

For this pipeline, chunking must also preserve source-location information and produce stable chunk identities. Those properties are required for citation, debugging, idempotent indexing, and replacement of older vector representations.

2.1 Chunking strategy overview

When designing a pipeline for scientific papers, there are several foundational approaches to drawing boundaries:

Fixed-size chunking: Splits content at a predefined character or token limit. It is simple and useful as a baseline, but it can damage meaning when it cuts across tables, equations, sentences, or section boundaries without preserving context.

Recursive text chunking: Uses an ordered list of separators—such as paragraphs, line breaks, and spaces—to prefer natural boundaries before enforcing a size limit. It is a useful fallback for unstructured or already-flattened text, but it cannot recover structural information that has already been discarded.

Semantic chunking: Uses sentence-level similarity, usually calculated with embeddings, to place boundaries where the subject matter appears to change. It can be useful, but it introduces additional computation and is sensitive to the embedding model, similarity metric, and breakpoint threshold.

Structure-aware chunking: Uses parsed document elements—such as headings, paragraphs, lists, tables, formulas, and code blocks—as preferred boundaries, preserving the organization supplied by the source document.

Since we are chunking arXiv scientific papers, the strategy that best preserves their complex structure (equations, tables, nested headers) is structure-aware chunking. Because Pipeline A already extracts and persists the documents as a structured JSON DoclingDocument, we can leverage this native hierarchy directly rather than flattening it into Markdown and trying to guess where the boundaries are.

This is a recommendation for our corpus and architecture, not a universal claim that structure-aware chunking will outperform every other approach in every retrieval system. The final choice must be validated through offline retrieval evaluation.

2.2 Splitter selection

Selecting the right tool (the splitter) is important, but it is ultimately just an implementation detail of the chosen chunking strategy. Different chunkers solve different problems:

LangChain (MarkdownHeaderTextSplitter): Splits Markdown according to header structure and preserves header metadata. It should be paired with a token-aware splitter or validation step when the embedding model has a strict token budget.

LlamaIndex (MarkdownNodeParser): Parses Markdown into nodes and can support hierarchical relationships. The exact token-budget and parent-child behavior depends on the transformations configured around the parser.

Docling (HierarchicalChunker / HybridChunker): Operates on structured DoclingDocument objects and can use the document hierarchy preserved during Pipeline A.

Because our architecture relies on the JSON output from Pipeline A, we are using one of the leading structural parsers: Docling. We are not just using it because of the JSON format, but because Docling's architecture explicitly positions the DoclingDocument as the central conversion result. We already have this rich, hierarchical in-memory structure from the ingestion phase.

(Source: Docling Architecture Concepts)

The preferred choice is Docling’s HybridChunker. It is a strong fit for our architecture because it combines document-aware hierarchical boundaries with tokenizer-aware refinement for oversized sections. Structural elements are preserved when possible, while elements that exceed the configured token budget can be refined at suitable internal boundaries.

HybridChunker is our primary candidate, but the pipeline must remain flexible enough to evaluate alternative chunkers if offline retrieval metrics show that another strategy performs better.

2.3 Token budget and chunk sizing

Token budgets and chunk sizing determine the physical constraints of the text representations that will be embedded. Chunk size affects the trade-off between local retrieval precision and contextual completeness. Very small chunks may omit the information needed to interpret a passage, while very large chunks may combine multiple topics into a single representation and reduce retrieval specificity.

There is no universal optimal token range. Effective sizes vary based on the embedding model, the document type, the query distribution, and the retrieval method. Modern embedding models may support input lengths of 8,000 or even 32,000 tokens, but those are maximum input limits, not necessarily optimal retrieval targets.

According to empirical RAG benchmarks, the ideal chunk size for balancing semantic coherence and retrieval accuracy typically falls between 256 and 512 tokens. The initial target should therefore be treated as a tunable baseline rather than an industry-wide optimum.

Our initial configuration will target 512 embedding-model tokens per chunk. We will use the exact tokenizer associated with our selected embedding model to measure input length before embedding. The tokenizer identifier and revision must be part of the indexing profile. If we replace BGE-M3 with another model, such as Qwen3-Embedding, the tokenizer used for chunk validation must change accordingly.

from docling.chunking import HybridChunker
from transformers import AutoTokenizer

# We use the exact tokenizer of our target embedding model

tokenizer = AutoTokenizer.from_pretrained("BAAI/bge-m3")

chunker = HybridChunker(
tokenizer=tokenizer,
max_tokens=512, # Empirical baseline target
merge_peers=True, # Combine adjacent small nodes (e.g., list items)
)

If a structural unit exceeds this target budget, the fallback splitter will split it at the strongest available internal boundary—such as a subsection, paragraph, sentence, or list-item boundary. It will add up to 50 tokens of overlap where continuity across the split is useful. Overlap reduces the chance that boundary-adjacent context is separated, but it does not guarantee that no concept is lost.

2.4 Structure preservation

Structure preservation addresses the unique challenge of handling non-prose elements. This is closely tied to the chunking strategy and splitter selection described in Sections 2.1 and 2.2.

Splitting a table or matrix without preserving its headers, units, or row and column labels can make the retrieved fragment difficult to interpret correctly. The same problem occurs when an equation is separated from the paragraph that defines its variables or explains its purpose.

By operating on the canonical DoclingDocument, the chunker can recognize tables, code blocks, formulas, and other structural elements instead of treating them as undifferentiated text. These elements should be kept intact when they fit within the configured budget and split using element-specific logic when they do not.

If a table exceeds the token budget, the indexing profile should preserve or repeat its caption, column headers, units, and relevant row labels in each resulting fragment. The exact behavior must be verified against the selected Docling version and table serialization path; it should not be assumed merely because the source document is structurally represented.

2.5 Chunk context construction

Chunk context construction is the process of enriching an isolated piece of text so that it remains meaningful when retrieved out of order. This is not the same as chunk metadata, which is used primarily for filtering, display, lifecycle management, and provenance. Context construction modifies the text string that is supplied to the embedding model.

Contextualization is important because an isolated sentence often lacks referential integrity. For example, if a chunk simply reads, “We evaluated this approach using the standard benchmark,” the embedding model receives insufficient explicit information to reliably determine what “this approach” or “the standard benchmark” refers to.

Anthropic’s Contextual Retrieval experiments reported up to a 49% reduction in top-20 retrieval failures when contextualized retrieval techniques were used, particularly when contextual embeddings were combined with contextual BM25. This result supports evaluating contextualization, but it should not be treated as a guaranteed improvement for our corpus or as evidence that every contextualization method will produce the same gain.

Anthropic’s approach uses an LLM to generate custom context for each chunk. That approach introduces additional inference cost, latency, prompt versioning, and output variability. For this pipeline, deterministic enrichment is the appropriate first implementation because it is inexpensive, reproducible, and easy to version.

We will initially prepend the paper’s title and the full heading path directly to the chunk content. This provides useful disambiguating information without requiring an additional model call. Its contribution should be measured against a no-prefix baseline.

def construct_chunk_context(
document_title: str,
heading_path: list[str],
chunk_text: str,
) -> str:
"""Prepend deterministic document and section context before embedding."""
lines = []

    if document_title:
        lines.append(f"Title: {document_title}")

    if heading_path:
        lines.append(f"Section: {' > '.join(heading_path)}")

    lines.append(f"Content:\n{chunk_text}")

    return "\n".join(lines)

The contextualized text is an indexing representation. It should not replace the original chunk text in the payload or be presented as source content when displaying citations.

LLM-Generated Context (Optional Experiment)

LLM-generated chunk-specific context should be considered a separate optional experiment. It introduces additional cost, latency, prompt versioning, model dependencies, and output variability. If we decide to implement it, the generated context must be versioned and evaluated as part of the indexing profile.

The architecture would pass the document context and the specific chunk to a fast, relatively inexpensive model to generate a targeted grounding sentence:

async def generate_llm_chunk_context(
full_document_text: str,
chunk_text: str,
) -> str:
"""Optional: Generate context for an isolated chunk."""
prompt = f"""
You are an expert technical indexer.

    Document:
    <document>{full_document_text}</document>

    Chunk:
    <chunk>{chunk_text}</chunk>

    Provide one concise sentence explaining the role of this chunk
    within the document. Resolve ambiguous references such as
    "this method" or "the standard benchmark". Do not add facts
    that are not supported by the document.
    """

    # Pseudocode for an asynchronous LLM call.
    context_sentence = await llm_client.generate(prompt)

    return f"{context_sentence}\n\n{chunk_text}"

The generated sentence should be stored separately from the original chunk text, and the original text must remain authoritative for citation and display.

2.6 Chunk metadata construction

While the chunk text is embedded for semantic search, the chunk payload provides the operational and provenance information needed to manage the index. It supports filtering, lifecycle operations, debugging, source attribution, citation rendering, and—if introduced later—parent-child or section-level retrieval.

We are constructing a rich payload for each chunk that will eventually be stored alongside the vector in Qdrant. This payload will include:

The deterministic chunk_id.

The parent document_id.

The version-specific document identifier.

The arXiv version.

The canonical parse-artifact hash.

The index-profile identifier.

The heading path.

The chunk index or structural position.

The chunker version.

The embedding model revision.

The token count.

Source-location fields when available, such as page ranges, bounding boxes, or character offsets.

Relevant element types, such as paragraph, table, formula, list, or code.

By hashing the document-version identity, index-profile identity, normalized chunk content, and a stable structural position, the pipeline can generate a deterministic ID for a specific chunk representation. When the pipeline reruns with the same document version, indexing configuration, chunk content, and identity rules, it will reproduce the same point IDs.

Qdrant upsert operations can then overwrite points with matching IDs instead of creating duplicate points. However, deterministic IDs provide retry idempotency; they do not automatically delete points whose IDs change. A changed chunker version, altered chunk content, or changed profile may create a different ID, so the replacement workflow must separately delete, retire, or filter points belonging to the older representation.

import hashlib

def generate_deterministic_chunk_id(
document_version_id: str,
index_profile_id: str,
chunk_index: int,
normalized_chunk_text: str,
) -> str:
"""Generate a deterministic Qdrant point ID for one chunk representation."""
payload = "\x1f".join(
[
document_version_id,
index_profile_id,
str(chunk_index),
normalized_chunk_text,
]
)

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

The current ID design includes the chunk index. This is simple and makes the representation deterministic, but it also means that inserting a new chunk near the beginning of a document may change the IDs of all later chunks. That is acceptable if the pipeline replaces document representations as a whole. If more stable identities are needed, the pipeline can use a structural path or stable content hash instead of—or in addition to—the sequential index.

2.7 Chunking evaluation and references

No public leaderboard can determine the best chunker for a specific corpus. Pipeline B will select its default chunking profile through offline evaluation, measuring how well each strategy retrieves the correct source documents, sections, paragraphs, tables, or evidence spans for a golden dataset of realistic queries.

The evaluation set should include queries that test:

Exact terminology and acronyms.

Method and model names.

Dataset and benchmark references.

Table-value retrieval.

Equation and variable interpretation.

Section-specific questions.

Queries requiring surrounding context.

Queries containing paraphrases rather than exact wording.

The initial evaluation should compare at least:

Structure-aware chunking with a 512-token target.

Structure-aware chunking with 768- and 1024-token targets.

A no-context-prefix baseline.

Deterministic title-and-heading contextualization.

Dense-only retrieval.

Hybrid retrieval, if the selected embedding profile supports it.

Useful metrics include recall@k, mean reciprocal rank, nDCG, and the proportion of queries for which the correct evidence appears in the retrieved set.

Trusted Abstract Sources & References:

Anthropic (2024): Contextual Retrieval: Reducing failure rates in RAG systems

LlamaIndex Engineering (2023): Evaluating the Ideal Chunk Size for a RAG System

Docling Architecture Concepts: Architecture

Docling Core Concepts: Chunking and Structure Preservation

Qdrant Documentation: Points and upserts

Medium / ArchitectMDM (2025): Chunk Smarter, Retrieve Better: The Art and Science of Chunking

3. Embedding

Embedding generation is the process of transforming each validated chunk into a numerical vector that represents aspects of its meaning, terminology, and other features learned by the embedding model. The vector database compares these representations with an embedded user query to identify chunks that are likely to be relevant.

If chunking determines whether the document’s structural context survives, embedding determines how the selected representation of that content is positioned in the retrieval space. A strong embedding model cannot repair a chunk that has already lost its table headers, equation definitions, or section context. Conversely, well-formed chunks can still be difficult to retrieve if the embedding model does not represent the corpus’s terminology, languages, or query types effectively.

This phase is a critical priority lever, but it is not the only determinant of retrieval quality. The model, chunking profile, contextualization, query representation, distance metric, sparse signals, reranking, and index configuration all contribute to the final result.

For example, if the selected model does not adequately distinguish between “PyTorch” and “TensorFlow,” or does not represent the technical meaning of mathematical notation well enough, it may under-rank the passage containing the correct evidence. That failure may appear as a retrieval failure even though the relevant text exists in the corpus.

A successful embedding strategy requires:

High-fidelity representation: It should capture broad semantic concepts while retaining domain-specific terminology, acronyms, identifiers, and other lexical signals relevant to the corpus.

Stable batch inference: It should process chunks efficiently and predictably without exceeding available CPU or GPU memory.

Strict schema isolation: It must prevent incompatible vector dimensions, distance assumptions, normalization policies, or representation spaces from being mixed in the same vector field.

Query-document compatibility: User queries must be embedded with the same compatible model, tokenizer, instruction policy, and representation contract used for the indexed documents.

The initial production strategy will use hybrid dense+sparse retrieval. This is appropriate for the arXiv corpus because scientific papers contain both semantically expressed concepts and exact lexical signals, including acronyms, dataset names, model identifiers, equations, and specialized terminology.

Dense retrieval helps recover paraphrases and conceptual matches, while sparse retrieval preserves the value of exact terms. The two channels will be combined at query time, initially using Reciprocal Rank Fusion.

Dense-only and sparse-only retrieval will remain available as evaluation ablations. They will not be implemented as sequential production stages. Instead, they will use the same indexed representations and retrieval interface, with one retrieval channel disabled at a time. This allows us to measure the contribution of each channel without requiring an architectural refactor.

The initial strategy is therefore:

Generate dense and sparse representations for each chunk.

Store both representations under separate named vector fields.

Retrieve candidates through both channels.

Fuse the ranked results using Reciprocal Rank Fusion.

Optionally rerank the fused candidate set.

Evaluate hybrid, dense-only, and sparse-only profiles on a corpus-specific test set.

Version every representation change so incompatible vectors cannot be mixed accidentally.

3.1 Embedding representation

Choosing an embedding representation dictates how the vector database will perform the search. There are three primary architectures:

Dense retrieval: Represents a chunk as one fixed-length numerical vector, such as a 1,024-dimensional vector. Dense representations are effective for conceptual and paraphrase-based matching, such as matching “neural network” with “deep learning.” They can underperform on exact identifiers, rare acronyms, unusual strings, and some mathematical or symbolic queries where lexical identity is important.

Sparse retrieval (Lexical/BM25): Represents text using sparse term-weight vectors. BM25 and learned sparse encoders emphasize lexical overlap, but their behavior depends on the tokenizer, term-weighting method, and encoder. Sparse retrieval is useful for exact terminology, identifiers, dataset names, acronyms, and other rare tokens; it does not guarantee that every rare term will receive the ideal weight.

Hybrid search: Combines dense semantic similarity with sparse lexical matching. This allows the system to use semantic similarity for paraphrases while retaining exact-term signals for technical vocabulary.

Late-interaction or multi-vector retrieval: Represents a chunk with multiple vectors, often at token or sub-token level, and compares query and document representations using a late-interaction scoring function. ColBERT-style systems can improve fine-grained matching, but they require more storage, indexing work, and query computation than a single-vector dense index. The increase is implementation- and corpus-dependent rather than universally “orders of magnitude.”

Because we are processing arXiv papers—which contain acronyms, dataset names, model identifiers, equations, and technical terminology—hybrid retrieval will be the default first-stage retrieval architecture.

We will generate and store both dense and sparse representations for each chunk. At query time, the system will retrieve candidates through both channels and fuse their ranked results, initially using Reciprocal Rank Fusion.

Dense-only and sparse-only retrieval will be retained as ablation profiles for offline evaluation, regression testing, and operational fallback. Dense-only retrieval is therefore a comparison condition, not a prerequisite implementation step.

Qdrant supports collections containing named dense and sparse vectors. This allows the retrieval layer to query the two representations separately and combine their ranked results according to the configured fusion strategy.

A conceptual Qdrant schema might look like this:

from qdrant_client.models import (
Distance,
SparseVectorParams,
VectorParams,
)

# Dense vector configuration.

dense_vectors_config = {
"dense": VectorParams(
size=1024,
distance=Distance.COSINE,
),
}

# Sparse vector configuration.

sparse_vectors_config = {
"sparse": SparseVectorParams(),
}

The exact collection schema must match the selected embedding model and retrieval implementation. If the dense dimension, distance metric, sparse encoder, or normalization contract changes, the collection should be treated as a new index profile.

The retrieval profile should make the active channels explicit:

retrieval_profiles = { # Default production profile.
"hybrid": {
"dense": True,
"sparse": True,
"fusion": "rrf",
},

    # Evaluation and fallback profile.
    "dense_only": {
        "dense": True,
        "sparse": False,
        "fusion": None,
    },

    # Evaluation and diagnostic profile.
    "sparse_only": {
        "dense": False,
        "sparse": True,
        "fusion": None,
    },

}

We will initially omit ColBERT-style multi-vector retrieval from the index. Late-interaction retrieval may offer better fine-grained matching for some workloads, but it would add substantial storage, indexing, and query complexity. It should be treated as a separate experiment or future retrieval profile rather than included in the first production index.

It is also important to distinguish multi-vector retrieval from reranking. A ColBERT-style model can be used as a primary late-interaction retriever, while a cross-encoder or other reranker can score a smaller candidate set after dense or hybrid retrieval. These are different architectures and should not be treated as interchangeable.

3.2 Embedding model and tokenizer selection

Choosing the right embedding model is not about selecting whichever model is currently at the top of a generalized leaderboard. It is about finding the best fit for our technical constraints, including memory budget, inference latency, multilingual requirements, licensing, hybrid-search requirements, model availability, and expected query distribution.

General embedding benchmarks such as MTEB are useful for identifying candidates, but leaderboard results do not determine which model will perform best on our arXiv corpus. The final selection must use a local evaluation set containing realistic technical queries

The current candidate groups are:

Modern self-hosted dense candidates: Qwen3-Embedding models are strong candidates for dense retrieval and should be included in evaluation. Their quality, memory requirements, latency, supported dimensions, and instruction behavior vary by model size and implementation. We should describe them as current candidates rather than as permanently dominant models.

Hybrid retrieval candidate: BAAI’s BGE-M3 is a practical candidate because its ecosystem supports dense, sparse, and multi-vector outputs. Its standard dense representation is commonly configured as 1,024 dimensions, but the exact output and serialization contract must be recorded in the profile used by the pipeline.

Managed dense APIs: OpenAI and Voyage embedding APIs can provide strong managed dense baselines when operating GPU infrastructure is not worthwhile. Their available dimensions, models, input limits, instruction behavior, and pricing are API-specific and must be checked for the exact version selected. They should not be assumed to provide the same native sparse representation as BGE-M3.

For this pipeline, the model-selection matrix should include at least:

Candidate

Primary role

Main advantages

Main risks to evaluate

Qwen3-Embedding

Dense self-hosted candidate

Modern dense quality, multilingual capability, long-context variants, configurable model choices

Memory, latency, tokenizer/instruction behavior, exact dimensional configuration

BGE-M3

Dense+sparse hybrid candidate

Dense and sparse retrieval support in one model ecosystem

Inference cost, sparse integration complexity, quality relative to newer dense models

Managed API model

Operationally simple dense baseline

No model hosting or GPU lifecycle management

Cost, network latency, provider limits, dependency on external service

FastEmbed-supported model

CPU-oriented operational baseline

ONNX Runtime deployment and simpler local inference

Model availability, CPU throughput, quality, sparse-output limitations

FastEmbed is a Qdrant-maintained Python library designed to run supported embedding models through ONNX Runtime, often making CPU-oriented deployment simpler than a full PyTorch/CUDA stack. Its supported model list and performance vary by model and hardware, so claims about a fixed speed advantage or negligible quality loss should be tested on our workload rather than treated as universal.

Note: You aren't giving any context into why we put fastembed here. Take example from prev draft "A common problem engineering teams face is the massive operational cost of keeping GPU nodes constantly running for asynchronous background workers. If GPU nodes are too expensive for our pipeline, we will utilize FastEmbed. FastEmbed is a Python library built and maintained by Qdrant that uses the ONNX Runtime to run models (like bge-m3 or bge-small) directly on CPUs. It requires virtually no external dependencies, avoids PyTorch/CUDA bloat, and runs up to 50% faster than standard Sentence-Transformers with virtually no loss in cosine similarity accuracy."

For our hybrid retrieval candidate, we will test BAAI’s BGE-M3. It is attractive because it can provide a dense representation and sparse lexical weights through the same model ecosystem. This is particularly relevant if evaluation shows that acronyms, dataset names, model identifiers, or other exact technical terms are frequently missed by dense-only retrieval.

If managing GPU infrastructure introduces too much operational overhead, we will also benchmark a managed dense API and a FastEmbed-supported local model. These alternatives should be compared using the same retrieval queries and measured for recall, latency, throughput, memory, operational complexity, and cost.

⚠️ Whatever model we select, we must use its exact associated tokenizer—or the tokenizer explicitly specified by that model’s implementation—to validate chunk sizes before processing. A chunking pipeline that uses OpenAI’s tiktoken to estimate size but passes the text to an open-weight Qwen3 or BGE-M3 model can produce a tokenizer mismatch.

That mismatch may cause the pipeline to underestimate or overestimate the model’s actual input length. Depending on the client and model configuration, the result may be rejection, truncation, inefficient batching, or loss of text before embedding. It should not be described as guaranteed silent truncation; the behavior depends on the inference library and its settings.

For our pipeline, the tokenizer identifier and revision will be part of the chunking and embedding profile. If BGE-M3 is selected, the chunking phase can load its tokenizer explicitly:

from transformers import AutoTokenizer

# Load the exact tokenizer tied to the selected embedding model.

tokenizer = AutoTokenizer.from_pretrained("BAAI/bge-m3")

# Validate exact token count before approving a chunk

text = "An example arXiv section with $E=mc^2$"
token_count = len(tokenizer.encode(text, add_special_tokens=True))

if token_count > 512: # Route to the configured fallback splitting logic.
pass

The 512 value is the initial chunking baseline established in Section 2. The embedding profile must use the same effective text representation that is sent to the model, including deterministic contextual prefixes or any other text transformation.

3.3 Embedding generation and batching

Embedding generation is the process of passing validated, contextualized chunks through the selected embedding model and storing the resulting numerical representations alongside the metadata required for indexing and provenance. It occurs after the pipeline has produced structurally coherent chunks and validated them against the model’s tokenizer and input limits.

Doing inference one chunk at a time is inefficient because every call introduces overhead from tokenization, data transfer, kernel scheduling, and model invocation. On GPUs, single-item inference may also leave much of the available parallel compute unused. Prefect workers should therefore accumulate chunks into batches before dispatching them to the model.

Batching improves hardware utilization, but the batch must be bounded by both item count and total token count. A batch of 32 short paragraphs can use much less memory than a batch of 32 long, 512-token sections. Token-aware batching therefore makes inference more predictable and reduces the risk of GPU out-of-memory errors.

The production batcher should consider at least:

Number of chunks.

Total input tokens.

Maximum sequence length.

Model precision.

Available device memory.

Concurrent inference workers.

Maximum retry batch size.

If we use a self-hosted PyTorch model such as BGE-M3, its ordinary synchronous encode call is a blocking CPU/GPU operation. Calling it directly from an asynchronous event-loop thread can block other asynchronous tasks. We should therefore isolate model inference in a dedicated worker process, process pool, or separate inference service, depending on the deployment architecture.

The model should be initialized once per long-lived inference worker rather than once per document. Repeatedly loading model weights inside the document-processing loop would add substantial latency and memory pressure.

A conceptual BGE-M3 implementation is:

from FlagEmbedding import BGEM3FlagModel

# Initialize once per worker lifecycle to avoid loading weights repeatedly.

model = BGEM3FlagModel(
"BAAI/bge-m3",
use_fp16=True,
)

def generate_hybrid_embeddings_in_batches(
chunks: list[str],
batch_size: int = 16,
) -> list[dict]:
"""
Process chunks in batches using the BGE-M3 implementation.

    This is a blocking model call and should run outside the main
    asynchronous event-loop thread.
    """
    results = []

    # Process the input in bounded batches.
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]

        # Generate dense and sparse representations in one model call.
        # ColBERT vectors remain disabled for the initial index.
        embeddings = model.encode(
            batch,
            batch_size=len(batch),
            max_length=512,
            return_dense=True,
            return_sparse=True,
            return_colbert_vecs=False,
        )

        # Preserve the result for downstream validation and upsert.
        results.append(embeddings)

    return results

This example is intentionally tied to BGE-M3. Qwen3-Embedding and managed APIs use different loading, instruction, batching, and output interfaces. The production implementation should expose a model-independent embedding interface while keeping model-specific adapters behind it.

The batch-processing layer should also preserve input order or attach an explicit chunk identifier to every result. The vector and payload must never be associated by an assumed list position after asynchronous processing unless that ordering is explicitly maintained.

For hybrid indexing, dense and sparse outputs must be validated separately. Dense vectors require dimension, finiteness, and normalization checks. Sparse outputs require validation of index-value alignment, valid index values, finite weights, and compatibility with the configured Qdrant sparse-vector schema.

3.4 Vector normalization and validation

Vector normalization is the mathematical scaling of a vector so that its L2 norm equals 1. Vector validation is the programmatic verification that the model output is finite, has the expected shape, follows the configured representation contract, and is safe to send to Qdrant.

Normalization is not universally required. It depends on the selected model, the configured similarity metric, and the vector database contract. If the collection uses cosine similarity, the pipeline must ensure that document and query vectors are handled consistently. This can mean normalizing both at ingestion and query time, or relying on the database and model integration where that behavior is explicitly documented.

The important requirement is consistency: document vectors and query vectors must use the same normalization policy. Do not normalize documents while leaving query vectors unnormalized, or change the policy without creating a new compatible profile.

Processing embeddings without strict validation can allow malformed vectors—such as arrays containing NaN, infinity, the wrong dimensionality, or zero magnitude—to reach the vector database. These values must be rejected before upsert rather than assumed to be recoverable.

Vector validation therefore acts as a pre-flight safety check before data is committed to Qdrant:

import numpy as np

def validate_dense_vector(
vector: np.ndarray,
expected_dim: int = 1024,
) -> np.ndarray:
"""Pre-flight check to ensure the vector is safe for Qdrant ingestion."""

    # 1. Convert the output to a predictable numeric array.
    vector = np.asarray(vector, dtype=np.float32)

    # 2. Confirm that the vector has one dimension.
    if vector.ndim != 1:
        raise ValueError(
            f"Expected a one-dimensional vector, got shape {vector.shape}"
        )

    # 3. Confirm that the vector matches the active schema dimension.
    if vector.shape[0] != expected_dim:
        raise ValueError(
            f"Dimension mismatch: expected {expected_dim}, "
            f"got {vector.shape[0]}"
        )

    # 4. Reject NaN and infinity values before database insertion.
    if not np.isfinite(vector).all():
        raise ValueError(
            "Corrupted vector: array contains NaN or infinity values"
        )

    # 5. Calculate the L2 norm before optional normalization.
    norm = np.linalg.norm(vector)

    # 6. Reject a zero vector because it cannot be normalized safely.
    if norm == 0:
        raise ValueError(
            "Corrupted vector: zero vector cannot be normalized"
        )

    # 7. Apply the active profile's normalization policy.
    return vector / norm

The expected_dim and normalize values must come from the active embedding profile rather than being hard-coded globally. A Qwen3 profile, a BGE-M3 profile, and a managed API profile may use different dimensions and normalization policies.

This validation step is where we classify failures to prevent infinite retry loops:

Retryable failures: External API timeouts, temporary rate limits, service-unavailable responses, transient network errors, or recoverable GPU out-of-memory errors. The orchestration layer can retry these with exponential backoff, usually after reducing the batch size for memory-related failures.

Non-retryable failures: Deterministic data or configuration failures, such as an empty input, unsupported model output, NaN values, infinity values, an unexpected vector dimension, an invalid sparse representation, or a mismatch between the model and collection schema. Retrying the same input without changing the cause will only waste compute.

Potentially retryable implementation failures: Unexpected exceptions should not automatically be classified as permanent failures. Until the cause is known, they should usually be recorded as retryable with an attempt limit and sufficient diagnostics.

3.5 Embedding model versioning

Embeddings generated by different models, output dimensions, or incompatible representation contracts should not be compared in the same vector field. A user query embedded with text-embedding-3-large cannot be meaningfully compared with document vectors generated by BGE-M3 merely because both outputs are arrays of floating-point numbers.

The document and query sides must use the same compatible embedding model or an explicitly compatible query/document configuration. The similarity metric, normalization behavior, dimensionality, instruction template, and vector name must also agree.

To protect the integrity of the retrieval system, we must include the full embedding configuration in both the processing state and the Qdrant payload. A model name alone is not sufficient. The metadata should track:

Model provider.

Model identifier.

Pinned model revision or artifact hash.

Tokenizer identifier and revision.

Output dimension.

Dense, sparse, or multi-vector representation type.

Similarity metric.

Normalization policy.

Quantization or precision settings where material.

Instruction or prompt template.

Embedding-library version.

Relevant inference configuration.

Target collection or vector name.

Instruction templates are particularly important for models that distinguish between document and query encoding or change behavior based on task instructions. The exact document and query templates must be versioned together.

A versioned embedding profile can be represented explicitly in configuration:

embedding_profile = { # Identity and reproducibility.
"profile_id": "bge-m3-hybrid-v1",
"provider": "BAAI",
"model_id": "BAAI/bge-m3",
"model_revision": "PINNED_COMMIT_OR_HASH",

    # Tokenization and input policy.
    "tokenizer_id": "BAAI/bge-m3",
    "tokenizer_revision": "PINNED_COMMIT_OR_HASH",
    "max_input_tokens": 512,

    # Output representation.
    "dense_vector_name": "dense",
    "dense_dimension": 1024,
    "sparse_vector_name": "sparse",
    "distance": "Cosine",
    "normalize_dense": True,

    # Query and document behavior.
    "document_instruction": None,
    "query_instruction": None,

    # Runtime reproducibility.
    "embedding_library": "FlagEmbedding",
    "embedding_library_version": "PINNED_VERSION",

}

The profile identifier should be included in the indexing state and payload. It should also be incorporated into deterministic point identity where changing the profile creates a new representation.

Blue-Green Index Migrations

When we upgrade to a newer model or change the vector schema, we will use a blue-green migration pattern with Qdrant collection aliases.

Create a new Qdrant collection for the new model and schema—the green environment.

Re-embed the corpus into the new collection using Pipeline B.

Validate vector counts, payload completeness, indexing errors, and retrieval quality on the new collection.

Confirm that query embedding uses the same new model and representation contract.

Execute the alias switch so production queries route to the validated collection.

Retain or retire the old collection according to the rollback and retention policy.

A conceptual alias switch might look like this:

from qdrant_client import QdrantClient
from qdrant_client.models import (
CreateAlias,
DeleteAlias,
)

client = QdrantClient(url="http://localhost:6333")

# Atomically remove the old target and point the alias to the validated collection.

client.update_collection_aliases(
change_aliases_operations=[
DeleteAlias(alias_name="papers_active"),
CreateAlias(
collection_name="papers_bge_m3_hybrid_v1",
alias_name="papers_active",
),
]
)

The exact client method and alias-operation classes should be checked against the pinned Qdrant client version. The important property is that production uses a stable alias while the underlying collection can be replaced after validation.

We never mix incompatible representations in the same vector field. A new collection is also appropriate when changing dimensions, distance metrics, dense/sparse schema, or other assumptions that cannot be migrated safely in place.

The alias switch changes which collection receives production traffic, but it does not by itself prove that the new index is correct. The migration process must validate the new index before switching the alias and must define what happens if rollback is required.

Some Qdrant versions also support certain named-vector schema changes in place, but that does not eliminate the need to re-embed the corpus when the model or representation space changes. A full model swap should continue to be treated as a new index profile and migrated through the same validation process.

3.6 References

Hugging Face: MTEB Leaderboard — Massive Text Embedding Benchmark

Microsoft Azure Architecture Center: Generate embeddings for RAG

Qdrant Documentation: Blue-Green Deployment and Collection Aliases

Qdrant Documentation: Points and vector management

Qdrant Documentation: Manage data points

Qdrant: FastEmbed — Lightweight Embedding Generation

BAAI / FlagEmbedding: BGE-M3 Model Inference and Hybrid Search

Qwen: Qwen3 Embedding and Reranker Models

Hugging Face: BGE-M3 Model Card

NeuralDev / Medium (2026): Chunking vs Tokenization: The Two Splits Every AI Engineer Keeps Confusing

4. Indexing and storage

Indexing is the phase in which vectors and their associated metadata are committed to a vector database for durable storage and retrieval. If chunking and embedding determine the quality of the representations, indexing determines how reliably, efficiently, and safely those representations can be searched and maintained.

This phase is a Medium-to-High priority lever. The specific vector database—such as Qdrant, Milvus, or Pinecone—matters less than whether its schema, indexing strategy, payload design, and lifecycle operations match the retrieval architecture.

A poorly designed indexing strategy can cause duplicate or stale vectors, excessive storage consumption, slow filtered searches, incomplete document replacement, and difficult migrations. These failures are usually caused not by the vector database brand itself, but by inconsistent point identities, missing payload indexes, incompatible vector schemas, or insufficient cleanup logic.

A successful indexing strategy requires:

Idempotency: Re-running ingestion with the same document version and indexing profile must update the same records rather than create duplicates.

Filter-aware retrieval: Metadata fields used regularly for filtering should have appropriate payload indexes, and the collection should be configured so that filtered vector search remains efficient.

Schema isolation: Collections and vector fields must be versioned so that dense, sparse, and other representations are never mixed incompatibly.

Lifecycle management: The pipeline must support updates, deletions, retries, migrations, and rollback without leaving stale or orphaned points behind.

4.1 Canonical chunk records

A canonical chunk record is the final assembled object that bridges the embedding worker and the vector database. We do not store the original PDF or the complete raw JSON DoclingDocument in the vector database. Those artifacts remain in object storage and PostgreSQL, where they can be retrieved for reprocessing, auditing, and citation.

Note: Replace second sentence in the above paragraph. I do not care about what we don't do, it's pointless to mention. Give context of what we have, aka a chunk with metadata, etc etc. Based on the prev steps

The vector database record should contain only the information required for retrieval, filtering, provenance, and downstream context construction. Large source artifacts should remain outside the vector database to avoid unnecessary storage duplication.

Each record consists of four primary components:

Point ID: The deterministic identifier generated from the document version, indexing profile, structural position, and normalized chunk representation.

Dense vector: The fixed-length floating-point representation generated by the selected dense embedding model, if the active profile includes dense retrieval.

Sparse vector: The sparse lexical representation generated by the selected sparse encoder, if the active profile includes sparse retrieval. It consists of token or feature indices and corresponding weights.

Payload (metadata): A JSON object containing the chunk text, contextualized embedding text where necessary, document identifiers, heading path, source-location data, indexing-profile information, and fields required for filtering and citation.

A conceptual canonical record might look like this:

canonical_chunk_record = { # Stable identity.
"id": "deterministic-point-id",

    # Named vector representations.
    "vector": {
        "dense": dense_vector,
        "sparse": {
            "indices": sparse_indices,
            "values": sparse_values,
        },
    },

    # Retrieval, filtering, and provenance data.
    "payload": {
        "document_id": "2501.12345",
        "document_version": "2501.12345v3",
        "index_profile_id": "bge-m3-hybrid-v1",
        "chunk_index": 12,
        "heading_path": [
            "3 Methods",
            "3.2 Training",
        ],
        "chunk_text": "...",
        "embedding_text": "...",
        "source_pages": [4, 5],
        "element_types": ["paragraph", "formula"],
    },

}

The exact fields should be defined by the indexing contract rather than added ad hoc by individual workers. The original chunk text and the embedding text should be stored separately when deterministic context prefixes or other transformations are applied. The embedding representation is optimized for retrieval; the original chunk text remains authoritative for display and citation.

The payload should also include the active document version and index profile. This prevents a point from being interpreted as belonging to a different model, chunking configuration, or source artifact.

4.2 Vector collection and schema

To support the hybrid search architecture established in Section 3, the Qdrant collection must be configured to accept named vectors. The dense and sparse representations have different storage and retrieval characteristics, so they should be represented under separate vector names.

The collection schema must be created before ingestion begins. It should explicitly declare:

The dense vector name and dimensionality.

The dense distance metric.

The sparse vector name.

Any sparse-vector modifier or weighting behavior.

Collection-level indexing and quantization settings where applicable.

A conceptual configuration is:

from qdrant_client import QdrantClient, models

client = QdrantClient(
host="localhost",
port=6333,
)

collection_name = "arxiv_hybrid_v1"

client.create_collection(
collection_name=collection_name,

    # Dense semantic representation.
    vectors_config={
        "dense": models.VectorParams(
            size=1024,
            distance=models.Distance.COSINE,
        ),
    },

    # Sparse lexical representation.
    sparse_vectors_config={
        "sparse": models.SparseVectorParams(
            modifier=models.Modifier.IDF,
        ),
    },

)

Note: Prefer magic numbers and comments like the previous snippet: "

from qdrant_client import QdrantClient, models

client = QdrantClient("localhost", port=6333)
COLLECTION_NAME = "arxiv_hybrid_v1"

# Create a collection supporting both semantic concepts and exact keywords

client.create_collection(
collection_name=COLLECTION_NAME,
vectors_config={ # Dense vector config matching our bge-m3 model output
"dense": models.VectorParams(
size=1024,
distance=models.Distance.COSINE
)
},
sparse_vectors_config={ # Sparse vector config using IDF modifier for term weighting
"sparse": models.SparseVectorParams(
modifier=models.Modifier.IDF
)
}
)

"

The 1024 dimension in this example is specific to the selected BGE-M3 profile. It must not be treated as a universal schema value. If the pipeline selects Qwen3-Embedding, a managed API, or another model with a different dimension, the collection must be created from that model’s active embedding profile.

Likewise, the sparse configuration must match the sparse representation produced by the selected model. A learned sparse representation and a BM25-style representation should not be assumed to be interchangeable simply because both are sparse.

The collection name should include, or be associated with, a versioned index profile. For example:

arxiv_bge_m3_hybrid_v1
arxiv_qwen3_dense_v1
arxiv_bge_m3_hybrid_v2

An alias can provide a stable production name while allowing the underlying collection to be replaced during blue-green migration.

The collection schema should be treated as immutable for major representation changes. Changes to vector dimension, distance metric, vector names, sparse representation, or embedding model should generally result in a new collection and re-embedding process.

4.3 Vector point IDs and idempotent upserts

Using the deterministic ID generated in Section 2.6, the pipeline can execute an upsert operation. When a point is upserted with an ID that already exists in the collection, Qdrant replaces the point associated with that ID rather than creating a second point with the same identity.

This provides idempotency for retries: if a worker fails after partially processing a batch, rerunning the same batch with the same point IDs should update the existing points rather than create duplicates.

Note: In the above paragraph, prefer a more direct phrasing like "This strict idempotency is the bedrock of pipeline stability. It means a Prefect worker can fail halfway through processing a massive batch of embeddings, restart, and safely re-process the exact same batch without corrupting the database or writing complex "check if exists" conditional logic."

The guarantee depends on reusing the same point ID. If the document version, index profile, chunk identity, or normalized content changes, the pipeline may generate a different ID. In that case, the new upsert creates a new point; it does not automatically remove the old one.

from qdrant_client import models

client.upsert(
collection_name=COLLECTION_NAME,
points=[
models.PointStruct( # Deterministic point identifier.
id="a1b2c3d4-...",

            # Named dense and sparse representations.
            vector={
                "dense": dense_vector_array,
                "sparse": models.SparseVector(
                    indices=sparse_vector_dict["indices"],
                    values=sparse_vector_dict["values"],
                ),
            },

            # Filtering and provenance payload.
            payload={
                "document_id": "2501.12345",
                "document_version": "2501.12345v3",
                "index_profile_id": "bge-m3-hybrid-v1",
                "chunk_index": 12,
                "chunk_text": "...",
            },
        ),
    ],

)

The upsert operation should be designed to tolerate retries, but idempotency does not make the entire indexing workflow atomic. A process can still fail between deletion and insertion, between vector upload and payload update, or during a collection migration. The pipeline should therefore record batch state and provide recovery logic.

For large ingestion jobs, each point should carry enough metadata to determine whether it belongs to the active document version and index profile. This enables cleanup if a job is interrupted or superseded.

4.4 Payload metadata and filter indexes

A vector database is not a relational database, but metadata indexes are still important for efficient filtering. If a user searches for “neural networks” while restricting results to papers from a particular year, the database must combine vector retrieval with a payload condition. If the year field is not indexed, Qdrant is forced to scan the payload of every matching vector, destroying retrieval latency.

Frequently filtered fields should have appropriate payload indexes. Typical examples include:

document_id.

document_version.

arxiv_id.

publication_year.

authors.

categories.

index_profile_id.

element_types.

Access-control or tenant identifiers, if applicable.

A payload index is not automatically required for every field. Creating indexes for unused fields increases schema complexity and can consume additional resources. The indexing policy should be based on actual query patterns.

from qdrant_client import models

# Index exact document identifiers for cleanup and filtering.

client.create_payload_index(
collection_name=COLLECTION_NAME,
field_name="document_id",
field_schema=models.KeywordIndexParams(
type=models.KeywordIndexType.KEYWORD,
),
)

# Index the document version for lifecycle operations.

client.create_payload_index(
collection_name=COLLECTION_NAME,
field_name="document_version",
field_schema=models.KeywordIndexParams(
type=models.KeywordIndexType.KEYWORD,
),
)

# Index years using an integer field when range filtering is required.

client.create_payload_index(
collection_name=COLLECTION_NAME,
field_name="publication_year",
field_schema=models.IntegerIndexParams(
type=models.IntegerIndexType.INTEGER,
),
)

The field schema must match the stored value. A year used for range filtering should be stored and indexed as an integer, while identifiers and categorical labels are generally keyword fields.

Production consideration: filter-aware vector search

Filtered vector search involves an interaction between vector indexes and payload indexes. Qdrant may use payload indexes and filter-aware search strategies to improve filtered retrieval, but the exact behavior depends on the query, collection configuration, cardinality, optimizer state, and Qdrant version.

Therefore, the claim that payload indexes must always be created before any vectors are uploaded is too strong. Creating frequently used payload indexes before ingestion is a sensible operational practice because it allows indexing and optimization to occur as data arrives. However, payload indexes can also be created or updated later, subject to the database’s indexing and optimization behavior.

The pipeline should follow this safer rule:

Create indexes for known high-frequency filters before production ingestion whenever practical, then verify filtered-query performance after ingestion. If indexes are added later, monitor index-building status and benchmark the resulting query behavior rather than assuming that the graph automatically reflects the new configuration.

The phrase “full table scan” is also too relational for this context. A missing payload index may cause less efficient filtering or prevent the database from using the most efficient query strategy, but the exact execution path should be confirmed through Qdrant’s documentation and query profiling.

4.5 Reindexing, updates, and deletion

Deterministic IDs solve the problem of duplicate points when the same representation is written again, but they do not automatically remove points that no longer exist in the new representation.

This creates an important update edge case. Suppose version 1 of a paper produces 60 chunks and version 2 produces only 50. If version 2 uses the same logical document identity but different chunk identities, upserting the new 50 chunks does not automatically remove the ten obsolete points. Those stale points can remain searchable unless the pipeline deletes or retires them explicitly.

Note: I liked how the prev draft talked about orphan chunks (much more relatable) and the consequences of
"chunks 51-60 from the old version will remain in the database as orphaned, outdated points.". Full text here:
"Deterministic IDs solve the problem of duplicate chunks, but they introduce a dangerous edge case for document updates: Orphan Chunks.

If an author submits version 2 of an arXiv paper, and version 2 is significantly shorter (yielding 50 chunks instead of 60), upserting the new chunks will successfully overwrite the first 50. However, chunks 51-60 from the old version will remain in the database as orphaned, outdated points."

The cleanup strategy depends on whether versions are intended to coexist.

Version-retaining strategy

If every arXiv version should remain searchable, the payload must distinguish versions explicitly:

document_id: 2501.12345
document_version: 2501.12345v1

The application can then filter for the latest version or allow users to search across all versions.

Latest-version-only strategy

If only the latest version should be searchable, the pipeline must remove or deactivate the prior representation after the new version has been validated.

For a document-level replacement within the same collection, a safer sequence is:

Generate and validate the complete new representation.

Upload the new points under the active profile.

Verify the expected point count and payload completeness.

Delete or deactivate the old points.

Confirm that the new version is queryable.

Record the replacement as complete.

Deleting first and uploading second creates a period in which the document is absent if the worker fails between operations. If deletion-before-upsert is required for a particular consistency model, the workflow must record the intermediate state and provide recovery logic.

A deletion by document version might look like this:

from qdrant_client import models

# Remove points belonging to the obsolete document version.

client.delete(
collection_name=collection_name,
points_selector=models.FilterSelector(
filter=models.Filter(
must=[
models.FieldCondition(
key="document_version",
match=models.MatchValue(
value="2501.12345v1",
),
),
models.FieldCondition(
key="index_profile_id",
match=models.MatchValue(
value="bge-m3-hybrid-v1",
),
),
],
),
),
)

Including index_profile_id in the deletion filter is important when several indexing profiles share a collection or when cleanup is performed during a staged migration.

For a latest-version-only policy, the payload should also include an explicit state such as:

document_status: active

The application can temporarily mark the new representation as pending, validate it, and then switch the active status. Whether this logical-state approach or physical deletion is preferable depends on storage limits, query complexity, and rollback requirements.

Major model changes

For major changes—such as switching from BGE-M3 to Qwen3-Embedding, changing dense dimensions, changing distance metrics, or changing the dense+sparse schema—we should use the blue-green collection migration strategy described in Section 3.5.

In that case:

Create a new collection.

Re-embed the corpus under the new profile.

Validate the new collection.

Switch the production alias.

Retain the old collection temporarily for rollback.

Delete the old collection only after the retention period expires.

Document-level deletion is not a substitute for collection migration. It cleans up individual records but does not make incompatible vector spaces comparable.

4.6 References

Qdrant Documentation: Hybrid Search

Qdrant Documentation: Sparse Vectors

Qdrant Documentation: Payload

Qdrant Documentation: Indexing

Qdrant Documentation: Points

Qdrant Documentation: Collections

Qdrant Documentation: Aliases and blue-green deployment

5. Orchestration and state management

Orchestration and state management govern the end-to-end execution lifecycle of turning ingested scientific documents into queried vector representations. In production RAG systems, failures rarely come from vector arithmetic alone. They usually arise from distributed-systems problems: transient network failures, worker restarts, GPU exhaustion, stale leases, partial writes, duplicate execution, and incomplete cleanup.

This phase is a Critical operational lever. Without durable state, explicit ownership, bounded retries, and deterministic recovery, the pipeline cannot scale safely across multiple workers or perform zero-downtime migrations.

The orchestration layer should coordinate work, but PostgreSQL should remain the source of truth for document-level processing state. Prefect manages flow execution, task scheduling, retries, logging, and worker infrastructure; PostgreSQL records which document and index profile are actually complete.

A successful orchestration and state management strategy requires:

Atomic execution boundaries: Tasks should be sufficiently fine-grained to retry independently. A GPU failure during embedding should not require reparsing the source document.

Strict concurrency control: Multiple workers must claim shared work without processing the same job concurrently.

Strict concurrency control: Multiple workers must claim shared work without processing the same job concurrently.

Deterministic state transitions: Every document/profile combination must have a durable lifecycle state.

Idempotent side effects: Repeating a task must not create duplicate vectors or corrupt the active collection.

Observable progress: The system must expose throughput, latency, failure, retry, and backlog metrics.

Version-aware execution: A document may be indexed under several profiles during migration, so state must be keyed by both document version and index profile.

5.1 Flow and task composition

We will use Prefect to coordinate the pipeline while keeping computational work in explicit, independently observable tasks. Prefect provides the workflow boundary; the application database provides durable business state.

The architecture separates responsibilities into:

Parent flow: Coordinates the lifecycle of one document version and one index profile.

CPU and I/O tasks: Load artifacts, validate inputs, construct chunks, and communicate with storage systems.

GPU tasks: Generate dense and sparse representations in controlled batches.

Indexing tasks: Validate vectors and upsert points into the appropriate Qdrant collection.

State-transition tasks: Persist progress, lease information, counts, and failure details.

A conceptual flow is:

from typing import Any
from prefect import flow, task

@task(
retries=2,
retry_delay_seconds=[5, 20],
)
def load_and_chunk_document(
document_version_id: str,
docling_json: dict[str, Any],
index_profile_id: str,
) -> list[dict[str, Any]]:
"""
CPU-bound task.

    Produces canonical chunks using the profile's chunking and
    contextualization configuration.
    """
    # Validate the source artifact and active profile.
    # Construct structurally coherent chunks.
    # Persist or return deterministic chunk records.
    prepared_chunks = []
    return prepared_chunks

@task(
retries=3,
retry_delay_seconds=[15, 60, 180],
)
def embed_chunk_batch(
chunks: list[dict[str, Any]],
index_profile_id: str,
) -> list[dict[str, Any]]:
"""
GPU-bound task.

    Produces dense and sparse representations according to the
    active embedding profile.
    """
    # Run model-specific inference in bounded batches.
    # Validate dense and sparse outputs.
    embedded_chunks = []
    return embedded_chunks

@task(
retries=3,
retry_delay_seconds=[10, 30, 90],
)
def upsert_to_qdrant(
collection_name: str,
records: list[dict[str, Any]],
) -> None:
"""
I/O-bound task.

    Writes deterministic points to Qdrant using idempotent upserts.
    """
    # Upsert validated points.
    # Record the committed batch checkpoint.
    pass

@flow(name="index-arxiv-document")
def index_arxiv_document_flow(
document_version_id: str,
index_profile_id: str,
collection_name: str,
docling_json: dict[str, Any],
) -> None:
"""
Coordinate one document version under one index profile.
"""
chunks = load_and_chunk_document(
document_version_id=document_version_id,
docling_json=docling_json,
index_profile_id=index_profile_id,
)

    # In production, this should be partitioned into bounded batches.
    embedded_records = embed_chunk_batch(
        chunks=chunks,
        index_profile_id=index_profile_id,
    )

    upsert_to_qdrant(
        collection_name=collection_name,
        records=embedded_records,
    )

from prefect import flow, task
from docling.chunking import HybridChunker
from typing import Any

@task(retries=2, retry_delay_seconds=5)
def load_and_chunk_document(docling_json: dict[str, Any]) -> list[dict[str, Any]]:
"""CPU-bound task: Parses JSON DoclingDocument and creates structured chunks.""" # Chunking logic using Docling HybridChunker
...
return prepared_chunks

@task(retries=3, retry_delay_seconds=15)
def embed_chunk_batch(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
"""Compute-bound task: Passes text through the embedding model (e.g., bge-m3).""" # Batched dense and sparse vector generation
...
return embedded_chunks

@task(retries=3, retry_delay_seconds=10)
def upsert_to_qdrant(collection_name: str, records: list[dict[str, Any]]) -> None:
"""I/O-bound task: Persists points into Qdrant using idempotent upsert.""" # Qdrant client upsert call
...

@flow(name="index-arxiv-document")
def index_arxiv_document_flow(document_version_id: str, docling_json: dict[str, Any]) -> None:
chunks = load_and_chunk_document(docling_json)
embedded_records = embed_chunk_batch(chunks)
upsert_to_qdrant(collection_name="arxiv_hybrid_v1", records=embedded_records)

5.2 Work discovery, claiming, and concurrency

When scaling across dozens of distributed workers, naive job assignment (such as querying WHERE status = 'PENDING') causes severe race conditions where multiple workers grab and process the same paper.

To prevent contention, work claiming is handled directly in PostgreSQL using transactional record locks with SELECT ... FOR UPDATE SKIP LOCKED. This allows distributed workers to poll the job queue concurrently and claim available batches in a single atomic query without waiting on or blocking other transactions.

-- Atomically claim up to 10 pending documents for a specific worker
WITH claimed_docs AS (
SELECT id
FROM document_index_jobs
WHERE status = 'PENDING'
ORDER BY created_at ASC
LIMIT 10
FOR UPDATE SKIP LOCKED
)
UPDATE document_index_jobs d
SET
status = 'CLAIMED',
worker_id = :worker_id,
claimed_at = NOW(),
heartbeat_at = NOW()
FROM claimed_docs c
WHERE d.id = c.id
RETURNING d.id, d.document_version_id, d.storage_path;

Worker Concurrency Allocation

Work is partitioned across two specialized Prefect worker pools to balance memory and compute:

I/O Workers: Lightweight CPU workers dedicated to work discovery, document downloading, chunking, and database I/O.

GPU Workers: High-memory GPU workers restricted to batched model inference. Restricting GPU tasks to a dedicated pool with strict concurrency limits prevents multi-threaded PyTorch processes from starving CUDA memory and triggering Out-Of-Memory (OOM) halts.

5.3 Per-document processing state

A central PostgreSQL state table serves as the single source of truth for every paper passing through Pipeline B. This isolates the vector database from operational queue logic and guarantees full traceability back to Pipeline A's raw extraction outputs.

       ┌───────────┐
       │  PENDING  │
       └─────┬─────┘
             │ (Worker claims job)
             ▼
       ┌───────────┐
       │  CLAIMED  │
       └─────┬─────┘
             │ (Parsing & splitting)
             ▼
       ┌───────────┐
       │ CHUNKING  │
       └─────┬─────┘
             │ (Model inference)
             ▼
       ┌───────────┐
       │ EMBEDDING │
       └─────┬─────┘
             │ (Vector DB commit)
             ▼
       ┌───────────┐         (Non-retryable / Exceeded retries)
       │  INDEXED  │         ─────────────────────────────────► ┌──────────┐
       └───────────┘                                            │  FAILED  │
                                                                └──────────┘

The state schema tracks:

document_version_id: Canonical version identifier matching Pipeline A (e.g., 2501.12345v2).

index_profile_id: Deterministic hash of the chunking configuration, embedding model name, and prompt template.

status: Current lifecycle phase (PENDING, CLAIMED, CHUNKING, EMBEDDING, INDEXED, FAILED).

chunk_count: Total number of canonical chunks generated for this version.

worker_id & heartbeat_at: Worker identifier and timestamp for lease management and zombie detection.

error_detail: Structured JSON capturing stack traces, failure categories, and retry counts.

5.4 Retries, failure handling, and recovery

Failures are unavoidable in large-scale data ingestion. The pipeline categorizes all execution exceptions into two distinct paths:

Transient / Retryable Failures: External network timeouts, database connection resets, and temporary GPU memory spikes. Tasks handling these operations are decorated with exponential backoff and jitter (e.g., Prefect's retry_delay_seconds=[5, 20, 60]).

Deterministic / Non-Retryable Failures: Schema assertion errors, corrupted input JSON, dimensional mismatches, or NaN vector values. When a non-retryable failure is caught, the task aborts immediately, writes the full diagnostic payload to error_detail, and updates the document status to FAILED. This isolates the problem without wasting compute cycles on infinite retry loops.

Zombie Job Reclamation

If a worker process dies unexpectedly (e.g., spot instance termination or kernel panic), its claimed documents remain locked in flight. A scheduled lightweight sweeper task runs every 5 minutes to find abandoned jobs and return them to the queue:

-- Reset abandoned jobs where the worker heartbeat has expired
UPDATE document_index_jobs
SET
status = 'PENDING',
worker_id = NULL,
claimed_at = NULL,
retry_count = retry_count + 1
WHERE status IN ('CLAIMED', 'CHUNKING', 'EMBEDDING')
AND heartbeat_at < NOW() - INTERVAL '10 minutes'
AND retry_count < 3;

5.5 Batch checkpoints and observability

Processing scientific corpora involves long-running batch operations that require real-time visibility. Tracking metrics at both the task and system level prevents pipeline drift and surfaces bottlenecks early:

Operational Metrics: Workers emit real-time Prometheus counters and histograms measuring chunking throughput (chunks per second), GPU batch inference latency, and Qdrant upsert duration.

Idempotent Checkpointing: Instead of relying on monolithic transactions that can timeout during massive document uploads, the pipeline writes progress markers. Because point IDs in Qdrant and chunk IDs in Postgres are deterministic (as established in Section 2.6 and 4.3), partial batch writes are completely safe. If a flow fails after committing 80 out of 100 batches, re-running the job simply overwrites the records idempotently without duplicating embeddings.

Artifact Logging: Prefect artifacts log run summaries directly to the dashboard, including total tokens embedded, average chunk length, and distribution of dense vs. sparse term counts.

5.6 Pipeline versioning and migrations

A production RAG system will inevitably change its embedding model, adjust its chunk size, or alter its structural context formatting. Modifying these configurations creates a new Index Profile.

An Index Profile is defined as a hash of the combined pipeline parameters:

$$\text{Index Profile ID} = \text{SHA256}(\text{Chunker Config} + \text{Model Version} + \text{Tokenizer} + \text{Context Template})$$

When an Index Profile changes, previously indexed vectors become mathematically incompatible with the new configuration. To roll out an update across the corpus:

Dual Registration: The database schema tracks documents per (document_version_id, index_profile_id). Updating the profile causes the work discovery queries to detect all existing papers as PENDING for the new profile without altering the state of the active one.

Isolated Reindexing: Workers consume the new profile jobs, chunking and embedding documents into a newly provisioned green collection in Qdrant (e.g., arxiv_hybrid_v2).

Atomic Promotion: The live application continues reading from the blue collection via its alias. Once the green collection achieves 100% ingestion and passes automated retrieval assertions, the Qdrant alias is pointed atomically to arxiv_hybrid_v2, and the old collection is cleanly dropped.

5.7 References

[1] Prefect Documentation: Work Pools, Workers, and Task Concurrency

[2] PostgreSQL Documentation: The Locking Clause (FOR UPDATE SKIP LOCKED)

[3] Kleppmann, M. (2017): Designing Data-Intensive Applications: The Big Ideas Behind Reliable, Scalable, and Maintainable Systems, O'Reilly Media (Ch. 11: Stream Processing and Idempotence).

[4] Brandur Leach (2017): Using PostgreSQL as an Efficient Job Queue

[5] Qdrant Documentation: Collection Aliases and Safe Upgrades

6. Observability and telemetry

6.0 Observability Crash Course & RAG Relevance

Observability is the practice of instrumenting every stage of the vectorization pipeline with structured logging, distributed tracing, and metrics to inspect system behavior from external outputs.

In production RAG systems, ingestion pipelines fail silently. A bug in chunking does not crash the server—it quietly creates 5-token fragments or severs a table from its column headers. A tokenizer mismatch does not raise an exception—it silently truncates text before embedding. Without deep telemetry, engineering teams only discover that their vector pipeline is corrupted weeks later, when users report that the downstream LLM is hallucinating answers to questions whose source documents were supposedly indexed.

This phase is a High operational priority lever. A successful observability strategy requires:

End-to-End Data Lineage: Every vector point in Qdrant can be traced directly back to its exact chunk index, source document version, and parser run.

Hardware Saturation Visibility: Real-time metrics track GPU VRAM allocation, queue drain rates, and batch inference bottlenecks to avoid idle compute costs and memory exhaustion.

Automated Anomaly Gates: Statistical quality assertions detect structural drift, empty chunks, or unnormalized vectors before poisoned records reach production collections.

6.1 Chunk inspection and tracing

When a retrieval query fails or returns irrelevant chunks, diagnosing the root cause requires inspecting the exact string, contextualization prefix, and document offsets that generated the vector.

We instrument our Prefect pipeline with OpenTelemetry (OTel) spans. Each document ingestion run generates a trace, and each pipeline stage—parsing, chunking, embedding, indexing—attaches structured span attributes.

[Trace: index-arxiv-paper-2501.12345v2]
│
├── [Span: docling-canonical-load] ────────── parse_hash: 4f8a... duration: 120ms
│
├── [Span: hybrid-chunking] ───────────────── chunk_count: 48, max_tokens: 512
│ ├── Attribute: chunk[0].id = "9a1b..."
│ ├── Attribute: chunk[0].section = "1 Introduction"
│ └── Attribute: chunk[0].token_len = 384
│
├── [Span: batched-embedding-bge-m3] ──────── batch_size: 16, gpu_vram_alloc: 4.2GB
│
└── [Span: qdrant-upsert-idempotent] ──────── points: 48, latency: 18ms

To enable fast visual inspection without querying the vector database directly, workers write sample chunk artifacts to structured storage during staging. If an engineer suspects chunking degradation after a parser upgrade, they can pull a rendered diff of raw text versus contextualized chunk payloads directly from the run artifacts.

Python

import structlog
from opentelemetry import trace

logger = structlog.get_logger()
tracer = trace.get_tracer("vectorization.pipeline")

def trace_and_log_chunk(document_id: str, chunk_index: int, chunk_payload: dict) -> None:
"""Emits OpenTelemetry attributes and structured JSON logs for chunk lineage."""
with tracer.start_as_current_span("inspect_chunk") as span:
span.set_attribute("doc.id", document_id)
span.set_attribute("chunk.index", chunk_index)
span.set_attribute("chunk.token_count", chunk_payload["token_count"])
span.set_attribute("chunk.heading_path", " > ".join(chunk_payload["heading_path"]))

        logger.info(
            "chunk_constructed",
            doc_id=document_id,
            chunk_index=chunk_index,
            token_count=chunk_payload["token_count"],
            content_preview=chunk_payload["text"][:120],
        )

6.2 Embedding latency and GPU utilization

Model inference is the primary computational bottleneck and financial cost driver of Pipeline B. Processing batches without hardware monitoring leads to two distinct failures:

Underutilization: Small batches leave GPU tensor cores idle, unnecessarily multiplying cloud compute runtime.

CUDA Out-of-Memory (OOM): Variable-length chunks cause sudden memory allocation spikes that terminate worker processes mid-run.

We expose real-time Prometheus metrics from the embedding workers. These metrics distinguish raw batch inference time from network transfer overhead and track memory utilization:

Metric Name

Type

Purpose

embedding_inference_duration_seconds

Histogram

Measures forward-pass compute time across batch sizes.

embedding_tokens_processed_total

Counter

Tracks total throughput across all workers.

gpu_memory_allocated_bytes

Gauge

Monitors active VRAM reserved by PyTorch or ONNX Runtime.

embedding_batch_size_actual

Histogram

Monitors how effectively the batcher groups variable chunks.

Python

import time
import torch
from prometheus_client import Counter, Histogram, Gauge

INFERENCE_TIME = Histogram(
"embedding_inference_duration_seconds",
"Time spent in model.encode() forward pass",
buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)
TOKENS_TOTAL = Counter(
"embedding_tokens_processed_total",
"Total tokens converted to vectors",
)
GPU_VRAM_GAUGE = Gauge(
"gpu_memory_allocated_bytes",
"Active GPU VRAM in bytes",
)

def record_inference_telemetry(token_count: int, start_time: float) -> None:
duration = time.perf_counter() - start_time
INFERENCE_TIME.observe(duration)
TOKENS_TOTAL.inc(token_count)
if torch.cuda.is_available():
GPU_VRAM_GAUGE.set(torch.cuda.memory_allocated())

6.3 Vector database indexing metrics

Ingesting points into Qdrant is an asynchronous two-tier process: records are first committed to the Write-Ahead Log (WAL) and memory buffers, and then merged into the searchable HNSW graph by background optimization threads.

If an ingestion pipeline checks only whether the HTTP upsert request succeeded, it remains blind to collection indexing health. Querying a collection while background optimizations are lagging results in degraded retrieval performance.

We monitor three core Qdrant operational endpoints via Prometheus:

Unindexed Vector Lag (points_count - indexed_vectors_count): Tracks the delta between points written to storage and points indexed into the HNSW graph. A widening delta indicates that ingestion is outpacing the vector database's indexing threads.

Segment Status: Monitors active segment merges. Frequent small upserts cause excessive segment fragmentation, increasing query latency.

Filter-Index Memory Footprint: Measures memory consumed by payload indexes (e.g., document_id, category). Ensures index caches fit entirely within RAM to prevent disk swapping.

Bash

# Check collection status and verify indexed vs total point count

curl -s http://localhost:6333/collections/arxiv_hybrid_v1 | jq '.result | {
status: .status,
optimizer_status: .optimizer_status,
points_count: .points_count,
indexed_vectors_count: .indexed_vectors_count,
segments_count: .segments_count
}'

6.4 Drift and anomaly detection

Data drift in vectorization pipelines happens when unexpected source-document formatting or upstream library changes produce malformed chunks that go unnoticed by basic exception handlers.

To protect collection integrity, workers run automated statistical quality gates prior to any Qdrant write. If a batch fails these assertions, the job halts, flags the document as ANOMALY_DETECTED, and isolates the record for engineering review.

Python

import numpy as np

def run_pre_flight_anomalies_check(
chunks: list[dict],
dense_vectors: list[np.ndarray],
expected_dim: int = 1024
) -> None:
"""Pre-flight assertion gate executing before vector store insertion."""

    # 1. Structural Anomaly: Check for degenerate chunk lengths
    token_lengths = [c["token_count"] for c in chunks]
    if min(token_lengths) < 10:
        raise ValueError(f"Structural Drift: Degenerate sub-chunk detected ({min(token_lengths)} tokens)")
    if max(token_lengths) > 512:
        raise ValueError(f"Budget Breach: Chunk exceeded token limits ({max(token_lengths)} tokens)")

    # 2. Vector Space Anomaly: Check array shapes and values
    for idx, vec in enumerate(dense_vectors):
        if vec.shape[0] != expected_dim:
            raise ValueError(f"Shape Mismatch: Chunk {idx} returned dim {vec.shape[0]}")
        if not np.isfinite(vec).all():
            raise ValueError(f"Vector Corruption: Non-finite values detected in chunk {idx}")

        # 3. Mathematical Anomaly: Enforce unit length (L2 norm = 1.0)
        norm = np.linalg.norm(vec)
        if not np.isclose(norm, 1.0, atol=1e-4):
            raise ValueError(f"Normalization Drift: Chunk {idx} L2 norm is {norm:.4f}, expected 1.0")

Automated Threshold Alerts

Chunk Count Volatility: Alert if a paper version produces $\pm 40\%$ fewer or more chunks than its previous version without a corresponding change in source file size.

Sparse Lexical Sparsity: Alert if the sparse vector representation produces zero active token indices, indicating tokenizer degradation on domain-specific mathematical notation.

Batch Failure Spikes: Alert if non-retryable validation failures exceed $1\%$ of the total active processing queue.

6.5 References

[1] OpenTelemetry Python: Tracing API & SDK Specifications

[2] Prometheus Documentation: Instrumenting Python Applications

[3] Qdrant Documentation: Monitoring and Prometheus Metrics Exporter

[4] Evidently AI (2025): Monitoring Embedding Drift and Data Quality in RAG Pipelines

References:

https://medium.com/the-ai-forum/semantic-chunking-for-rag-f4733025d5f5

https://github.com/docling-project/docling/discussions/191

https://qdrant.tech/articles/vector-search-production/

https://qdrant.tech/course/beginners/module-4/decide-before-you-ingest/

https://github.com/shanojpillai/qdrant-rag-pro?utm_source=gemini

https://yuniko.software/bge-m3-qdrant/?utm_source=gemini#:~:text=Sparse%20Vectors%20(Lexical%20Weights)%20These%20vectors%20maintain,a%20high%20weight.%20ColBERT%20Vectors%20(Token-level%20embeddings)

https://yuniko.software/bge-m3-qdrant/?utm_source=gemini#:~:text=Sparse%20Vectors%20(Lexical%20Weights)%20These%20vectors%20maintain,a%20high%20weight.%20ColBERT%20Vectors%20(Token-level%20embeddings)
