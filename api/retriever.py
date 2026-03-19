import os
import numpy as np
from sentence_transformers import SentenceTransformer, CrossEncoder
from pinecone import Pinecone
from dotenv import load_dotenv
load_dotenv()
# 1. Initialize the Bi-Encoder (For fast Pinecone vector search)
print("Loading Bi-Encoder model...")
embedder = SentenceTransformer('all-MiniLM-L6-v2')

# 2. Initialize the Cross-Encoder (For deep logical re-ranking)
# This model was trained by Microsoft specifically for reading comprehension
print("Loading Cross-Encoder model...")
cross_encoder = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = "voice-rag"

pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(INDEX_NAME)

def retrieve_and_rerank(query: str, document_id: int, top_k_final: int = 3) -> list[str]:
    """
    The Advanced 2-Stage Retrieval Pipeline.
    """
    print(f"\n[Stage 1] Vector Search for: '{query}'")
    
    # We fetch more chunks than we actually need (e.g., 15) to cast a wide net
    fetch_k = 15 
    query_vector = embedder.encode(query).tolist()

    search_results = index.query(
        vector=query_vector,
        top_k=fetch_k,
        include_metadata=True,
        filter={"document_id": {"$eq": document_id}}
    )

    # Extract the raw text from Pinecone's results
    initial_chunks = [match['metadata']['text'] for match in search_results['matches']]
    
    if not initial_chunks:
        return []

    print(f"[Stage 2] Cross-Encoder Re-ranking {len(initial_chunks)} chunks...")

    # We create pairs of [Query, Chunk] for the model to read together
    cross_inp = [[query, chunk] for chunk in initial_chunks]
    
    # The Cross-Encoder scores the true logical relevance of each pair
    cross_scores = cross_encoder.predict(cross_inp)

    # We sort our chunks based on these new, highly accurate scores (highest to lowest)
    # np.argsort returns the indices of the sorted array. [::-1] reverses it to descending.
    sorted_indices = np.argsort(cross_scores)[::-1]
    
    # Keep only the absolute best chunks
    best_chunks = []
    for idx in sorted_indices[:top_k_final]:
        best_chunks.append(initial_chunks[idx])
        print(f"-> Selected chunk with Cross-Encoder score: {cross_scores[idx]:.4f}")

    return best_chunks

# --- Temporary Test Block ---
if __name__ == "__main__":
    # Change the document_id to match your uploaded PDF
    test_query = "Which society i was part of?"
    
    try:
        results = retrieve_and_rerank(query=test_query, document_id=1, top_k_final=3)
        print("\n--- FINAL RE-RANKED RESULTS ---")
        for i, res in enumerate(results):
            print(f"\nResult {i+1}:\n{res[:250]}...") 
    except Exception as e:
        print(f"Error during retrieval: {e}")