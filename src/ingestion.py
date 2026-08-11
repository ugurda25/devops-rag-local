"""
Doküman ingestion (alma) modülü.
PDF, Markdown ve TXT dosyalarını okur, parçalara böler ve ChromaDB ile BM25 indekslerini oluşturur.

Akış:
  1. data/ klasöründeki dosyaları bul ve yükle
  2. RecursiveCharacterTextSplitter ile parçala
  3. Embedding vektörleri üret ve ChromaDB'ye kaydet
  4. BM25 tokenizasyonu için ham metin listesi hazırla
"""

import os
import json
import hashlib
from typing import List, Tuple

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document

from src.config import (
    DATA_DIR,
    VECTORSTORE_DIR,
    EMBEDDING_MODEL_NAME,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    CHROMA_COLLECTION_NAME,
    SUPPORTED_EXTENSIONS,
)


def _compute_file_hash(filepath: str) -> str:
    """Dosya için MD5 hash hesapla — değişiklik takibi için kullanılır."""
    hasher = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _get_state_file() -> str:
    """İndeksleme durumu dosyasının yolu."""
    return os.path.join(VECTORSTORE_DIR, "ingestion_state.json")


def _load_state() -> dict:
    """Önceki indeksleme durumunu yükle (hangi dosyalar işlendi)."""
    state_file = _get_state_file()
    if os.path.exists(state_file):
        with open(state_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"processed_files": {}}


def _save_state(state: dict) -> None:
    """İndeksleme durumunu kaydet."""
    os.makedirs(VECTORSTORE_DIR, exist_ok=True)
    with open(_get_state_file(), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def load_documents() -> List[Document]:
    """
    data/ klasöründeki tüm desteklenen dosyaları yükler.
    Her dosyaya ait meta bilgiyi (kaynak dosya adı, türü) Document nesnesine ekler.

    Returns:
        Yüklü Document listesi
    """
    documents = []

    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR, exist_ok=True)
        print(f"[INFO] data/ klasörü oluşturuldu: {DATA_DIR}")
        return documents

    for filename in sorted(os.listdir(DATA_DIR)):
        filepath = os.path.join(DATA_DIR, filename)

        # Sadece dosyaları ve desteklenen uzantıları işle
        if not os.path.isfile(filepath):
            continue
        ext = os.path.splitext(filename)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            continue

        try:
            # Dosya türüne uygun loader seç
            if ext == ".pdf":
                loader = PyPDFLoader(filepath)
            elif ext in (".txt", ".md"):
                loader = TextLoader(filepath, encoding="utf-8")
            else:
                continue

            loaded_docs = loader.load()

            # Her belgeye kaynak bilgisi ekle
            for doc in loaded_docs:
                doc.metadata["source"] = filename
                doc.metadata["file_path"] = filepath
                doc.metadata["file_type"] = ext

            documents.extend(loaded_docs)
            print(f"[OK] {filename} yüklendi ({len(loaded_docs)} sayfa/bölüm)")

        except Exception as e:
            print(f"[HATA] {filename} yüklenemedi: {e}")

    return documents


def split_documents(documents: List[Document]) -> List[Document]:
    """
    Dokümanları RecursiveCharacterTextSplitter ile parçalara böler.
    Kod bloklarını ve Markdown yapısını mümkün olduğunca bozmaz.

    Args:
        documents: Parçalanacak belge listesi

    Returns:
        Parçalanmış Document listesi
    """
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
        # Kod bloklarını ve Markdown başlıklarını koruyacak ayraçlar
        separators=[
            "\n\n",       # Paragraf sınırları
            "\n## ",      # Markdown H2 başlıkları
            "\n### ",     # Markdown H3 başlıkları
            "\n```",      # Kod blokları başlangıcı
            "\n- ",        # Madde işaretleri
            "\n",         # Satır başları
            ". ",         # Cümle sonları
            " ",          # Kelimeler arası
            "",           # Karakter bazlı (en son çare)
        ],
    )

    chunks = text_splitter.split_documents(documents)
    print(f"[OK] {len(documents)} belge → {len(chunks)} parçaya bölündü")
    return chunks


def get_embeddings_model() -> HuggingFaceEmbeddings:
    """
    Yerel embedding modelini yükler.
    İlk çalıştırmada modeli HuggingFace'den indirir, sonraki kullanımlarda cache'den yükler.

    Returns:
        HuggingFaceEmbeddings instance
    """
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL_NAME,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def build_vectorstore(chunks: List[Document]) -> Chroma:
    """
    Parçaları ChromaDB'ye indeksler.
    Vektör veritabanını VECTORSTORE_DIR dizinine kaydeder.

    Args:
        chunks: İndekslenecek parçalar

    Returns:
        Chroma vector store instance
    """
    # ChromaDB dizinini oluştur
    os.makedirs(VECTORSTORE_DIR, exist_ok=True)

    embeddings = get_embeddings_model()

    # ChromaDB oluştur veya mevcut olana ekle
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=CHROMA_COLLECTION_NAME,
        persist_directory=VECTORSTORE_DIR,
    )

    print(f"[OK] ChromaDB'ye {len(chunks)} parça kaydedildi ({VECTORSTORE_DIR})")
    return vectorstore


def save_bm25_data(chunks: List[Document]) -> str:
    """
    BM25 araması için ham metin verisini JSON olarak kaydeder.
    BM25, tokenizasyon gerektirir — bu yüzden ham metinleri ayrı saklarız.

    Args:
        chunks: BM25 için hazırlanacak parçalar

    Returns:
        Kaydedilen dosya yolu
    """
    bm25_data = []
    for chunk in chunks:
        bm25_data.append({
            "page_content": chunk.page_content,
            "metadata": chunk.metadata,
        })

    bm25_file = os.path.join(VECTORSTORE_DIR, "bm25_data.json")
    with open(bm25_file, "w", encoding="utf-8") as f:
        json.dump(bm25_data, f, ensure_ascii=False, indent=2)

    print(f"[OK] BM25 verisi kaydedildi ({len(bm25_data)} parça)")
    return bm25_file


def run_ingestion(force: bool = False) -> dict:
    """
    Ana ingestion pipeline'ı çalıştırır.
    Dosya değişikliği kontrolü yaparak gereksiz yeniden indekslemeyi önler.

    Args:
        force: True ise tüm dosyaları yeniden işle

    Returns:
        İşlem sonucu istatistikleri
    """
    print("=" * 60)
    print("  DEVOPS-RAG: Doküman İndeksleme Başlatılıyor")
    print("=" * 60)

    # Mevcut durumu yükle
    state = _load_state()

    # Dosyaları yükle
    documents = load_documents()
    if not documents:
        print("[UYARI] data/ klasöründe işlenecek doküman bulunamadı.")
        return {"status": "empty", "chunks": 0, "files": 0}

    # Dosya değişikliğini kontrol et
    if not force:
        current_files = {}
        for doc in documents:
            source = doc.metadata.get("source", "")
            filepath = doc.metadata.get("file_path", "")
            if filepath:
                current_files[source] = _compute_file_hash(filepath)

        # Önceki dosyalarla karşılaştır
        previous_files = state.get("processed_files", {})
        if current_files == previous_files:
            print("[INFO] Dosyalarda değişiklik yok, mevcut indeks kullanılıyor.")
            return {"status": "cached", "chunks": 0, "files": len(current_files)}

    # Parçala
    chunks = split_documents(documents)

    # ChromaDB'ye kaydet
    build_vectorstore(chunks)

    # BM25 verisini kaydet
    save_bm25_data(chunks)

    # Durumu güncelle
    file_hashes = {}
    for doc in documents:
        source = doc.metadata.get("source", "")
        filepath = doc.metadata.get("file_path", "")
        if filepath:
            file_hashes[source] = _compute_file_hash(filepath)

    state["processed_files"] = file_hashes
    _save_state(state)

    print("=" * 60)
    print(f"  İndeksleme Tamamlandı!")
    print(f"  Dosya Sayısı: {len(documents)}")
    print(f"  Toplam Parça: {len(chunks)}")
    print("=" * 60)

    return {"status": "success", "chunks": len(chunks), "files": len(documents)}
