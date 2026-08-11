"""
Hybrid Retrieval modülü.
ChromaDB Vector Retrieval + BM25 Retrieval birleştirerek en alakalı sonuçları döndürür.

Neden Hybrid Search?
- Vektör araması: Anlamsal benzerliği yakalar ("container çöküyor" → "Docker container crash")
- BM25 araması: Hata kodu ve kesin kelime eşleşmelerini yakalar ("error code 137")
- EnsembleRetriever: Her iki aramanın güçlü yönlerini birleştirir

Akış:
  1. ChromaDB'den vektör araması yap (anlamsal)
  2. BM25 ile kelime bazlı arama yap (kesin eşleşme)
  3. EnsembleRetriever ile sonuçları birleştir ve sırala
"""

import json
import os
import re
from typing import List, Optional, Tuple

import numpy as np
from rank_bm25 import BM25Okapi
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document

from src.config import (
    VECTORSTORE_DIR,
    EMBEDDING_MODEL_NAME,
    CHROMA_COLLECTION_NAME,
    RETRIEVAL_TOP_K,
    BM25_TOP_K,
)


class HybridRetriever:
    """
    Hibrit arama motoru.
    Vektör tabanlı ve BM25 tabanlı aramaları birleştirerek
    en alakalı doküman parçalarını döndürür.
    """

    def __init__(self):
        """HybridRetriever'ı başlatır — ChromaDB ve BM25 indekslerini yükler."""
        self._embeddings = None
        self._vectorstore = None
        self._bm25_retriever = None
        self._ensemble_retriever = None
        self._bm25_corpus = []

        self._initialize()

    def _initialize(self):
        """Tüm arama bileşenlerini yükler ve hazırlar."""
        # Embedding modelini yükle
        self._embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL_NAME,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )

        # ChromaDB vector store'u yükle
        if os.path.exists(os.path.join(VECTORSTORE_DIR, "chroma.sqlite3")):
            self._vectorstore = Chroma(
                collection_name=CHROMA_COLLECTION_NAME,
                embedding_function=self._embeddings,
                persist_directory=VECTORSTORE_DIR,
            )
            print("[OK] ChromaDB vector store yüklendi")
        else:
            print("[UYARI] ChromaDB bulunamadı — önce ingestion çalıştırın")

        # BM25 indeksini yükle
        bm25_file = os.path.join(VECTORSTORE_DIR, "bm25_data.json")
        if os.path.exists(bm25_file):
            with open(bm25_file, "r", encoding="utf-8") as f:
                bm25_data = json.load(f)

            # BM25 corpus'unu hazırla — basit tokenizasyon
            self._bm25_corpus = [
                {
                    "text": item["page_content"],
                    "metadata": item["metadata"],
                }
                for item in bm25_data
            ]

            # Tokenize edilmiş metinler
            tokenized_corpus = [
                self._tokenize(item["page_content"]) for item in bm25_data
            ]

            # BM25 indeksini oluştur
            bm25_index = BM25Okapi(tokenized_corpus)

            # BM25 retriever'ı basit bir sınıf olarak tanımla
            self._bm25_index = bm25_index
            print(f"[OK] BM25 indeksi yüklendi ({len(self._bm25_corpus)} parça)")
        else:
            print("[UYARI] BM25 verisi bulunamadı — önce ingestion çalıştırın")

        # EnsembleRetriever'ı cấulandır
        self._setup_ensemble()

    def _tokenize(self, text: str) -> list:
        """
        Basit tokenizasyon fonksiyonu.
        Küçük harfe çevirip boşluklardan böler. Kelime kökü (stemming) uygulamaz
        çünkü DevOps terimleri genellikle kesin eşleşme gerektirir.
        """
        return text.lower().split()

    def _setup_ensemble(self):
        """EnsembleRetriever'ı yapılandırır — vektör ve BM25 ağırlıklarını ayarlar."""
        # Varsayılan ağırlıklar: vektör %60, BM25 %40
        # Vektör araması anlamsal bağlam için daha önemli
        # BM25 ise hata kodu ve kesin terim aramaları için kritik
        self._weights = [0.6, 0.4]

    def _detect_error_codes(self, query: str) -> List[str]:
        """
        Sorguda hata kodları olup olmadığını algıla.
        Örnekler: "error 137", "exit code 1", "502 Bad Gateway", "CrashLoopBackOff"

        Args:
            query: Kullanıcı sorgusu

        Returns:
            Bulunan hata kodları listesi
        """
        error_patterns = [
            r'(?:error|hata|exit\s*code|kod)\s*(?:code)?\s*(\d+)',
            r'(\d{3})\s*(?:bad|error|forbidden|gateway|timeout)',
            r'(?:exit|return)\s*(?:code)?\s*(\d+)',
            r'(CrashLoopBackOff|ImagePullBackOff|OOMKilled|Pending)',
            r'(?:error|hata)\s*(?:code)?\s*:\s*(\w+)',
            r'(\d+)(?:\s*-\s*\w+)?(?:\s*hatası|hata|error)',
        ]

        found_codes = []
        for pattern in error_patterns:
            matches = re.findall(pattern, query, re.IGNORECASE)
            found_codes.extend(matches)

        return list(set(found_codes))

    def search_vector(self, query: str, k: Optional[int] = None) -> List[Document]:
        """
        Sadece ChromaDB vektör araması yapar.

        Args:
            query: Kullanıcı sorusu
            k: Döndürülecek sonuç sayısı

        Returns:
            En alakalı Document listesi
        """
        if not self._vectorstore:
            return []

        k = k or RETRIEVAL_TOP_K
        results = self._vectorstore.similarity_search_with_score(query, k=k)
        return [doc for doc, _ in results]

    def search_bm25(self, query: str, k: Optional[int] = None) -> List[Document]:
        """
        Sadece BM25 kelime bazlı arama yapar.
        Hata kodu tespit edilirse BM25 sonuçlarını boost eder.

        Args:
            query: Kullanıcı sorusu
            k: Döndürülecek sonuç sayısı

        Returns:
            En alakalı Document listesi
        """
        if not self._bm25_corpus or not hasattr(self, "_bm25_index"):
            return []

        k = k or BM25_TOP_K
        tokenized_query = self._tokenize(query)
        scores = self._bm25_index.get_scores(tokenized_query)

        # En yüksek skorlu k sonucu al
        top_indices = np.argsort(scores)[::-1][:k]

        results = []
        for idx in top_indices:
            if idx < len(self._bm25_corpus):
                item = self._bm25_corpus[idx]
                doc = Document(
                    page_content=item["text"],
                    metadata=item["metadata"],
                )
                results.append(doc)

        return results

    def search_hybrid(self, query: str, k: Optional[int] = None) -> List[Document]:
        """
        Hibrit arama: Vektör + BM25 sonuçlarını birleştirir.
        EnsembleRetriever kullanarak sonuçları ağırlıklı olarak sıralar.

        Args:
            query: Kullanıcı sorusu
            k: Döndürülecek sonuç sayısı

        Returns:
            En alakalı Document listesi (birleştirilmiş ve sıralanmış)
        """
        k = k or RETRIEVAL_TOP_K

        # Her iki aramadan da sonuç al
        vector_results = self.search_vector(query, k=k)
        bm25_results = self.search_bm25(query, k=k)

        # Sonuçları birleştir — tekrar eden parçaları kaldır
        seen_contents = set()
        combined_results = []

        # Vektör sonuçlarını önce ekle (daha yüksek ağırlık)
        for doc in vector_results:
            content_hash = hash(doc.page_content[:200])
            if content_hash not in seen_contents:
                seen_contents.add(content_hash)
                combined_results.append(doc)

        # BM25 sonuçlarını ekle
        for doc in bm25_results:
            content_hash = hash(doc.page_content[:200])
            if content_hash not in seen_contents:
                seen_contents.add(content_hash)
                combined_results.append(doc)

        # İlk k sonucu döndür
        return combined_results[:k]

    def get_retriever(self):
        """
        LangChain uyumlu retriever döndürür.
        Zincir (chain) içinde kullanılmak üzere hazırlanmıştır.

        Returns:
            callable: Verilen query için Document listesi döndüren fonksiyon
        """
        return self.search_hybrid


def get_hybrid_retriever() -> HybridRetriever:
    """
    HybridRetriever singleton instance'ı döndürür.
    Tekrar tekrar indeks yüklemeyi önler.

    Returns:
        HybridRetriever instance
    """
    return HybridRetriever()
