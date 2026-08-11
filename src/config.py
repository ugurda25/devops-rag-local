"""
Konfigürasyon dosyası — tüm sabit değerler ve parametreler burada tanımlanır.
Proje genelinde tutarlılık sağlamak için merkezi yapılandırma sağlar.
"""

import os

# ─── Proje Kök Dizini ────────────────────────────────────────────────────────
# Bu dosyanın bulunduğu dizin = proje kök dizini (devops-rag-local/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ─── Veri Yolları ─────────────────────────────────────────────────────────────
# Dokümanların bulunduğu dizin (PDF, TXT, MD dosyaları)
DATA_DIR = os.path.join(BASE_DIR, "data")

# ChromaDB vektör veritabanının kaydedileceği dizin
VECTORSTORE_DIR = os.path.join(BASE_DIR, "vectorstore")

# ─── Embedding Modeli ─────────────────────────────────────────────────────────
# HuggingFace üzerinden indirilen yerel embedding modeli
# all-MiniLM-L6-v2: Hafif (80MB), hızlı, CPU dostu, 384 boyutlu vektör üretir
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

# ─── Yerel LLM (Ollama) ──────────────────────────────────────────────────────
# Ollama tarafından sunulan yerel dil modeli adı
# qwen2.5-coder: DevOps/kod görevleri için optimize edilmiş, ~5GB
OLLAMA_MODEL_NAME = "qwen2.5-coder"

# Ollama API adresi (varsayılan: localhost:11434)
OLLAMA_BASE_URL = "http://localhost:11434"

# ─── Metin Parçalama (Chunking) Parametreleri ────────────────────────────────
# RecursiveCharacterTextSplitter için optimal değerler:
# - chunk_size: 1000 karakter (bir parçanın maksimum uzunluğu)
# - chunk_overlap: 150 karakter (parçalar arası örtüşme, bağlam kaybını önler)
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

# ─── Retrieval Parametreleri ──────────────────────────────────────────────────
# Vektör aramasında döndürülecek maksimum parça sayısı
RETRIEVAL_TOP_K = 4

# BM25 aramasında döndürülecek maksimum parça sayısı
BM25_TOP_K = 4

# ─── ChromaDB Koleksiyon Adı ─────────────────────────────────────────────────
CHROMA_COLLECTION_NAME = "devops_docs"

# ─── Desteklenen Dosya Uzantıları ─────────────────────────────────────────────
SUPPORTED_EXTENSIONS = [".pdf", ".md", ".txt"]

# ─── Streamlit Ayarları ──────────────────────────────────────────────────────
APP_TITLE = "DevOps & IT Troubleshooting Asistanı"
APP_ICON = "🔧"
