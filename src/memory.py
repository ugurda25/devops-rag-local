"""
Conversation Memory modülü — Sohbet geçmişini hatırlama ve takip sorularını anlama.

Özellikler:
- Sohbet geçmişini session boyunca saklar
- Takip sorularını bağlam ile ilişkilendirir
- Dil algılar (Türkçe/İngilizce)
- Groundedness kontrolü yapar (uydurma engelleme)
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import re


# ─── Dil Algılama ─────────────────────────────────────────────────────────────

# Türkçe karakter setleri ve anahtar kelimeler
TURKISH_KEYWORDS = {
    "nedir", "nasıl", "neden", "hangi", "için", "var", "yok", "olan",
    "ile", "veya", "ama", "fakat", "çünkü", "eer", "sonra", "önce",
    "kadar", "daha", "çok", "az", "bütün", "tüm", "hiç", "her",
    "ben", "sen", "biz", "siz", "onlar", "şu", "bu", "o",
    "yapma", "yap", "etme", "et", "bak", "söyle", "göster",
    "hata", "çözüm", "sorun", "yanıt", "soru", "cevap", "komut",
    "dosya", "klasör", "sistem", "program", "uygulama", "servis",
    "nasıl", "yapılır", "edilir", "çalışır", "başlatılır", "durdurulur",
}


def detect_language(text: str) -> str:
    """
    Metnin dilini otomatik algıla.
    Türkçe karakterler ve anahtar kelimeler kullanarak tespit eder.

    Args:
        text: Analiz edilecek metin

    Returns:
        "tr" veya "en"
    """
    text_lower = text.lower()

    # Türkçe karakter kontrolü (ç, ş, ğ, ı, ö, ü, İ)
    turkish_chars = set("çşğıöüİ")
    if any(c in turkish_chars for c in text):
        return "tr"

    # Türkçe anahtar kelime kontrolü
    words = set(re.findall(r'\w+', text_lower))
    turkish_matches = len(words & TURKISH_KEYWORDS)
    if turkish_matches >= 2:
        return "tr"

    return "en"


# ─── Conversation Memory ──────────────────────────────────────────────────────

@dataclass
class ConversationTurn:
    """Tek bir sohbet turu."""
    role: str           # "user" veya "assistant"
    content: str        # Mesaj içeriği
    sources: List[dict] = field(default_factory=list)  # Kaynaklar


class ConversationMemory:
    """
    Sohbet geçmişini yöneten sınıf.
    Son N turu hatırlar ve takip sorularını bağlam ile ilişkilendirir.
    """

    def __init__(self, max_history: int = 10):
        """
        Args:
            max_history: Hafızada tutulacak maksimum tur sayısı (çift olarak)
        """
        self.max_history = max_history
        self.history: List[ConversationTurn] = []
        self.last_context: str = ""  # Son kullanılan bağlam

    def add_user_message(self, content: str) -> None:
        """Kullanıcı mesajını ekle."""
        self.history.append(ConversationTurn(role="user", content=content))
        self._trim_history()

    def add_assistant_message(self, content: str, sources: List[dict] = None) -> None:
        """Asistan mesajını ekle."""
        self.history.append(ConversationTurn(
            role="assistant",
            content=content,
            sources=sources or [],
        ))
        self._trim_history()

    def get_context_string(self) -> str:
        """
        Son sohbet geçmişini prompt için formatla.
        Takip sorularının bağlamını sağlamak için kullanılır.

        Returns:
            Formatlanmış sohbet geçmişi
        """
        if not self.history:
            return ""

        context_parts = ["ÖNCEKİ SOHBET:\n"]
        for turn in self.history[-6:]:  # Son 3 turu (6 mesaj) göster
            role_label = "Kullanıcı" if turn.role == "user" else "Asistan"
            # Kısa özet (ilk 200 karakter)
            content_preview = turn.content[:200] + ("..." if len(turn.content) > 200 else "")
            context_parts.append(f"{role_label}: {content_preview}\n")

        return "\n".join(context_parts)

    def is_followup_question(self, question: str) -> bool:
        """
        Sorunun takip sorusu olup olmadığını kontrol et.

        Args:
            question: Kullanıcı sorusu

        Returns:
            True ise takip sorusu
        """
        if not self.history:
            return False

        followup_indicators = [
            "peki", "sonra", "sonrasında", "ardından", "bunu", "bunu da",
            "peki ya", "diğer", "başka", "ayrıca", "bunun", "onun",
            "şu", "bu", "o", "detay", "açıkla", "örnek",
            "what about", "and then", "also", "more about", "tell me more",
            "how about", "can you explain", "elaborate",
        ]

        question_lower = question.lower()
        return any(ind in question_lower for ind in followup_indicators)

    def _trim_history(self) -> None:
        """Geçmişi maksimum uzunlukta tut."""
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]

    def clear(self) -> None:
        """Geçmişi temizle."""
        self.history = []
        self.last_context = ""


# ─── Groundedness Check ───────────────────────────────────────────────────────

class GroundednessChecker:
    """
    Üretilen cevabın bağlamda desteklenip desteklenmediğini kontrol eder.
    Uydurma cevapları engeller.

    Yöntem: Cevapta geçen önemli kelimelerin bağlamda da geçip geçmediğini ölçer.
    """

    def __init__(self, threshold: float = 0.3):
        """
        Args:
            threshold: Minimum destekleme oranı (0-1). Altında ise uyarı göster.
        """
        self.threshold = threshold

    def check(self, answer: str, context: str) -> dict:
        """
        Cevabın bağlamla uyumluluğunu kontrol et.

        Args:
            answer: LLM tarafından üretilen cevap
            context: Kullanılan bağlam (retrieval edilen doküman parçaları)

        Returns:
            {"score": float, "is_grounded": bool, "missing_terms": list}
        """
        # Stop words'leri çıkar
        stop_words = {
            "bir", "bu", "için", "ile", "ve", "veya", "ama", "fakat",
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "can", "shall",
            "to", "of", "in", "for", "on", "with", "at", "by", "from",
            "as", "into", "through", "during", "before", "after", "above",
            "below", "between", "out", "off", "over", "under", "again",
            "further", "then", "once", "here", "there", "when", "where",
            "why", "how", "all", "each", "every", "both", "few", "more",
            "most", "other", "some", "such", "no", "nor", "not", "only",
            "own", "same", "so", "than", "too", "very", "just", "because",
            "if", "unless", "until", "while", "although", "though",
            "ama", "fakat", "çünkü", "eğer", "ise", "iken", "sonra",
            "önce", "kadar", "daha", "çok", "az", "bile", "sadece",
            "adım", "adımları", "komutu", "komutları", "yapın", "edin",
            "kontrol", "edın", "edın", "bakın", "şöyle", "böyle",
        }

        # Önemli kelimeleri çıkar (en az 3 karakterli)
        answer_words = set(
            w.lower() for w in re.findall(r'\w{3,}', answer)
            if w.lower() not in stop_words and not w.isdigit()
        )

        context_lower = context.lower()
        context_words = set(
            w.lower() for w in re.findall(r'\w{3,}', context_lower)
            if w.lower() not in stop_words and not w.isdigit()
        )

        if not answer_words:
            return {"score": 1.0, "is_grounded": True, "missing_terms": []}

        # Her cevap kelimesinin bağlamda geçip geçmediğini kontrol et
        supported = 0
        missing = []
        for word in answer_words:
            if word in context_words:
                supported += 1
            else:
                # Kısmi eşleşme kontrolü (Türkçe için önemli)
                if any(word in cw or cw in word for cw in context_words):
                    supported += 1
                else:
                    missing.append(word)

        score = supported / len(answer_words)

        return {
            "score": round(score, 2),
            "is_grounded": score >= self.threshold,
            "missing_terms": missing[:10],  # En fazla 10 eksik kelime göster
        }


# ─── Global Instances ─────────────────────────────────────────────────────────
_memory = ConversationMemory()
_groundedness = GroundednessChecker()


def get_memory() -> ConversationMemory:
    """Global conversation memory instance'ı döndür."""
    return _memory


def get_groundedness_checker() -> GroundednessChecker:
    """Global groundedness checker instance'ı döndür."""
    return _groundedness
