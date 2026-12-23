#question on which you can test it 
1. Durgesh worked on mira ai, google , aci , Microsoft 
2. Durgesh worked is an ai engineer 
3. Durgesh worked on frontend sometimes and he is frontend developer as well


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


