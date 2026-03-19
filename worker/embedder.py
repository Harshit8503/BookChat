import os
from sentence_transformers import SentenceTransformer
from pinecone import Pinecone
from worker.utils import extract_text_from_pdf, chunk_text
from dotenv import load_dotenv
load_dotenv()
# 1. Load the Open-Source Embedding Model
# all-MiniLM-L6-v2 is incredibly fast, lightweight, and perfect for CPU processing
print("Loading embedding model...")
model = SentenceTransformer('all-MiniLM-L6-v2')

# 2. Initialize Pinecone
# (In production, we will load this from the .env file)
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = "voice-rag"

pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(INDEX_NAME)

def process_and_embed_document(file_path: str, document_id: int):
    """
    The master function that connects extraction, chunking, and embedding.
    """
    print(f"Processing Document ID: {document_id}")
    
    # Step 1: Extract and Chunk (Using the custom logic we just built!)
    raw_text = extract_text_from_pdf(file_path)
    chunks = chunk_text(raw_text, chunk_size=1000, overlap=200)
    print(f"Created {len(chunks)} chunks. Generating embeddings...")

    # Step 2: Generate Vectors
    # The model converts a list of strings into a dense matrix of 384-dimensional floats
    embeddings = model.encode(chunks)

    # Step 3: Prepare Data for Pinecone
    # Pinecone requires a specific format: (id, vector, metadata)
    vectors_to_upsert = []
    for i, (chunk_text_content, embedding) in enumerate(zip(chunks, embeddings)):
        vector_id = f"doc_{document_id}_chunk_{i}"
        
        metadata = {
            "document_id": document_id,
            "chunk_index": i,
            "text": chunk_text_content # We store the actual text here so the LLM can read it later!
        }
        
        vectors_to_upsert.append((vector_id, embedding.tolist(), metadata))

    # Step 4: Batch Upsert to Pinecone
    # We upload in batches of 100 to avoid overwhelming the network
    batch_size = 100
    for i in range(0, len(vectors_to_upsert), batch_size):
        batch = vectors_to_upsert[i : i + batch_size]
        index.upsert(vectors=batch)
        print(f"Upserted batch {i} to {i + len(batch)}...")

    print("Successfully embedded and stored document in Pinecone!")
    return True

# --- Temporary Test Block ---
if __name__ == "__main__":
    # Point this to your actual PDF in the local_storage folder
    test_file = "./local_storage/Harshit_CV 6.pdf"
    
    # We will pretend this is document ID 1 from our SQLite database
    process_and_embed_document(test_file, document_id=1)