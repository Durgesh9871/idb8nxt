GroundCheck AI — Document-Grounded Answer Verification
GroundCheck AI verifies whether statements in an AI-generated answer are supported by a selected reference document. It decomposes compound answers into atomic claims, retrieves evidence for each claim, reranks the evidence, and labels every claim as SUPPORTED, CONTRADICTED, or UNSUPPORTED with citations and confidence scores.
1. Run the project locally
Prerequisites
- Python 3.11
- Node.js 20+
- PostgreSQL/Supabase database
- Supabase Storage
- Pinecone index with 3,072 dimensions
- Gemini and Groq API keys
Backend setup — Windows PowerShell
git clone https://github.com/Durgesh9871/idb8nxt.git
cd idb8nxt

# Install uv if it is not already installed
python -m pip install uv

# Create and activate the Python 3.11 virtual environment
uv venv --python 3.11
.\.venv\Scripts\Activate.ps1

# Install dependencies
uv pip install -r requirements.txt

# Create the local environment file
Copy-Item .env.example .env
If PowerShell blocks activation, run this once in the current terminal:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
Add the following configuration to .env:
ENVIRONMENT=development
FRONTEND_ORIGIN=http://localhost:5173

DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:PORT/postgres

GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key

PINECONE_API_KEY=your_pinecone_api_key
PINECONE_INDEX_NAME=groundcheck
PINECONE_NAMESPACE=policy-documents

SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your_backend_only_service_role_key
SUPABASE_STORAGE_BUCKET=reference-documents

COOKIE_SECURE=false
COOKIE_SAMESITE=lax
Never expose SUPABASE_SERVICE_ROLE_KEY in React, Vercel, a VITE_ variable, or source control.

Apply database migrations and start FastAPI:
alembic upgrade head
python -m uvicorn main:app --reload --reload-dir backend --reload-dir rag
The backend is available at:
- API: http://localhost:8000
- Swagger documentation: http://localhost:8000/docs
To ingest system documents placed in the configured data directory:
python -m backend.scripts.index_pending_documents
