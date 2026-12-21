from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings



app = FastAPI(title=settings.app_name, description="Tenant RAG")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.get("/")
def read_root():
    return {"message": "Health status 200"}
