"""
Streamlit Arayüzü — DevOps & IT Troubleshooting Local RAG Asistanı
Streaming, conversation memory, multi-language, monitoring.
"""

import os
import time
import streamlit as st

from src.config import APP_TITLE, APP_ICON, DATA_DIR, OLLAMA_MODEL_NAME
from src.ingestion import run_ingestion
from src.llm_chain import get_rag_chain
from src.memory import get_memory

# ─── Sayfa ────────────────────────────────────────────────────────────────────
st.set_page_config(page_title=APP_TITLE, page_icon=APP_ICON, layout="wide", initial_sidebar_state="expanded")

# ─── CSS ──────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #0a0e14; }
    [data-testid="stSidebar"] { background-color: #111820; border-right: 1px solid #1e2733; }
    h1 { color: #58a6ff !important; font-weight: 700 !important; }
    h2, h3 { color: #c9d1d9 !important; }
    .stButton>button {
        background: linear-gradient(135deg, #1a5276, #1e6f50);
        color: #e6edf3; border: 1px solid #30363d; border-radius: 8px;
        padding: 0.45rem 0.8rem; font-weight: 500; font-size: 0.85rem; width: 100%;
    }
    .stButton>button:hover { border-color: #58a6ff; transform: translateY(-1px); }
    .stChatMessage { background: #111820 !important; border: 1px solid #1e2733 !important; border-radius: 12px !important; }
    .metric-card {
        background: #111820; border: 1px solid #1e2733; border-radius: 10px;
        padding: 14px; text-align: center;
    }
    .metric-card .label { color: #8b949e; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.5px; }
    .metric-card .value { color: #58a6ff; font-size: 1.4rem; font-weight: 700; margin-top: 4px; }
    .source-tag {
        display: inline-block; background: #1a2332; border: 1px solid #1e6f50;
        border-radius: 6px; padding: 3px 10px; font-size: 0.78rem; color: #7ee787; margin: 2px;
    }
    .grounded-badge {
        display: inline-block; padding: 4px 12px; border-radius: 20px;
        font-size: 0.78rem; font-weight: 600;
    }
    .grounded-badge.ok { background: #1a3a2a; color: #7ee787; border: 1px solid #238636; }
    .grounded-badge.warn { background: #3a3a1a; color: #d29922; border: 1px solid #9e6a03; }
    .followup-badge {
        display: inline-block; padding: 3px 10px; border-radius: 20px;
        font-size: 0.72rem; background: #1a2a3a; color: #58a6ff; border: 1px solid #1f6feb;
        margin-bottom: 8px;
    }
</style>
""", unsafe_allow_html=True)

# ─── Session State ────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "rag_chain" not in st.session_state:
    st.session_state.rag_chain = None
if "pending_query" not in st.session_state:
    st.session_state.pending_query = None
if "query_stats" not in st.session_state:
    st.session_state.query_stats = {"total": 0, "avg_time": 0, "times": []}


def process_query(query: str, use_streaming: bool = True):
    """RAG sorgusunu çalıştır — streaming veya normal modda."""
    with st.chat_message("user"):
        st.markdown(query)

    with st.chat_message("assistant"):
        start_time = time.time()

        if use_streaming:
            # Streaming modu
            placeholder = st.empty()
            full_response = ""
            result_data = {}

            try:
                rag = st.session_state.rag_chain
                for chunk in rag.stream_query(query):
                    if chunk.get("done"):
                        result_data = chunk
                    else:
                        full_response += chunk["token"]
                        placeholder.markdown(full_response + "▌")

                placeholder.markdown(full_response)

                # Metrikleri göster
                response_time = time.time() - start_time
                _show_metrics(result_data, response_time)

                # Mesajı kaydet
                st.session_state.messages.append({"role": "user", "content": query})
                st.session_state.messages.append({
                    "role": "assistant", "content": full_response,
                    "sources": result_data.get("sources", []),
                    "num_chunks": result_data.get("num_chunks", 0),
                    "model": result_data.get("model", ""),
                    "is_grounded": result_data.get("is_grounded", True),
                    "groundedness_score": result_data.get("groundedness_score", 1.0),
                    "is_followup": result_data.get("is_followup", False),
                    "response_time": round(response_time, 2),
                })

                # İstatistikleri güncelle
                st.session_state.query_stats["total"] += 1
                st.session_state.query_stats["times"].append(response_time)
                st.session_state.query_stats["avg_time"] = sum(st.session_state.query_stats["times"]) / len(st.session_state.query_stats["times"])

            except Exception as e:
                error_msg = f"**Bağlantı Hatası**\n\nOllama çalışıyor mu?\n```bash\nollama serve\nollama pull {OLLAMA_MODEL_NAME}\n```"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg, "sources": []})
        else:
            # Normal mod
            with st.spinner("🔍 Dokümanlar taranıyor ve yanıt üretiliyor..."):
                try:
                    rag = st.session_state.rag_chain
                    response = rag.query(query)
                    response_time = time.time() - start_time

                    st.markdown(response.answer)
                    _show_metrics({
                        "sources": response.sources,
                        "num_chunks": response.num_chunks_used,
                        "model": response.model_used,
                        "is_grounded": response.is_grounded,
                        "groundedness_score": response.groundedness_score,
                        "is_followup": response.is_followup,
                    }, response_time)

                    st.session_state.messages.append({"role": "user", "content": query})
                    st.session_state.messages.append({
                        "role": "assistant", "content": response.answer,
                        "sources": response.sources, "num_chunks": response.num_chunks_used,
                        "model": response.model_used, "is_grounded": response.is_grounded,
                        "groundedness_score": response.groundedness_score,
                        "is_followup": response.is_followup, "response_time": round(response_time, 2),
                    })

                    st.session_state.query_stats["total"] += 1
                    st.session_state.query_stats["times"].append(response_time)
                    st.session_state.query_stats["avg_time"] = sum(st.session_state.query_stats["times"]) / len(st.session_state.query_stats["times"])

                except Exception as e:
                    err = f"**Hata:** {str(e)}\n\n```bash\nollama serve\nollama pull {OLLAMA_MODEL_NAME}\n```"
                    st.error(err)
                    st.session_state.messages.append({"role": "assistant", "content": err, "sources": []})


def _show_metrics(data: dict, response_time: float):
    """Yanıt metriklerini göster."""
    sources = data.get("sources", [])
    if not sources:
        return

    # Takip sorusu badge'i
    if data.get("is_followup"):
        st.markdown('<span class="followup-badge">💬 Takip Sorusu</span>', unsafe_allow_html=True)

    # Ana metrikler
    cols = st.columns(5)
    with cols[0]:
        st.markdown(f'<div class="metric-card"><div class="label">Kaynak</div><div class="value">{len(sources)}</div></div>', unsafe_allow_html=True)
    with cols[1]:
        st.markdown(f'<div class="metric-card"><div class="label">Parça</div><div class="value">{data.get("num_chunks", "-")}</div></div>', unsafe_allow_html=True)
    with cols[2]:
        model = data.get("model", "").split(":")[0]
        st.markdown(f'<div class="metric-card"><div class="label">Model</div><div class="value" style="font-size:0.9rem">{model}</div></div>', unsafe_allow_html=True)
    with cols[3]:
        st.markdown(f'<div class="metric-card"><div class="label">Süre</div><div class="value">{response_time:.1f}s</div></div>', unsafe_allow_html=True)
    with cols[4]:
        grounded = data.get("is_grounded", True)
        score = data.get("groundedness_score", 1.0)
        badge_class = "ok" if grounded else "warn"
        st.markdown(f'<div class="metric-card"><div class="label">Güvenilirlik</div><div class="value"><span class="grounded-badge {badge_class}">{score*100:.0f}%</span></div></div>', unsafe_allow_html=True)

    # Kaynaklar
    with st.expander(f"📚 Kullanılan Kaynaklar ({len(sources)} dosya)", expanded=False):
        for src in sources:
            st.markdown(f'<span class="source-tag">📄 {src["source"]}</span>', unsafe_allow_html=True)
            st.code(src["full_content"][:600] + ("..." if len(src["full_content"]) > 600 else ""), language=None)


# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🔧 DevOps-RAG")

    data_files = []
    if os.path.exists(DATA_DIR):
        data_files = [f for f in os.listdir(DATA_DIR) if os.path.isfile(os.path.join(DATA_DIR, f)) and f.endswith(('.pdf', '.md', '.txt'))]

    # Sistem kartları
    st.markdown(f'<div class="metric-card" style="margin-bottom:8px"><div class="label">Model</div><div class="value" style="font-size:0.85rem">{OLLAMA_MODEL_NAME}</div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="metric-card"><div class="label">Doküman</div><div class="value">{len(data_files)}</div></div>', unsafe_allow_html=True)

    if data_files:
        with st.expander("📂 Dosyalar", expanded=False):
            for f in data_files:
                st.markdown(f"- `{f}`")

    st.markdown("---")
    st.markdown("### 📤 Dosya Yükle")
    uploaded = st.file_uploader("PDF, TXT veya MD", type=["pdf", "txt", "md"], accept_multiple_files=True, label_visibility="collapsed")
    if uploaded:
        os.makedirs(DATA_DIR, exist_ok=True)
        for uf in uploaded:
            with open(os.path.join(DATA_DIR, uf.name), "wb") as f:
                f.write(uf.getbuffer())
            st.success(f"✅ {uf.name}")

    st.markdown("---")
    st.markdown("### 🔄 İndeksleme")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("⚡ Hızlı", use_container_width=True):
            with st.spinner("..."):
                r = run_ingestion(force=False)
                st.success(f"{r['chunks']} parça") if r["status"] != "empty" else st.warning("Dosya yok")
    with c2:
        if st.button("🔄 Tam", use_container_width=True):
            with st.spinner("..."):
                r = run_ingestion(force=True)
                st.success(f"{r['chunks']} parça") if r["status"] != "empty" else st.warning("Dosya yok")

    st.markdown("---")

    # Streaming toggle
    use_streaming = st.toggle("⚡ Streaming Yanıt", value=True, help="Token token yanıt gösterir")

    st.markdown("---")

    # Sohbet istatistikleri
    st.markdown("### 📊 İstatistikler")
    stats = st.session_state.query_stats
    st.markdown(f"Toplam sorgu: **{stats['total']}**")
    if stats['times']:
        st.markdown(f"Ort. süre: **{stats['avg_time']:.1f}s**")

    st.markdown("---")
    if st.button("🗑️ Sohbeti Temizle", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pending_query = None
        if st.session_state.rag_chain:
            st.session_state.rag_chain.clear_memory()
        st.rerun()

    st.markdown("---")
    st.markdown("<div style='text-align:center; color:#484f58; font-size:0.72rem;'>DevOps-RAG v2.0 · Streaming · Memory · Multi-Language</div>", unsafe_allow_html=True)

# ─── Ana Panel ────────────────────────────────────────────────────────────────
st.markdown(f"# {APP_ICON} {APP_TITLE}")
st.markdown('<p style="color:#8b949e; margin-top:-8px; font-size:0.95rem;">Teknik dokümanlar üzerinden hata analizi ve çözüm önerileri</p>', unsafe_allow_html=True)

if st.session_state.rag_chain is None:
    with st.spinner("Model yükleniyor..."):
        st.session_state.rag_chain = get_rag_chain()

# ─── Pending Query ────────────────────────────────────────────────────────────
if st.session_state.pending_query:
    q = st.session_state.pending_query
    st.session_state.pending_query = None
    process_query(q, use_streaming=use_streaming)

# ─── Sohbet Geçmişi ──────────────────────────────────────────────────────────
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        if msg["role"] == "assistant":
            # Takip sorusu badge'i
            if msg.get("is_followup"):
                st.markdown('<span class="followup-badge">💬 Takip Sorusu</span>', unsafe_allow_html=True)

            if msg.get("sources"):
                cols = st.columns(5)
                with cols[0]:
                    st.markdown(f'<div class="metric-card"><div class="label">Kaynak</div><div class="value">{len(msg["sources"])}</div></div>', unsafe_allow_html=True)
                with cols[1]:
                    st.markdown(f'<div class="metric-card"><div class="label">Parça</div><div class="value">{msg.get("num_chunks", "-")}</div></div>', unsafe_allow_html=True)
                with cols[2]:
                    st.markdown(f'<div class="metric-card"><div class="label">Model</div><div class="value" style="font-size:0.85rem">{msg.get("model", "").split(":")[0]}</div></div>', unsafe_allow_html=True)
                with cols[3]:
                    st.markdown(f'<div class="metric-card"><div class="label">Süre</div><div class="value">{msg.get("response_time", "-")}s</div></div>', unsafe_allow_html=True)
                with cols[4]:
                    grounded = msg.get("is_grounded", True)
                    score = msg.get("groundedness_score", 1.0)
                    badge_class = "ok" if grounded else "warn"
                    st.markdown(f'<div class="metric-card"><div class="label">Güvenilirlik</div><div class="value"><span class="grounded-badge {badge_class}">{score*100:.0f}%</span></div></div>', unsafe_allow_html=True)

                with st.expander(f"📚 Kaynaklar ({len(msg['sources'])} dosya)", expanded=False):
                    for src in msg["sources"]:
                        st.markdown(f'<span class="source-tag">📄 {src["source"]}</span>', unsafe_allow_html=True)
                        st.code(src["full_content"][:600] + ("..." if len(src["full_content"]) > 600 else ""), language=None)

# ─── Hoşgeldin Ekranı ────────────────────────────────────────────────────────
if not st.session_state.messages:
    st.markdown("""
    <div style="background:linear-gradient(135deg,#111820,#1a2332); border:1px solid #1e2733; border-radius:12px; padding:20px; margin:12px 0;">
        <p style="color:#8b949e; margin:0; line-height:1.6;">
            Sol panelden <b>dokümanlarınızı yükleyin</b>, <b>indeksleyin</b> ve sorularınızı yazın.
            Sistem tamamen yerel çalışır, verileriniz dışarı çıkmaz. <b>Streaming yanıt</b> ile hızlı geri bildirim alın.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 🚀 Örnek Sorular")
    examples = [
        ("🐳", "Docker daemon hatası nasıl çözülür?"),
        ("🌐", "Nginx 502 Bad Gateway çözümü"),
        ("📦", "Docker Compose ile çoklu servis yönetimi"),
        ("💾", "Linux disk doluluğu kontrolü"),
        ("🔴", "Kubernetes CrashLoopBackOff çözümü"),
        ("🔒", "SSL/TLS sertifika hatası çözümü"),
        ("⚡", "CPU ve bellek kullanımı izleme"),
        ("🗄️", "PostgreSQL bağlantı havuzu yapılandırması"),
        ("🔀", "Git merge conflict çözümü"),
        ("🛡️", "Linux firewall kuralları"),
    ]
    for emoji, title in examples:
        if st.button(f"{emoji}  {title}", key=title, use_container_width=True):
            st.session_state.pending_query = title
            st.rerun()
else:
    if len(st.session_state.messages) <= 2:
        st.markdown("### 💡 Devam Edin")
        more = [("🐳", "Docker disk temizliği"), ("🌐", "Nginx 413 çözümü"), ("🔒", "Firewall kuralları"), ("⚡", "Log inceleme")]
        cols = st.columns(4)
        for i, (e, q) in enumerate(more):
            with cols[i]:
                if st.button(f"{e} {q}", key=f"m_{q}", use_container_width=True):
                    st.session_state.pending_query = q
                    st.rerun()

# ─── Chat Input ───────────────────────────────────────────────────────────────
if prompt := st.chat_input("🔧 Teknik sorunuzu yazın..."):
    process_query(prompt, use_streaming=use_streaming)
