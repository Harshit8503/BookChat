import fitz  # This is PyMuPDF
import re

def extract_text_from_pdf(file_path: str) -> str:
    """
    Highly optimized PDF text extraction.
    Reads the document page by page and cleans up messy whitespace.
    """
    doc = fitz.open(file_path)
    full_text = []
    
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text("text")
        
        # Clean up the text: replace multiple newlines/spaces with a single space
        cleaned_text = re.sub(r'\s+', ' ', text).strip()
        full_text.append(cleaned_text)
        
    return " ".join(full_text)

def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    """
    A sliding-window chunking algorithm.
    Ensures that chunks overlap so context is never lost at the boundaries.
    """
    # First, split the entire book into sentences using a regex
    # This ensures we don't cut a word or sentence in half!
    sentences = re.split(r'(?<=[.!?]) +', text)
    
    chunks = []
    current_chunk = []
    current_length = 0
    
    for sentence in sentences:
        sentence_length = len(sentence)
        
        # If adding this sentence exceeds our chunk size, save the chunk
        if current_length + sentence_length > chunk_size and current_chunk:
            chunks.append(" ".join(current_chunk))
            
            # SLIDING WINDOW LOGIC: 
            # Keep the last few sentences from the previous chunk to create the overlap
            overlap_length = 0
            overlap_chunk = []
            
            for prev_sentence in reversed(current_chunk):
                if overlap_length + len(prev_sentence) <= overlap:
                    overlap_chunk.insert(0, prev_sentence)
                    overlap_length += len(prev_sentence)
                else:
                    break
            
            current_chunk = overlap_chunk
            current_length = overlap_length
            
        current_chunk.append(sentence)
        current_length += sentence_length
        
    # Catch any remaining text
    if current_chunk:
        chunks.append(" ".join(current_chunk))
        
    return chunks