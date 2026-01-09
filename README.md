# 🧠 AI Study Companion

Your personal AI tutor powered by **Retrieval-Augmented Generation (RAG)** — study smarter, not harder.

## ✨ What It Does

- **Upload PDFs** → Your lecture notes, textbooks, study materials
- **Ask Questions** → Natural language questions about your syllabus
- **Get Answers** → Exam-ready answers directly from your material (no hallucinations!)
- **See Sources** → Know exactly which pages answered your question

Unlike ChatGPT, this stays true to **your syllabus**. It only answers from your material.

## 🎯 Why This Project Matters

**Problem:**
- PDFs are long
- Finding exam-relevant answers is hard
- Students waste time rereading notes
- ChatGPT hallucinates and uses outside data

**Solution:**
- Convert PDFs into semantic vectors
- Retrieve most relevant content
- Generate answers from **only** what you uploaded
- Real industry technique used by enterprise AI products

## 🔄 How It Works (Architecture)

```
PDF → Text → Chunks → Embeddings → Vector DB (FAISS)
                                       ↓
User Question → Embedding → Similarity Search
                                       ↓
                        Relevant Content Retrieved
                                       ↓
               LLM (Gemma/Mistral via Ollama)
                                       ↓
                            Exam-Ready Answer
```

### Core Components

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **PDF Processing** | PyMuPDF | Extract text from PDFs |
| **Text Chunking** | Python | Split into meaningful chunks |
| **Embeddings** | sentence-transformers | Convert text to semantic vectors |
| **Vector DB** | FAISS | Fast similarity search |
| **LLM** | Ollama (Gemma/Mistral) | Generate answers locally |
| **Backend** | FastAPI | REST API for processing |
| **Frontend** | Streamlit | User-friendly web UI |

## 🚀 Quick Start

### Prerequisites

- **Python 3.10+**
- **Ollama** (for local LLM)
- **pip** or **conda**

### 1. Install Ollama

Download from [ollama.ai](https://ollama.ai)

Start Ollama and pull Gemma:
```bash
ollama pull gemma
ollama serve
```
Keep this running in a separate terminal.

### 2. Clone & Setup

```bash
cd d:\AI Study Companion

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1  # Windows PowerShell

# Install dependencies
pip install -r backend\requirements.txt
pip install -r frontend\requirements.txt
```

### 3. Start Backend (Terminal 1)

```bash
cd d:\AI Study Companion
python -m uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 4. Start Frontend (Terminal 2)

```bash
cd d:\AI Study Companion
streamlit run frontend\app.py --server.port 8501
```

You should see:
```
You can now view your Streamlit app in your browser.
Local URL: http://localhost:8501
```

### 5. Use the App

1. Open http://localhost:8501 in your browser
2. Go to **"📤 Upload Material"** tab
3. Upload a PDF (e.g., lecture notes)
4. Wait for processing (first time downloads embeddings model)
5. Go to **"❓ Ask Questions"** tab
6. Ask anything about your material!

## 📁 Project Structure

```
ai-study-companion/
├── backend/
│   ├── app.py                    # FastAPI main server
│   ├── config.py                 # Configuration settings
│   ├── core/
│   │   ├── pdf_processor.py      # PDF extraction
│   │   ├── text_chunker.py       # Text segmentation
│   │   ├── embeddings.py         # Vector embeddings
│   │   ├── vector_store.py       # FAISS database
│   │   └── rag_pipeline.py       # Complete RAG system
│   ├── routes/
│   │   ├── upload.py             # Upload endpoint
│   │   └── query.py              # Q&A endpoint
│   └── requirements.txt           # Python dependencies
│
├── frontend/
│   ├── app.py                    # Streamlit UI
│   └── requirements.txt           # Frontend dependencies
│
├── data/
│   ├── uploads/                  # Uploaded PDFs
│   └── vectors/                  # FAISS indices
│
├── .env.example                  # Environment template
├── .gitignore
├── requirements-dev.txt          # Dev tools
└── README.md
```

## ⚙️ Configuration

Edit [backend/config.py](backend/config.py) to customize:

```python
# Model choices
EMBEDDING_MODEL = "all-MiniLM-L6-v2"  # Fast & accurate
OLLAMA_MODEL = "gemma"  # Change to "mistral" for more powerful

# RAG tuning
CHUNK_SIZE = 500  # Characters per chunk
TOP_K = 5  # Number of results to retrieve
```

## 📚 API Reference

### Upload PDF
```bash
curl -X POST "http://localhost:8000/api/upload/pdf" \
  -F "file=@notes.pdf"
```

**Response:**
```json
{
  "success": true,
  "pdf_name": "notes.pdf",
  "pages": 50,
  "chunks_created": 120,
  "vectors_stored": 120,
  "message": "Processed 120 chunks from PDF"
}
```

### Ask Question
```bash
curl -X POST "http://localhost:8000/api/query/ask" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Explain demand paging",
    "top_k": 5
  }'
```

**Response:**
```json
{
  "success": true,
  "question": "Explain demand paging",
  "answer": "Demand paging is a technique where pages...",
  "sources": [
    {
      "page": "--- Page 45 ---",
      "relevance_score": 0.95
    }
  ]
}
```

## 🔥 Advanced Features (Future)

- **Exam Mode**: Auto-adjust answer length (2 marks vs 10 marks)
- **MCQ Generator**: Auto-generate questions from material
- **Study Summaries**: Chapter highlights & revision notes
- **Multi-PDF Search**: Query across multiple books simultaneously
- **React Frontend**: Replace Streamlit with production UI

## 🐛 Troubleshooting

### "Cannot connect to backend"
```
❌ Make sure FastAPI is running on http://localhost:8000
✅ Check: python -m uvicorn backend.app:app --reload
```

### "Cannot connect to Ollama"
```
❌ Make sure Ollama is running
✅ Check: ollama serve
✅ Verify: curl http://localhost:11434/api/tags
```

### "Embeddings model not found"
```
❌ First run downloads the model (300MB+)
✅ Wait patiently, check internet connection
✅ Manual download: from sentence_transformers import SentenceTransformer
                    SentenceTransformer('all-MiniLM-L6-v2')
```

### "Answer quality is poor"
```
✅ Upgrade LLM: Change OLLAMA_MODEL = "mistral" (more powerful)
✅ Adjust chunking: Decrease CHUNK_SIZE for finer granularity
✅ Increase TOP_K: Retrieve more context
```

## 💡 Learning Value

This project teaches:
- **RAG Architecture** (the hot topic in AI startups)
- **Vector Databases** (FAISS fundamentals)
- **Embeddings** (semantic search, not keywords)
- **API Design** (FastAPI best practices)
- **Prompt Engineering** (how to prevent hallucinations)
- **LLM Integration** (local LLM, privacy-first)
- **Full-Stack Development** (backend + frontend)

## 🏢 Production Readiness

This is **not a toy**:
- ✅ Uses industry-standard RAG
- ✅ Scales horizontally (add more PDFs, no code change)
- ✅ Local LLM (no API costs, no privacy leaks)
- ✅ Clean architecture (easy to extend)
- ✅ Async backend (FastAPI handles concurrency)

Similar architecture used by:
- Chat with PDFs
- Enterprise knowledge bots
- Document Q&A products

## 🤝 Contributing

Want to extend this?

1. **Better Chunking**: Implement semantic chunking
2. **Advanced RAG**: Add reranking, HyDE, etc.
3. **React Frontend**: Professional UI
4. **Caching**: Redis for faster responses
5. **Analytics**: Track question patterns

## 📖 References

- [RAG Papers](https://arxiv.org/search/?query=retrieval+augmented+generation)
- [FAISS Documentation](https://github.com/facebookresearch/faiss)
- [sentence-transformers](https://www.sbert.net/)
- [Ollama](https://ollama.ai/)
- [FastAPI Docs](https://fastapi.tiangolo.com/)

## 📝 License

MIT License - Use freely for learning and projects

## 🎯 Next Steps

1. ✅ Get it running (you're here!)
2. Upload some PDFs
3. Ask questions and iterate
4. Tweak configs based on answer quality
5. Consider React frontend for production
6. Deploy to cloud (AWS/GCP/Azure)

---

**Happy studying! 🚀**

*Built with RAG, powered by local LLMs, exam-ready answers.*
