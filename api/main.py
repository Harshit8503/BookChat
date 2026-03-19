import os
import shutil
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from .database import engine, Base, get_db
from . import models
from worker.tasks import process_document_task
# Create tables if they don't exist
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Voice RAG API")

# Define where we will save the files
UPLOAD_DIR = "./local_storage"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.get("/health")
async def health_check():
    return {"status": "active", "message": "System is operational"}

@app.get("/db-check")
async def check_database(db: Session = Depends(get_db)):
    doc_count = db.query(models.Document).count()
    return {"status": "success", "total_documents": doc_count}

# --- NEW UPLOAD ENDPOINT ---
@app.post("/upload")
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    file_path = os.path.join(UPLOAD_DIR, file.filename)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not save file: {str(e)}")
    finally:
        file.file.close()

    # Create the record in the DB
    new_doc = models.Document(
        filename=file.filename,
        status="processing"  # <--- CHANGED THIS: It is now instantly marked as processing
    )
    db.add(new_doc)
    db.commit()
    db.refresh(new_doc)

    # --- THE SYSTEM DESIGN MAGIC ---
    # We send the heavy work to the background queue using .delay()
    # The API doesn't wait for this to finish; it moves on immediately.
    process_document_task.delay(file_path=file_path, document_id=new_doc.id)

    return {
        "message": "File uploaded and sent to processing queue",
        "document_id": new_doc.id,
        "filename": new_doc.filename,
        "status": new_doc.status
    }