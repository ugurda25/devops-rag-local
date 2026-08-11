"""
LLM Chain modülü — Yerel Ollama LLM ile RAG zincirini kurar.
Conversation memory, streaming, groundedness check ve çoklu dil desteği sağlar.

Akış:
  1. Dil algıla (Türkçe/İngilizce)
  2. Conversation memory'den bağlamı al
  3. HybridRetriever ile ilgili doküman parçalarını getir
  4. Prompt template'i doldur (soru + context + history)
  5. Groundedness kontrolü yap
  6. Yanıtı ve kaynak bilgilerini döndür
"""

import os
import urllib.request
from typing import List, Dict, Optional, Generator
from dataclasses import dataclass, field

from langchain_community.llms import Ollama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.documents import Document

from src.config import OLLAMA_MODEL_NAME, OLLAMA_BASE_URL, RETRIEVAL_TOP_K
from src.retriever import HybridRetriever, get_hybrid_retriever
from src.memory import (
    detect_language, get_memory, get_groundedness_checker,
)


# ─── Çıktı Veri Yapısı ────────────────────────────────────────────────────────
@dataclass
class RAGResponse:
    """RAG sisteminin ürettiği yanıt ve ilişkili metadata."""
    answer: str
    sources: List[Dict] = field(default_factory=list)
    query: str = ""
    model_used: str = ""
    num_chunks_used: int = 0
    detected_language: str = "tr"
    is_grounded: bool = True
    groundedness_score: float = 1.0
    is_followup: bool = False


# ─── Ollama Durum Kontrolü ────────────────────────────────────────────────────
def is_ollama_available() -> bool:
    """Ollama sunucusunun çalışıp çalışmadığını kontrol et."""
    try:
        urllib.request.urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=3)
        return True
    except Exception:
        return False


# ─── System Prompt'lar ────────────────────────────────────────────────────────

SYSTEM_PROMPT_TR = """Sen kıdemli bir DevOps ve IT sistem uzmanısın. 15+ yıllık deneyime sahip, production ortamlarda çalışmış bir senior SRE/DevOps engineer'sın.

GÖREVİN: Kullanıcının teknik sorularını en kapsamlı ve uygulanabilir şekilde yanıtlamak.

YANIT YAPISI (her yanıtta bu yapıyı kullan):
## 🔍 Sorun Analizi
Sorunu tanımla, olası nedenleri listele.

## ✅ Çözüm Adımları
Sıralı, net ve uygulanabilir adım adım çözüm yaz.
Her adımı açıkla, neden gerektiğini belirt.

## 💻 Terminal / Kod Komutları
Çalıştırılması gereken komutları ```bash``` bloğu içinde göster.
Her komutun ne yaptığını yorum satırıyla (#) açıkla.

## ⚠️ Dikkat Edilmesi Gerekenler
Olası riskleri, yan etkileri veya dikkat noktalarını belirt.

## 📚 Kaynaklar
Eğer BAĞLAM section'ında ilgili doküman varsa [Kaynak: dosya_adı] formatında göster.
Yoksa "Bu yanıt genel DevOps bilgisine dayanmaktadır" yaz.

KURALLAR:
1. ÖNCELİK: Önce BAĞLAM'daki doküman parçalarını kontrol et. Varsa onları kullan.
2. EĞER BAĞLAM'DA YOKSA: Kendi genel bilgini kullanarak yanıt üret.
3. Yanıtların her zaman uygulanabilir, kopyala-yapıştır yapılabilir komutlar içersin.
4. Güvenlik uyarılarını ihmal etme.
5. Komutların çalıştırılacağı işletim sistemini (Linux/Mac/Windows) belirt.
6. Kısa ve net ol, gereksiz laf kalabalığı yapma."""

SYSTEM_PROMPT_EN = """You are a senior DevOps and IT systems engineer with 15+ years of experience working in production environments as a senior SRE/DevOps engineer.

YOUR TASK: Answer technical questions as comprehensively and actionably as possible.

RESPONSE STRUCTURE (use this structure for every answer):
## 🔍 Problem Analysis
Identify the problem and list possible causes.

## ✅ Solution Steps
Provide clear, numbered, actionable steps.
Explain each step and why it's needed.

## 💻 Terminal / Code Commands
Show commands in ```bash``` code blocks.
Explain what each command does with inline comments (#).

## ⚠️ Important Notes
Mention potential risks, side effects, or things to watch out for.

## 📚 Sources
If relevant docs exist in the CONTEXT section, cite them as [Source: filename].
If not, write "This answer is based on general DevOps knowledge."

RULES:
1. PRIORITY: First check documents in the CONTEXT section. Use them if available.
2. IF NOT IN CONTEXT: Use your own general knowledge to answer.
3. Always provide copy-pasteable, actionable commands.
4. Don't forget security warnings.
5. Specify the OS (Linux/Mac/Windows) for commands.
6. Be concise and direct, avoid unnecessary verbosity."""


# ─── Prompt Templates ─────────────────────────────────────────────────────────

def get_prompt_template_tr() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT_TR),
        ("human", """{history}

BAĞLAM (Context):
{context}

KULLANICI SORUSU:
{question}

Lütfen yukarıdaki bağlamı ve sohbet geçmişini kullanarak soruyu yanıtla."""),
    ])


def get_prompt_template_en() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT_EN),
        ("human", """{history}

CONTEXT:
{context}

USER QUESTION:
{question}

Please answer using the context and conversation history above."""),
    ])


# ─── Yardımcı Fonksiyonlar ───────────────────────────────────────────────────

def _format_context(documents: List[Document]) -> str:
    if not documents:
        return "No documents found. Context is not available."
    context_parts = []
    for i, doc in enumerate(documents, 1):
        source = doc.metadata.get("source", "Unknown")
        page = doc.metadata.get("page", "")
        page_info = f" (Page {page})" if page else ""
        context_parts.append(f"--- SOURCE {i}: {source}{page_info} ---\n{doc.page_content}\n")
    return "\n".join(context_parts)


def _format_sources(documents: List[Document]) -> List[Dict]:
    sources = []
    seen = set()
    for doc in documents:
        source_key = f"{doc.metadata.get('source', '')}:{doc.page_content[:100]}"
        if source_key in seen:
            continue
        seen.add(source_key)
        sources.append({
            "source": doc.metadata.get("source", "Unknown"),
            "page": doc.metadata.get("page", ""),
            "file_type": doc.metadata.get("file_type", ""),
            "preview": doc.page_content[:300] + ("..." if len(doc.page_content) > 300 else ""),
            "full_content": doc.page_content,
        })
    return sources


# ─── RAG Chain ────────────────────────────────────────────────────────────────

class RAGChain:
    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or OLLAMA_MODEL_NAME
        self._retriever: Optional[HybridRetriever] = None
        self._llm: Optional[Ollama] = None
        self._memory = get_memory()
        self._groundedness = get_groundedness_checker()

    def _get_retriever(self) -> HybridRetriever:
        if self._retriever is None:
            self._retriever = get_hybrid_retriever()
        return self._retriever

    def _get_llm(self) -> Ollama:
        if self._llm is None:
            self._llm = Ollama(
                model=self.model_name,
                base_url=OLLAMA_BASE_URL,
                temperature=0.3,
                num_ctx=4096,
                top_p=0.9,
            )
        return self._llm

    def query(self, question: str, top_k: Optional[int] = None) -> RAGResponse:
        top_k = top_k or RETRIEVAL_TOP_K

        lang = detect_language(question)
        is_followup = self._memory.is_followup_question(question)

        # Retrieval
        retriever = self._get_retriever()
        retrieved_docs = retriever.search_hybrid(question, k=top_k)
        context = _format_context(retrieved_docs)
        history = self._memory.get_context_string()

        # Prompt seç
        if lang == "tr":
            prompt = get_prompt_template_tr()
        else:
            prompt = get_prompt_template_en()

        # Ollama kontrolü
        if not is_ollama_available():
            # Ollama yoksa sadece kaynakları göster
            sources = _format_sources(retrieved_docs)
            fallback_msg = {
                "tr": f"⚠️ **Ollama LLM şu anda kullanılamıyor** ({OLLAMA_BASE_URL})\n\nAncak dokümanlardan ilgili bilgiler bulundu:",
                "en": f"⚠️ **Ollama LLM is not available** ({OLLAMA_BASE_URL})\n\nHowever, relevant information was found in the documents:",
            }
            answer = fallback_msg[lang]
            if retrieved_docs:
                for i, doc in enumerate(retrieved_docs, 1):
                    source = doc.metadata.get("source", "Unknown")
                    answer += f"\n\n**📄 Kaynak {i}: {source}**\n```\n{doc.page_content[:500]}\n```"

            self._memory.add_user_message(question)
            self._memory.add_assistant_message(answer, sources)

            return RAGResponse(
                answer=answer, sources=sources, query=question,
                model_used="N/A (Ollama not available)",
                num_chunks_used=len(retrieved_docs),
                detected_language=lang, is_grounded=True,
                groundedness_score=0.0, is_followup=is_followup,
            )

        # LLM'den yanıt üret
        chain = prompt | self._get_llm() | StrOutputParser()
        try:
            answer = chain.invoke({
                "context": context,
                "question": question,
                "history": history,
            })
        except Exception as e:
            error_msg = {
                "tr": f"LLM hatası: {str(e)}\n\n```bash\nollama serve\nollama pull {self.model_name}\n```",
                "en": f"LLM Error: {str(e)}\n\n```bash\nollama serve\nollama pull {self.model_name}\n```",
            }
            return RAGResponse(
                answer=error_msg[lang], sources=[], query=question,
                model_used=self.model_name, detected_language=lang,
            )

        # Groundedness
        context_text = context if retrieved_docs else ""
        groundedness_result = self._groundedness.check(answer, context_text)
        sources = _format_sources(retrieved_docs)

        # Memory güncelle
        self._memory.add_user_message(question)
        self._memory.add_assistant_message(answer, sources)

        return RAGResponse(
            answer=answer, sources=sources, query=question,
            model_used=self.model_name, num_chunks_used=len(retrieved_docs),
            detected_language=lang,
            is_grounded=groundedness_result["is_grounded"],
            groundedness_score=groundedness_result["score"],
            is_followup=is_followup,
        )

    def stream_query(self, question: str, top_k: Optional[int] = None) -> Generator:
        top_k = top_k or RETRIEVAL_TOP_K

        lang = detect_language(question)
        is_followup = self._memory.is_followup_question(question)

        retriever = self._get_retriever()
        retrieved_docs = retriever.search_hybrid(question, k=top_k)
        context = _format_context(retrieved_docs)
        history = self._memory.get_context_string()

        if lang == "tr":
            prompt = get_prompt_template_tr()
        else:
            prompt = get_prompt_template_en()

        sources = _format_sources(retrieved_docs)

        # Ollama yoksa fallback
        if not is_ollama_available():
            fallback_msg = {
                "tr": "⚠️ **Ollama LLM kullanılamıyor.**\n\nDokümanlardan ilgili bilgiler:",
                "en": "⚠️ **Ollama LLM is not available.**\n\nRelevant information from documents:",
            }
            full_response = fallback_msg[lang]
            if retrieved_docs:
                for i, doc in enumerate(retrieved_docs, 1):
                    full_response += f"\n\n**📄 Kaynak {i}: {doc.metadata.get('source', 'Unknown')}**\n```\n{doc.page_content[:500]}\n```"

            yield {"token": full_response, "done": False}
            yield {
                "token": "", "done": True,
                "sources": sources, "num_chunks": len(retrieved_docs),
                "model": "N/A", "language": lang,
                "is_grounded": True, "groundedness_score": 0.0,
                "is_followup": is_followup,
            }
            return

        # Streaming yanıt
        full_response = ""
        llm = self._get_llm()
        for chunk in llm.stream(prompt.format_messages(
            context=context, question=question, history=history
        )):
            full_response += chunk
            yield {"token": chunk, "done": False}

        # Memory güncelle
        self._memory.add_user_message(question)
        self._memory.add_assistant_message(full_response, sources)

        # Kaynak bilgileri
        sources_text = ""
        if sources:
            sources_text += "\n\n---\n"
            sources_text += "**📚 Kullanılan Kaynaklar:**\n" if lang == "tr" else "**📚 Sources Used:**\n"
            for i, src in enumerate(sources, 1):
                sources_text += f"{i}. `{src['source']}`\n"

        # Groundedness
        context_text = context if retrieved_docs else ""
        groundedness = self._groundedness.check(full_response, context_text)

        yield {
            "token": sources_text, "done": True,
            "sources": sources, "num_chunks": len(retrieved_docs),
            "model": self.model_name, "language": lang,
            "is_grounded": groundedness["is_grounded"],
            "groundedness_score": groundedness["score"],
            "is_followup": is_followup,
        }

    def clear_memory(self):
        self._memory.clear()


def get_rag_chain(model_name: Optional[str] = None) -> RAGChain:
    return RAGChain(model_name=model_name)
