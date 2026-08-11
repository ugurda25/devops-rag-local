# 🔧 DevOps-RAG: Enterprise DevOps & IT Troubleshooting Local RAG System

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![LangChain](https://img.shields.io/badge/LangChain-0.2+-7C3AED?logo=chainlink&logoColor=white)](https://langchain.com)
[![Ollama](https://img.shields.io/badge/Ollama-qwen2.5--coder-fff?logo=ollama&logoColor=black)](https://ollama.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector-FF6B6B)](https://chromadb.io)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

[![Streamlit Cloud](https://img.shields.io/badge/Deploy-Streamlit%20Cloud-FF4B4B?logo=streamlit&logoColor=white)](https://share.streamlit.io/)

> **Tamamen yerel çalışan, internet bağlantısına ihtiyaç duymayan, teknik dokümanlar (PDF, Markdown, TXT) üzerinden arama yapıp çözüm önerileri ve terminal komutları sunan profesyonel bir RAG (Retrieval-Augmented Generation) sistemi.**

---

## ☁️ Streamlit Cloud'a Deploy

Bu proje [Streamlit Community Cloud](https://share.streamlit.io/) üzerinde ücretsiz olarak çalıştırılabilir.

### Deploy Adımları

1. GitHub hesabınızda bu depoyu fork edin
2. [Streamlit Community Cloud](https://share.streamlit.io/) adresine gidin
3. "New app" butonuna tıklayın
4. Repository: `devops-rag-local` seçin
5. Main file path: `app.py` yazın
6. "Deploy" butonuna tıklayın

### Cloud Modu Hakkında

Streamlit Cloud'da Ollama LLM çalışmaz (yerel sunucu gerekir). Cloud modunda:
- ✅ Arayüz çalışır
- ✅ Doküman yükleme çalışır
- ✅ Vektör arama çalışır (ChromaDB)
- ⚠️ LLM yanıtı üretmez (Ollama bulunamadı uyarısı gösterilir)
- ✅ Kaynaklar yine de gösterilir

**Tam çalışması için:** Kendi Ollama sunucunuzu URL'sini `OLLAMA_BASE_URL` ortam değişkeni olarak ayarlayın.

---

## 🖥️ Canlı Demo (Yerel)

| Demo | URL |
|------|-----|
| 🔹 Streamlit Arayüz | http://localhost:8501 |
| 🔹 FastAPI Dashboard | http://localhost:8000 |
| 🔹 API Docs (Swagger) | http://localhost:8000/docs |

> ⚠️ Bu proje tamamen yerel çalışır. Demo için sistemi kendi bilgisayarınızda çalıştırmanız gerekir.

---

## 📸 Ekran Görüntüleri

### Streamlit Sohbet Arayüzü

![Streamlit Chat UI](docs/images/streamlit-chat.png)

### Kaynak Temelli Yanıt

![RAG Response](docs/images/streamlit-response.png)

### FastAPI Monitoring Dashboard

![Monitoring Dashboard](docs/images/dashboard.png)

### API Swagger Dokümantasyonu

![API Docs](docs/images/swagger.png)

---

## 🚀 Hızlı Başlangıç

### 1. Depoyu Klonlayın

```bash
git clone https://github.com/ugurda25/devops-rag-local.git
cd devops-rag-local
```

### 2. Ollama Kurulumu

```bash
# macOS / Linux
curl -fsSL https://ollama.com/install.sh | sh

# Gerekli modeli indirin (~5GB)
ollama pull qwen2.5-coder
```

### 3. Python Ortamı

```bash
# Sanal ortam oluşturun
python3 -m venv .venv
source .venv/bin/activate

# Bağımlılıkları kurun
pip install -r requirements.txt
```

### 4. Embedding Modeli

İlk çalıştırmada `sentence-transformers/all-MiniLM-L6-v2` modeli otomatik indirilir (~80MB).

### 5. Veritabanını Oluşturun

```bash
python -c "from src.ingestion import run_ingestion; run_ingestion(force=True)"
```

### 6. Arayüzü Başlatın

```bash
# Streamlit arayüzü
streamlit run app.py

# FastAPI backend (ayrı terminal)
python -m uvicorn api:app --port 8000
```

---

## 🏗️ Mimari

```
data/ (PDF, TXT, MD)
    │
    ▼
┌─────────────────────────────────────────────┐
│  ingestion.py — Doküman okuma ve parçalama  │
│  RecursiveCharacterTextSplitter (1000/150)  │
└──────────────────┬──────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
   ChromaDB                BM25
  (Vector DB)          (Kelime Bazlı)
   all-MiniLM-L6-v2    BM25Okapi
        │                     │
        └──────────┬──────────┘
                   ▼
           HybridRetriever
        (EnsembleRetriever)
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
   llm_chain.py          memory.py
   Ollama LLM      Conversation Memory
   qwen2.5-coder     + Groundedness
        │              + Multi-Language
        ▼
   ┌────┴────┐
   ▼         ▼
Streamlit   FastAPI
  (Chat)    (API + Dashboard)
```

---

## ✨ Özellikler

### Temel Özellikler

| Özellik | Açıklama |
|---------|----------|
| 🏠 **Tamamen Yerel** | Hiçbir veri dışarı çıkmaz, internet gerekmez |
| 🔍 **Hibrit Arama** | Vektör (ChromaDB) + BM25 birleşimi |
| 🧠 **Conversation Memory** | Sohbet geçmişini hatırlar, takip sorularını anlar |
| ⚡ **Streaming Yanıt** | Token token yanıt gösterir, bekleme hissi azalır |
| 🌍 **Çoklu Dil** | Otomatik Türkçe/İngilizce algılama |
| ✅ **Groundedness Check** | Uydurma cevapları engeller, güvenilirlik skoru |
| 📊 **Monitoring Dashboard** | Anlık sorgu istatistikleri |
| 🔌 **REST API** | FastAPI ile dış entegrasyon |

### Arayüz Özellikleri

- 💬 **Sohbet Arayüzü** — Kullanıcı dostu, karanlık temalı
- 📤 **Dosya Yükleme** — PDF, TXT, MD desteği
- 🔄 **Yeniden İndeksleme** — Tek tıkla veritabanını güncelle
- 📚 **Kaynak Gösterimi** — Kullanılan doküman parçalarını genişletilebilir panelde göster
- 📊 **Metrikler** — Kaynak sayısı, parça sayısı, model adı, yanıt süresi, güvenilirlik skoru
- 🎯 **Örnek Sorular** — Hazır sorularla hızlı başlangıç

---

## 🛠️ Kullanılan Teknolojiler

| Bileşen | Teknoloji | Açıklama |
|---------|-----------|----------|
| Dil | Python 3.10+ | Temel programlama dili |
| LLM Framework | LangChain | RAG pipeline orkestrasyonu |
| Yerel LLM | Ollama (qwen2.5-coder) | Yerel dil modeli (~5GB) |
| Embedding | sentence-transformers/all-MiniLM-L6-v2 | 384 boyutlu vektör temsili |
| Vektör DB | ChromaDB | Anlamsal arama |
| BM25 | rank_bm25 | Kelime bazlı hassas arama |
| Arayüz | Streamlit | Web tabanlı sohbet |
| API | FastAPI + Uvicorn | REST API ve Dashboard |
| PDF | pypdf | PDF dosyalarından metin çıkarma |

---

## 📁 Proje Yapısı

```
devops-rag-local/
│
├── data/                          # Teknik dokümanlar
│   ├── docker_troubleshooting.md  # Docker sorun giderme
│   ├── nginx_troubleshooting.md   # Nginx sorun giderme
│   ├── kubernetes_troubleshooting.md  # Kubernetes rehberi
│   ├── linux_commands.md          # Linux komutları
│   └── git_commands.md            # Git komutları
│
├── vectorstore/                   # ChromaDB veritabanı
│
├── src/
│   ├── __init__.py
│   ├── config.py                  # Konfigürasyon
│   ├── ingestion.py               # Doküman okuma ve indeksleme
│   ├── retriever.py               # Hibrit arama motoru
│   ├── llm_chain.py               # LLM zinciri ve prompt yönetimi
│   └── memory.py                  # Conversation memory ve dil algılama
│
├── app.py                         # Streamlit arayüzü
├── api.py                         # FastAPI backend
├── requirements.txt               # Python bağımlılıkları
└── README.md                      # Bu dosya
```

---

## 📡 API Dokümantasyonu

### Sağlık Kontrolü

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "healthy",
  "checks": {
    "ollama": true,
    "vectorstore": true,
    "documents": true
  },
  "model": "qwen2.5-coder"
}
```

### RAG Sorgusu

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Docker 502 hatası nedir?"}'
```

```json
{
  "answer": "## 🔍 Sorun Analizi\n502 Bad Gateway hatası...",
  "sources": [...],
  "model_used": "qwen2.5-coder",
  "num_chunks_used": 4,
  "detected_language": "tr",
  "is_grounded": true,
  "groundedness_score": 0.85,
  "response_time": 12.34
}
```

### İstatistikler

```bash
curl http://localhost:8000/stats
```

### Doküman Listesi

```bash
curl http://localhost:8000/docs-list
```

### Yeniden İndeksleme

```bash
curl -X POST http://localhost:8000/reindex
```

---

## ⚙️ Konfigürasyon

Tüm parametreler `src/config.py` dosyasında tanımlıdır:

| Parametre | Varsayılan | Açıklama |
|-----------|-----------|----------|
| `OLLAMA_MODEL_NAME` | `qwen2.5-coder` | Kullanılan LLM modeli |
| `EMBEDDING_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding modeli |
| `CHUNK_SIZE` | `1000` | Parça boyutu (karakter) |
| `CHUNK_OVERLAP` | `150` | Parça örtüşmesi |
| `RETRIEVAL_TOP_K` | `4` | Döndürülecek parça sayısı |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API adresi |

---

## 🔧 Sorun Giderme

### Ollama bağlantı hatası
```bash
# Ollama'nın çalıştığını kontrol edin
curl http://localhost:11434/api/tags

# Ollama'yı başlatın
ollama serve
```

### Model bulunamadı
```bash
# Mevcut modelleri listele
ollama list

# Modeli indir
ollama pull qwen2.5-coder
```

### Embedding hatası
```bash
pip install --force-reinstall sentence-transformers
```

### ChromaDB hatası
```bash
rm -rf vectorstore/*
python -c "from src.ingestion import run_ingestion; run_ingestion(force=True)"
```

---

## 📋 Örnek Sorular

```
🐳 Docker daemon hatası nasıl çözülür?
🌐 Nginx 502 Bad Gateway çözümü
📦 Docker Compose ile çoklu servis yönetimi
💾 Linux disk doluluğu kontrolü
🔴 Kubernetes CrashLoopBackOff çözümü
🔒 SSL/TLS sertifika hatası çözümü
⚡ CPU ve bellek kullanımı izleme
🗄️ PostgreSQL bağlantı havuzu yapılandırması
🔀 Git merge conflict çözümü
🛡️ Linux firewall kuralları
```

---

## 🤘 Katkıda Bulunma

1. Bu repoyu fork edin
2. Yeni bir branch oluşturun (`git checkout -b feature/amazing-feature`)
3. Değişikliklerinizi commit edin (`git commit -m 'feat: add amazing feature'`)
4. Branch'inizi push edin (`git push origin feature/amazing-feature`)
5. Pull Request açın

---

## 📄 Lisans

Bu proje MIT lisansı altında lisanslanmıştır. Detaylı bilgi için [LICENSE](LICENSE) dosyasına bakın.

---

## 🙏 Teşekkürler

- [LangChain](https://langchain.com) — RAG framework
- [Ollama](https://ollama.com) — Yerel LLM çalıştırma
- [ChromaDB](https://chromadb.io) — Vektör veritabanı
- [Streamlit](https://streamlit.io) — Web arayüzü
- [FastAPI](https://fastapi.tiangolo.com) — API framework
- [sentence-transformers](https://www.sbert.net) — Embedding modelleri

---

> **⚠️ Uyarı:** Bu proje eğitim ve bilgilendirme amaçlıdır. Üretilen cevaplar profesyonel DevOps danışmanlığı yerine geçmez. Kritik ortamlarda değişiklik yapmadan önce test edin.
