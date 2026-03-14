from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from .database import engine, Base, get_db
from . import models

# This command tells SQLAlchemy to create the tables in the database
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Voice RAG API")

@app.get("/health")
async def health_check():
    return {"status": "active", "message": "System is operational"}

# A quick test endpoint to see if our database works
@app.get("/db-check")
async def check_database(db: Session = Depends(get_db)):
    """
    Queries the database to count how many documents exist.
    """
    doc_count = db.query(models.Document).count()
    return {"status": "success", "total_documents_in_db": doc_count}