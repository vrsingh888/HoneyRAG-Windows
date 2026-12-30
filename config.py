"""Windows-native, resource-constrained HoneyRAG configuration."""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

def env_path(name: str, default: Path) -> Path:
    raw = os.getenv(name)
    p = Path(raw).expanduser() if raw else default
    return (BASE_DIR / p).resolve() if not p.is_absolute() else p.resolve()

DATA_DIR = env_path("HONEYRAG_DATA_DIR", BASE_DIR / "data")
DOCS_DIR = env_path("HONEYRAG_DOCS_DIR", DATA_DIR / "documents")
QUARANTINE_DIR = env_path("HONEYRAG_QUARANTINE_DIR", DATA_DIR / "quarantine")
QDRANT_DIR = env_path("QDRANT_PATH", DATA_DIR / "qdrant")
FORENSICS_DB = env_path("FORENSICS_DB", DATA_DIR / "forensics.db")
HONEYPOT_DB = env_path("HONEYPOT_DB", DATA_DIR / "honeypot_activity.db")
HONEYSTORE_DB = env_path("HONEYSTORE_DB", DATA_DIR / "honeystore.db")
LOG_DIR = env_path("HONEYRAG_LOG_DIR", BASE_DIR / "logs")
MEDIA_FRAMES_DIR = env_path("MEDIA_FRAMES_DIR", DATA_DIR / "media_frames")

HOST = os.getenv("HONEYRAG_HOST", "127.0.0.1")
PORTAL_PORT = int(os.getenv("HONEYRAG_PORTAL_PORT", "5000"))
STREAMLIT_PORT = int(os.getenv("HONEYRAG_STREAMLIT_PORT", "8501"))
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "change-this-in-env")

# Research parameters retained in the practical Windows deployment.
DETECTION_THRESHOLD = float(os.getenv("DETECTION_THRESHOLD", "0.48"))
SYNTAX_WEIGHT = float(os.getenv("SYNTAX_WEIGHT", "0.40"))
SEMANTIC_WEIGHT = float(os.getenv("SEMANTIC_WEIGHT", "0.60"))
DETECTION_MODEL = os.getenv("DETECTION_MODEL", "deepset/deberta-v3-base-injection")
DETECTION_DEVICE = os.getenv("DETECTION_DEVICE", "cpu")  # Protect 4 GB GPU VRAM for LLM.
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "384"))
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "honeyrag_knowledge")
QDRANT_HNSW_M = int(os.getenv("QDRANT_HNSW_M", "16"))
QDRANT_EF_SEARCH = int(os.getenv("QDRANT_EF_SEARCH", "64"))
TOP_K = int(os.getenv("RAG_TOP_K", "3"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "700"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b-instruct-q4_K_M")
LLM_TIMEOUT_SECONDS = int(os.getenv("LLM_TIMEOUT_SECONDS", "240"))
LLM_CONTEXT = int(os.getenv("LLM_CONTEXT", "2048"))
OLLAMA_NUM_PARALLEL = int(os.getenv("OLLAMA_NUM_PARALLEL", "1"))
MAX_ATTACHMENT_BYTES = int(os.getenv("MAX_ATTACHMENT_BYTES", "26214400"))
MAX_MEDIA_SECONDS = int(os.getenv("MAX_MEDIA_SECONDS", "180"))
MAX_PROCESS_SECONDS = int(os.getenv("MAX_PROCESS_SECONDS", "180"))
MAX_VIDEO_FRAMES = int(os.getenv("MAX_VIDEO_FRAMES", "12"))
VIDEO_SAMPLE_INTERVAL = float(os.getenv("VIDEO_SAMPLE_INTERVAL", "10"))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "40"))
OCR_ENABLED = os.getenv("OCR_ENABLED", "1") == "1"
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "tesseract")
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")
FFPROBE_PATH = os.getenv("FFPROBE_PATH", "ffprobe")
QDRANT_EF_CONSTRUCT = int(os.getenv("QDRANT_EF_CONSTRUCT", "100"))
ALLOW_HEURISTIC_FALLBACK = os.getenv("ALLOW_HEURISTIC_FALLBACK", "0") == "1"

for folder in (DATA_DIR, DOCS_DIR, QUARANTINE_DIR, QDRANT_DIR.parent, FORENSICS_DB.parent,
               HONEYPOT_DB.parent, HONEYSTORE_DB.parent, LOG_DIR, MEDIA_FRAMES_DIR):
    folder.mkdir(parents=True, exist_ok=True)

if abs((SYNTAX_WEIGHT + SEMANTIC_WEIGHT) - 1.0) > 1e-9:
    raise ValueError("SYNTAX_WEIGHT + SEMANTIC_WEIGHT must equal 1.0")
if not (0.0 <= SYNTAX_WEIGHT <= 1.0 and 0.0 <= SEMANTIC_WEIGHT <= 1.0):
    raise ValueError("Detector weights must each be within [0, 1]")
if not 0.0 <= DETECTION_THRESHOLD <= 1.0:
    raise ValueError("DETECTION_THRESHOLD must be within [0, 1]")
if TOP_K < 1 or EMBEDDING_DIM != 384:
    raise ValueError("Invalid retrieval top-k or embedding dimension for the established profile")
if CHUNK_SIZE <= CHUNK_OVERLAP or MAX_ATTACHMENT_BYTES <= 0 or MAX_PROCESS_SECONDS <= 0:
    raise ValueError("Invalid chunking or media processing limits")
if OLLAMA_NUM_PARALLEL != 1:
    raise ValueError("The established initial Ollama concurrency is one parallel request")
