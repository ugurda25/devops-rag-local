"""
FastAPI Backend — RAG sistemi için API endpoint'leri ve monitoring dashboard.
Streamlit arayüzüne ek olarak profesyonel API erişimi sağlar.

Endpoint'ler:
- GET  /health          : Sağlık kontrolü
- POST /ask             : RAG sorgusu
- GET  /stats           : Sorgu istatistikleri
- GET  /docs-list       : Mevcut doküman listesi
- GET  /                : Monitoring dashboard
"""

import os
import time
import json
from datetime import datetime
from typing import Optional
from collections import defaultdict

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.config import APP_TITLE, DATA_DIR, OLLAMA_MODEL_NAME
from src.ingestion import run_ingestion
from src.llm_chain import get_rag_chain


# ─── FastAPI Uygulaması ──────────────────────────────────────────────────────
app = FastAPI(
    title="DevOps-RAG API",
    description="Enterprise DevOps & IT Troubleshooting Local RAG System",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Monitoring İstatistikleri ────────────────────────────────────────────────
class Stats:
    """Sorgu istatistiklerini takip eder."""

    def __init__(self):
        self.total_queries = 0
        self.total_tokens = 0
        self.queries_by_hour = defaultdict(int)
        self.queries_by_language = defaultdict(int)
        self.response_times = []
        self.error_count = 0
        self.last_queries = []  # Son 50 sorgu

    def record_query(self, query: str, response_time: float, lang: str, success: bool = True):
        """Bir sorguyu kaydet."""
        self.total_queries += 1
        hour = datetime.now().strftime("%Y-%m-%d %H:00")
        self.queries_by_hour[hour] += 1
        self.queries_by_language[lang] += 1
        self.response_times.append(response_time)

        if not success:
            self.error_count += 1

        self.last_queries.append({
            "query": query[:100],
            "time": datetime.now().isoformat(),
            "response_time": round(response_time, 2),
            "lang": lang,
            "success": success,
        })

        # Son 50 sorguyu tut
        if len(self.last_queries) > 50:
            self.last_queries = self.last_queries[-50:]

    def get_summary(self) -> dict:
        """İstatistik özetini döndür."""
        avg_time = sum(self.response_times) / len(self.response_times) if self.response_times else 0
        p95_time = sorted(self.response_times)[int(len(self.response_times) * 0.95)] if len(self.response_times) > 5 else 0

        return {
            "total_queries": self.total_queries,
            "error_count": self.error_count,
            "success_rate": f"{((self.total_queries - self.error_count) / max(self.total_queries, 1)) * 100:.1f}%",
            "avg_response_time": f"{avg_time:.2f}s",
            "p95_response_time": f"{p95_time:.2f}s",
            "queries_by_hour": dict(self.queries_by_hour),
            "queries_by_language": dict(self.queries_by_language),
            "last_queries": self.last_queries[-10:],
        }


stats = Stats()


# ─── Request/Response Modelleri ──────────────────────────────────────────────
class AskRequest(BaseModel):
    question: str
    top_k: Optional[int] = 4


class AskResponse(BaseModel):
    answer: str
    sources: list
    model_used: str
    num_chunks_used: int
    detected_language: str
    is_grounded: bool
    groundedness_score: float
    response_time: float


# ─── API Endpoint'leri ────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Sağlık kontrolü — tüm bileşenlerin çalıştığını doğrular."""
    checks = {
        "ollama": False,
        "vectorstore": False,
        "documents": False,
    }

    # Ollama kontrolü
    try:
        import urllib.request
        urllib.request.urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
        checks["ollama"] = True
    except Exception:
        pass

    # Vectorstore kontrolü
    checks["vectorstore"] = os.path.exists(os.path.join("vectorstore", "chroma.sqlite3"))

    # Doküman kontrolü
    if os.path.exists(DATA_DIR):
        files = [f for f in os.listdir(DATA_DIR) if f.endswith(('.pdf', '.md', '.txt'))]
        checks["documents"] = len(files) > 0

    all_ok = all(checks.values())

    return {
        "status": "healthy" if all_ok else "degraded",
        "checks": checks,
        "model": OLLAMA_MODEL_NAME,
        "timestamp": datetime.now().isoformat(),
    }


@app.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):
    """RAG sorgusu yap."""
    start_time = time.time()

    try:
        chain = get_rag_chain()
        response = chain.query(request.question, top_k=request.top_k)
        response_time = time.time() - start_time

        stats.record_query(
            query=request.question,
            response_time=response_time,
            lang=response.detected_language,
            success=True,
        )

        return AskResponse(
            answer=response.answer,
            sources=response.sources,
            model_used=response.model_used,
            num_chunks_used=response.num_chunks_used,
            detected_language=response.detected_language,
            is_grounded=response.is_grounded,
            groundedness_score=response.groundedness_score,
            response_time=round(response_time, 2),
        )

    except Exception as e:
        stats.record_query(
            query=request.question,
            response_time=time.time() - start_time,
            lang="unknown",
            success=False,
        )
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/stats")
async def get_stats():
    """Sorgu istatistiklerini döndür."""
    return stats.get_summary()


@app.get("/docs-list")
async def list_documents():
    """Mevcut doküman listesini döndür."""
    if not os.path.exists(DATA_DIR):
        return {"documents": [], "total": 0}

    files = []
    for f in sorted(os.listdir(DATA_DIR)):
        filepath = os.path.join(DATA_DIR, f)
        if os.path.isfile(filepath) and f.endswith(('.pdf', '.md', '.txt')):
            size = os.path.getsize(filepath)
            files.append({
                "name": f,
                "size": f"{size / 1024:.1f} KB",
                "type": f.split('.')[-1].upper(),
            })

    return {"documents": files, "total": len(files)}


@app.post("/reindex")
async def reindex():
    """Tüm dokümanları yeniden indeksle."""
    try:
        result = run_ingestion(force=True)
        return {"status": "success", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Monitoring Dashboard ─────────────────────────────────────────────────────
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>DevOps-RAG Dashboard</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Inter', -apple-system, sans-serif; background: #0a0e14; color: #c9d1d9; }

        .header {
            background: linear-gradient(135deg, #111820, #1a2332);
            padding: 24px 32px;
            border-bottom: 1px solid #1e2733;
        }
        .header h1 { color: #58a6ff; font-size: 1.5rem; }
        .header p { color: #8b949e; font-size: 0.9rem; margin-top: 4px; }

        .container { max-width: 1200px; margin: 0 auto; padding: 24px; }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }
        .stat-card {
            background: #111820;
            border: 1px solid #1e2733;
            border-radius: 12px;
            padding: 20px;
            text-align: center;
        }
        .stat-card .label { color: #8b949e; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.5px; }
        .stat-card .value { color: #58a6ff; font-size: 1.8rem; font-weight: 700; margin-top: 8px; }
        .stat-card .value.green { color: #7ee787; }
        .stat-card .value.red { color: #f85149; }

        .section { margin-bottom: 24px; }
        .section h2 { color: #c9d1d9; font-size: 1.1rem; margin-bottom: 12px; }

        .table-wrapper {
            background: #111820;
            border: 1px solid #1e2733;
            border-radius: 12px;
            overflow: hidden;
        }
        table { width: 100%; border-collapse: collapse; }
        th { background: #1a2332; color: #8b949e; font-size: 0.75rem; text-transform: uppercase; padding: 12px 16px; text-align: left; }
        td { padding: 10px 16px; border-top: 1px solid #1e2733; font-size: 0.85rem; }
        tr:hover { background: #1a2332; }

        .badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 500;
        }
        .badge.success { background: #1a3a2a; color: #7ee787; }
        .badge.error { background: #3a1a1a; color: #f85149; }
        .badge.info { background: #1a2a3a; color: #58a6ff; }

        .api-section {
            background: #111820;
            border: 1px solid #1e2733;
            border-radius: 12px;
            padding: 20px;
        }
        .endpoint {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px 0;
            border-bottom: 1px solid #1e2733;
        }
        .endpoint:last-child { border-bottom: none; }
        .method {
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 700;
            min-width: 60px;
            text-align: center;
        }
        .method.get { background: #1a3a2a; color: #7ee787; }
        .method.post { background: #1a2a3a; color: #58a6ff; }
        .endpoint .path { font-family: monospace; color: #c9d1d9; }
        .endpoint .desc { color: #8b949e; font-size: 0.85rem; margin-left: auto; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🔧 DevOps-RAG Dashboard</h1>
        <p>Enterprise DevOps & IT Troubleshooting Local RAG System — Monitoring</p>
    </div>
    <div class="container">
        <div class="stats-grid" id="stats"></div>

        <div class="section">
            <h2>📋 Son Sorgular</h2>
            <div class="table-wrapper">
                <table>
                    <thead>
                        <tr>
                            <th>Soru</th>
                            <th>Dil</th>
                            <th>Süre</th>
                            <th>Durum</th>
                            <th>Zaman</th>
                        </tr>
                    </thead>
                    <tbody id="queries"></tbody>
                </table>
            </div>
        </div>

        <div class="section">
            <h2>🔌 API Endpoint'leri</h2>
            <div class="api-section">
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/health</span>
                    <span class="desc">Sağlık kontrolü</span>
                </div>
                <div class="endpoint">
                    <span class="method post">POST</span>
                    <span class="path">/ask</span>
                    <span class="desc">RAG sorgusu (body: {"question": "..."})</span>
                </div>
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/stats</span>
                    <span class="desc">Sorgu istatistikleri</span>
                </div>
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/docs-list</span>
                    <span class="desc">Mevcut doküman listesi</span>
                </div>
                <div class="endpoint">
                    <span class="method post">POST</span>
                    <span class="path">/reindex</span>
                    <span class="desc">Yeniden indeksleme</span>
                </div>
                <div class="endpoint">
                    <span class="method get">GET</span>
                    <span class="path">/docs</span>
                    <span class="desc">Swagger API dokümantasyonu</span>
                </div>
            </div>
        </div>
    </div>
    <script>
        async function loadStats() {
            try {
                const res = await fetch('/stats');
                const data = await res.json();

                document.getElementById('stats').innerHTML = `
                    <div class="stat-card"><div class="label">Toplam Sorgu</div><div class="value">${data.total_queries}</div></div>
                    <div class="stat-card"><div class="label">Başarı Oranı</div><div class="value green">${data.success_rate}</div></div>
                    <div class="stat-card"><div class="label">Ort. Süre</div><div class="value">${data.avg_response_time}</div></div>
                    <div class="stat-card"><div class="label">P95 Süre</div><div class="value">${data.p95_response_time}</div></div>
                    <div class="stat-card"><div class="label">Türkçe Sorgu</div><div class="value info">${data.queries_by_language.tr || 0}</div></div>
                    <div class="stat-card"><div class="label">İngilizce Sorgu</div><div class="value info">${data.queries_by_language.en || 0}</div></div>
                `;

                const tbody = document.getElementById('queries');
                tbody.innerHTML = data.last_queries.map(q => `
                    <tr>
                        <td>${q.query}</td>
                        <td><span class="badge info">${q.lang}</span></td>
                        <td>${q.response_time}s</td>
                        <td><span class="badge ${q.success ? 'success' : 'error'}">${q.success ? 'OK' : 'ERR'}</span></td>
                        <td>${new Date(q.time).toLocaleTimeString()}</td>
                    </tr>
                `).join('');
            } catch(e) { console.error(e); }
        }
        loadStats();
        setInterval(loadStats, 5000);
    </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def dashboard():
    """Monitoring dashboard'unu göster."""
    return DASHBOARD_HTML


# ─── Run ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
