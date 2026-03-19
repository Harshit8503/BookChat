from celery import Celery
import os
import sys

# Add the parent directory to the path so the worker can find the database models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api.database import SessionLocal
from api import models

from worker.embedder import process_and_embed_document

# Initialize the Celery App
# We will use a local Redis server as the message broker
celery_app = Celery(
    "rag_tasks",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0"
)

@celery_app.task(name="process_document_task")
def process_document_task(file_path: str, document_id: int):
    """
    This function will run in the background. 
    It embeds the document and updates the SQLite database status.
    """
    db = SessionLocal()
    try:
        # 1. Run the heavy AI pipeline
        success = process_and_embed_document(file_path, document_id)
        
        # 2. Update the database to reflect completion
        if success:
            doc = db.query(models.Document).filter(models.Document.id == document_id).first()
            if doc:
                doc.status = "ready"
                db.commit()
                print(f"Document {document_id} marked as ready in DB!")
                
    except Exception as e:
        # If it fails, log it in the database so the frontend can show an error
        doc = db.query(models.Document).filter(models.Document.id == document_id).first()
        if doc:
            doc.status = "failed"
            db.commit()
        print(f"Failed to process document {document_id}: {str(e)}")
    finally:
        db.close()