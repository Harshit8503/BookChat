import os
from groq import Groq
from dotenv import load_dotenv
load_dotenv()
# Initialize the Groq client
# (In production, load this from your .env file)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
client = Groq(api_key=GROQ_API_KEY)

def generate_answer(query: str, context_chunks: list[str]) -> str:
    """
    Takes the user's question and the highly accurate re-ranked chunks,
    and forces the LLM to answer using ONLY that information.
    """
    # Combine the chunks into a single readable block of text
    formatted_context = "\n\n---\n\n".join(context_chunks)
    
    # THE SYSTEM DESIGN FLEX: Strict Prompt Engineering
    # We strictly bound the LLM to prevent hallucinations. If the answer isn't 
    # in the context, it must admit it doesn't know.
    system_prompt = (
        "You are an intelligent, conversational AI assistant. "
        "You are interacting with a user via voice, so keep your answers concise, "
        "natural, and easy to listen to. Do not use complex markdown formatting.\n\n"
        "You will be provided with context from a specific document. "
        "You must answer the user's question using ONLY the provided context. "
        "If the answer is not contained in the context, politely state that you "
        "do not have that information."
    )
    
    user_prompt = f"Context Information:\n{formatted_context}\n\nUser Question: {query}"

    print("Sending prompt to Groq (Llama-3)...")
    
    # Call the Groq API
    # We use llama3-8b-8192 because it is blisteringly fast for RAG tasks
    chat_completion = client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            }
        ],
        model="llama-3.3-70b-versatile",
        temperature=0.3, # Low temperature ensures factual accuracy over creativity
    )

    return chat_completion.choices[0].message.content