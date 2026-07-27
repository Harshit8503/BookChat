import os
import shutil
import json
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from .database import engine, Base, get_db
from . import models
from worker.tasks import process_document_task
from pydantic import BaseModel
from api.retriever import retrieve_and_rerank
from api.generator import generate_answer
from fastapi import WebSocket, WebSocketDisconnect
from api.voice import stream_text_to_speech
from fastapi.responses import FileResponse
# Create tables if they don't exist
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Voice RAG API")

# Define where we will save the files
UPLOAD_DIR = "./local_storage"
os.makedirs(UPLOAD_DIR, exist_ok=True)
@app.get("/")
async def serve_homepage():
    """
    Serves the main HTML interface when a user visits the root URL.
    """
    return FileResponse("index.html")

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
# We use Pydantic to strictly define what the frontend is allowed to send us
class QuestionRequest(BaseModel):
    document_id: int
    query: str

@app.post("/ask")
async def ask_question(request: QuestionRequest):
    """
    The master endpoint. Takes a question, finds the context, and generates an answer.
    """
    try:
        # Step 1: Retrieve and Re-rank the best chunks from Pinecone
        # (This uses the Cross-Encoder pipeline we just built)
        best_chunks = retrieve_and_rerank(
            query=request.query, 
            document_id=request.document_id, 
            top_k_final=3
        )
        
        if not best_chunks:
            return {"answer": "I couldn't find any relevant information in that document to answer your question."}
            
        # Step 2: Generate the final answer using Groq
        final_answer = generate_answer(
            query=request.query,
            context_chunks=best_chunks
        )
        
        return {
            "query": request.query,
            "answer": final_answer,
            "chunks_used": len(best_chunks)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.websocket("/ws/talk")
async def websocket_endpoint(websocket: WebSocket):
    """
    The Real-Time Voice Pipeline.
    Listens for a question, runs RAG, and streams audio back.
    """
    await websocket.accept()
    print("User connected to the voice stream!")
    
    try:
        while True:
            # 1. Wait for the user to send a message via WebSocket
            data = await websocket.receive_text()
            request = json.loads(data)
            
            query = request.get("query")
            document_id = int(request.get("document_id"))
            
            print(f"Received voice-request for Doc {document_id}: {query}")

            # 2. Retrieve the context (Pinecone + Cross-Encoder)
            best_chunks = retrieve_and_rerank(query, document_id, top_k_final=3)
            
            # 3. Generate the answer (Groq / Llama-3)
            if not best_chunks:
                answer = "I couldn't find anything about that in the document."
            else:
                answer = generate_answer(query, best_chunks)
            
            # Send the text back so the UI can display it
            await websocket.send_json({"type": "text", "data": answer})
            
            # 4. Convert to Speech and Stream it (Sarvam AI)
            # In a fully optimized production app, we would stream this sentence-by-sentence.
            # For this MVP, we stream the whole answer block.
            await stream_text_to_speech(answer, websocket)
            
    except WebSocketDisconnect:
        print("User disconnected.")
    except Exception as e:
        print(f"WebSocket Error: {e}")
        await websocket.close()    