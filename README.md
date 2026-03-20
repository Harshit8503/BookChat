# BookChat:A Real-Time Voice-Interactive RAG Architecture

An enterprise-grade, fully containerized Retrieval-Augmented Generation (RAG) system featuring full-duplex voice interaction, asynchronous data ingestion, and two-stage vector retrieval.

## 🏗 System Architecture

This project abandons standard HTTP request/response loops for the generative phase, utilizing **WebSockets** to achieve ultra-low latency conversational AI. The architecture is split into two heavily decoupled pipelines:

### 1. Asynchronous Ingestion Pipeline (The Brain)
* **Document Parsing:** Utilizes `PyMuPDF` with a custom sliding-window algorithm to chunk text while preserving semantic context.
* **Message Broker:** Offloads heavy processing using **Celery** and **Redis**, preventing CPU-intensive embedding tasks from blocking the main web event loop.
* **Vector Storage:** Generates 384-dimensional embeddings and stores them remotely in a **Pinecone** Serverless index.

### 2. Real-Time Conversational Pipeline (The Mouth)
* **Two-Stage Retrieval:** Queries Pinecone for top-K matches, then passes the results through a **Microsoft MiniLM Cross-Encoder** to mathematically re-rank the chunks based on logical relevance, eliminating hallucination-inducing noise.
* **LPU Generation:** Injects the optimized context into **Groq (Llama-3)** for lightning-fast inference.
* **Streaming Audio:** Uses full-duplex WebSockets to pipe the LLM response to **Sarvam AI's** Text-to-Speech engine, streaming the Indian-accented audio directly back to the browser-native speech recognition UI.

## 🚀 Tech Stack

* **Backend:** FastAPI, Python 3.10+
* **DevOps / Infra:** Docker, Docker Compose
* **Asynchronous Workers:** Celery, Redis
* **Vector Database:** Pinecone
* **LLM Engine:** Groq (llama3-8b-8192)
* **TTS Engine:** Sarvam AI (bulbul:v3)
* **Machine Learning:** `sentence-transformers`, `cross-encoder/ms-marco-MiniLM-L-6-v2`

## 🛠 Local Setup & Deployment

This application is fully containerized. You do not need to install Python libraries locally.

**1. Clone the repository and navigate to the directory.**

**2. Configure Environment Variables**
In the `api/generator.py` and `api/voice.py` files (or via a `.env` file), ensure your API keys are set:
```env
PINECONE_API_KEY=your_key_here
GROQ_API_KEY=your_key_here
SARVAM_API_KEY=your_key_here