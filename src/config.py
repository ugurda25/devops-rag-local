"""
Konfigürasyon dosyası — tüm sabit değerler ve parametreler burada tanımlanır.
Hem yerel (local) hem de bulut (Streamlit Cloud) modunda çalışır.
"""

import os

# ─── Çalışma Modu ─────────────────────────────────────────────────────────────
# Streamlit Cloud'da Ollama çalışmaz → API tabanlı LLM kullanılır
# Yerelde Ollama kullanılır
OLLAMA_BASE_URL = os.environ.get(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

# Bulut ortamında Ollama'nın çalışıp çalışmadığını kontrol et
import urllib.request
def _ollama_available() -> bool:
    try:
        urllib.request.urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
        return True
    except Exception:
        return False

# ─── Proje Kök Dizini ────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ─── Veri Yolları ─────────────────────────────────────────────────────────────
DATA_DIR = os.path.join(BASE_DIR, "data")
VECTORSTORE_DIR = os.path.join(BASE_DIR, "vectorstore")

# ─── Embedding Modeli ─────────────────────────────────────────────────────────
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# ─── Yerel LLM (Ollama) ──────────────────────────────────────────────────────
OLLAMA_MODEL_NAME = os.environ.get("OLLAMA_MODEL_NAME", "qwen2.5-coder")

# ─── Metin Parçalama (Chunking) Parametreleri ────────────────────────────────
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

# ─── Retrieval Parametreleri ──────────────────────────────────────────────────
RETRIEVAL_TOP_K = 4
BM25_TOP_K = 4

# ─── ChromaDB Koleksiyon Adı ─────────────────────────────────────────────────
CHROMA_COLLECTION_NAME = "devops_docs"

# ─── Desteklenen Dosya Uzantıları ─────────────────────────────────────────────
SUPPORTED_EXTENSIONS = [".pdf", ".md", ".txt"]

# ─── Streamlit Ayarları ──────────────────────────────────────────────────────
APP_TITLE = "DevOps & IT Troubleshooting Asistanı"
APP_ICON = "🔧"
