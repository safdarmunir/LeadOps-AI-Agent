# RAG Retrieval Evaluation - Phase 4

The RAG layer indexes only PDF, TXT, and Markdown knowledge documents. It is designed for synthetic/demo content and uses a deterministic local embedding provider by default.

## Ingestion and chunking

1. An administrator uploads a supported file.
2. The local storage provider saves it outside the database; an S3 provider can replace it later.
3. Text extraction decodes TXT/Markdown safely or extracts PDF text with `pypdf`.
4. Whitespace is normalized, then text is split with configurable character chunking.
5. Each chunk retains filename, source type, and `chunk_index` metadata.
6. Embeddings are stored as `vector(128)` in PostgreSQL pgvector. The isolated test database uses JSON embedding values with the same API.

Environment controls:

```text
EMBEDDING_PROVIDER=mock
EMBEDDING_MODEL=leadops-deterministic-128
EMBEDDING_DIMENSIONS=128
KNOWLEDGE_CHUNK_SIZE=800
KNOWLEDGE_CHUNK_OVERLAP=120
```

`chunk_overlap` must be lower than `chunk_size`.

## Metrics

The evaluator calculates:

- Precision@K: relevant retrieved chunks divided by K.
- Recall@K: relevant chunks retrieved divided by all relevant chunks.
- Hit Rate: whether at least one relevant chunk appears in the top K.
- MRR: reciprocal rank of the first relevant chunk.

Run the synthetic evaluation dataset:

```bash
cd backend
python -m app.rag.evaluation --dataset ../ml/datasets/synthetic_rag_evaluation.jsonl --top-k 5
```

The dataset is a lightweight, reproducible fixture containing expected and retrieved synthetic chunk identifiers. In a production evaluation run, populate `retrieved_chunk_ids` from actual search responses and use reviewer-labeled relevant chunk identifiers.

## Citation guarantee

Knowledge answers are composed from retrieved chunks and cite the exact `filename#chunk-index` for every excerpt. The LLM is not allowed to invent citation identifiers: retrieved source metadata is the sole citation source.
