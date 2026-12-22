# GroundCheck AI Backend

FastAPI backend for document-grounded answer verification.

## Persistence

- Supabase Postgres: guest sessions, document metadata/chunks, verification history
- Supabase Storage: private original PDF/TXT uploads
- Pinecone: document embeddings
- OS temporary directory: short-lived upload staging during parsing only

The Supabase Storage service-role key is backend-only. Never expose it through the
React application or a `VITE_` environment variable.

## Database migration

```bash
alembic upgrade head
```

## Run locally

```bash
python -m uvicorn main:app --reload --reload-dir backend --reload-dir rag
```

The private storage bucket configured by `SUPABASE_STORAGE_BUCKET` is created on
the first upload when the service-role key has sufficient permissions.
