"""
Modern FastAPI Web Dashboard for the AeroPulse RAG Grounded QA Engine.
Provides an interactive web interface for:
  - Grounded RAG Q&A with source citations and similarity scores
  - Side-by-side RAG vs. Plain LLM comparison
  - Document corpus exploration
  - Chroma vector store administration
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from pathlib import Path
import time

from src.pipeline import RAGPipeline
from src.document_loader import DocumentLoader
from src.config import settings

app = FastAPI(
    title="AeroPulse RAG Grounded QA Engine",
    description="Interactive Retrieval-Augmented Generation Platform with ChromaDB and LLM grounding",
    version="1.0.0",
)

@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc: Exception):
    """Return a predictable JSON error instead of the server's plain-text 500 page."""
    print(f"[!] Unhandled API error on {request.url.path}: {type(exc).__name__}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "internal_server_error", "detail": "The RAG service encountered an internal error."},
    )

pipeline: Optional[RAGPipeline] = None


def get_pipeline() -> RAGPipeline:
    """
    Lazily initialise the RAG pipeline and populate an empty vector store.

    Vercel instances have ephemeral writable storage, so the bundled corpus is
    indexed into the configured runtime directory on each fresh instance.
    """
    global pipeline
    if pipeline is None:
        pipeline = RAGPipeline()
        if pipeline.vector_store.count() == 0:
            result = pipeline.ingest()
            if not result.get("success"):
                raise RuntimeError(
                    result.get("message", "Failed to index the bundled document corpus.")
                )
    return pipeline


class QueryRequest(BaseModel):
    question: str
    top_k: Optional[int] = 4


class IngestRequest(BaseModel):
    reset_existing: Optional[bool] = False


@app.get("/api/status")
def get_status():
    pipe = get_pipeline()
    stats = pipe.vector_store.get_stats()
    return {
        "status": "online",
        "vector_backend": stats.get("backend", "ChromaDB"),
        "total_chunks": stats.get("total_chunks", 0),
        "collection_name": stats.get("collection_name", "aeropulse_fleet_docs"),
        "embedding_provider": settings.EMBEDDING_PROVIDER,
        "llm_provider": settings.LLM_PROVIDER if settings.has_valid_llm_key() else "offline",
        "has_api_key": settings.has_valid_llm_key(),
    }


@app.post("/api/ingest")
def trigger_ingest(req: IngestRequest = IngestRequest()):
    pipe = get_pipeline()
    res = pipe.ingest(reset_existing=req.reset_existing or False)
    return res


@app.post("/api/query")
def run_query(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    pipe = get_pipeline()
    return pipe.query(req.question, top_k=req.top_k)


@app.post("/api/compare")
def run_compare(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    pipe = get_pipeline()
    return pipe.compare(req.question, top_k=req.top_k)


@app.get("/api/documents")
def list_documents():
    loader = DocumentLoader(settings.DOCS_DIR)
    docs = loader.load()
    return [
        {
            "doc_id": d.doc_id,
            "filename": d.filename,
            "title": d.title,
            "words": d.word_count,
            "characters": d.char_count,
            "estimated_tokens": d.estimated_tokens,
        }
        for d in docs
    ]


@app.get("/api/documents/{filename}")
def get_document(filename: str):
    file_path = settings.DOCS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Document not found.")
    return {
        "filename": filename,
        "content": file_path.read_text(encoding="utf-8"),
    }


@app.get("/", response_class=HTMLResponse)
def index_page():
    return HTML_CONTENT


HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AeroPulse RAG Grounded QA Engine</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #0b0f17;
      --card-bg: #111827;
      --card-border: #1f293d;
      --accent: #38bdf8;
      --accent-hover: #0284c7;
      --accent-glow: rgba(56, 189, 248, 0.15);
      --green: #10b981;
      --green-glow: rgba(16, 185, 129, 0.15);
      --red: #ef4444;
      --text: #f3f4f6;
      --text-muted: #94a3b8;
      --code-bg: #030712;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
      padding-bottom: 50px;
    }
    header {
      background: rgba(17, 24, 39, 0.8);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--card-border);
      padding: 18px 32px;
      position: sticky;
      top: 0;
      z-index: 100;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand-icon {
      width: 36px; height: 36px;
      background: linear-gradient(135deg, #38bdf8, #6366f1);
      border-radius: 8px;
      display: flex; align-items: center; justify-content: center;
      font-weight: bold; font-size: 20px;
    }
    .brand h1 { font-size: 1.25rem; font-weight: 700; letter-spacing: -0.5px; }
    .brand span { font-size: 0.8rem; color: var(--accent); font-weight: 500; }
    .badges { display: flex; gap: 10px; }
    .badge {
      font-size: 0.75rem; padding: 4px 10px; border-radius: 20px;
      background: #1e293b; border: 1px solid var(--card-border);
      display: flex; align-items: center; gap: 6px;
    }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--green); }
    .dot.pulse { animation: pulse 2s infinite; }
    @keyframes pulse { 0% { opacity: 0.4; } 50% { opacity: 1; } 100% { opacity: 0.4; } }
    
    .container { max-width: 1240px; margin: 30px auto; padding: 0 20px; }
    .nav-tabs {
      display: flex; gap: 8px; margin-bottom: 24px;
      border-bottom: 1px solid var(--card-border); padding-bottom: 8px;
    }
    .tab-btn {
      background: transparent; border: none; color: var(--text-muted);
      padding: 10px 18px; border-radius: 8px; cursor: pointer;
      font-size: 0.95rem; font-weight: 600; transition: all 0.2s;
    }
    .tab-btn:hover { color: var(--text); background: rgba(255, 255, 255, 0.04); }
    .tab-btn.active { color: var(--accent); background: var(--accent-glow); }
    
    .tab-content { display: none; }
    .tab-content.active { display: block; }

    /* Search Box */
    .search-card {
      background: var(--card-bg); border: 1px solid var(--card-border);
      border-radius: 14px; padding: 24px; margin-bottom: 24px;
      box-shadow: 0 10px 25px -5px rgba(0,0,0,0.4);
    }
    .input-group { display: flex; gap: 12px; }
    .search-input {
      flex: 1; background: var(--code-bg); border: 1px solid var(--card-border);
      border-radius: 10px; padding: 14px 18px; color: var(--text);
      font-size: 1rem; outline: none; transition: border-color 0.2s;
    }
    .search-input:focus { border-color: var(--accent); }
    .btn {
      background: var(--accent); color: #000; border: none; border-radius: 10px;
      padding: 12px 24px; font-weight: 600; cursor: pointer; font-size: 0.95rem;
      transition: background 0.2s, transform 0.1s; display: inline-flex;
      align-items: center; gap: 8px;
    }
    .btn:hover { background: var(--accent-hover); color: #fff; }
    .btn:active { transform: scale(0.98); }
    .btn-secondary { background: #1e293b; color: var(--text); border: 1px solid var(--card-border); }
    .btn-secondary:hover { background: #334155; }
    
    .quick-tags { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; align-items: center; }
    .quick-tag-label { font-size: 0.8rem; color: var(--text-muted); }
    .quick-tag {
      font-size: 0.78rem; padding: 4px 10px; border-radius: 6px;
      background: #1e293b; color: #cbd5e1; border: 1px solid var(--card-border);
      cursor: pointer; transition: all 0.2s;
    }
    .quick-tag:hover { border-color: var(--accent); color: var(--accent); }

    /* Answer Cards */
    .answer-card {
      background: var(--card-bg); border: 1px solid var(--card-border);
      border-radius: 14px; padding: 24px; margin-bottom: 24px;
    }
    .card-title {
      font-size: 1.1rem; font-weight: 600; margin-bottom: 16px;
      display: flex; justify-content: space-between; align-items: center;
    }
    .answer-text {
      background: rgba(16, 185, 129, 0.05); border-left: 4px solid var(--green);
      padding: 16px 20px; border-radius: 8px; font-size: 1rem; line-height: 1.7;
      white-space: pre-wrap; margin-bottom: 18px;
    }
    .citation-list { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
    .citation-badge {
      font-size: 0.75rem; padding: 4px 10px; border-radius: 6px;
      background: rgba(56, 189, 248, 0.1); border: 1px solid rgba(56, 189, 248, 0.3);
      color: var(--accent); font-family: 'JetBrains Mono', monospace;
    }

    /* Comparison Panels */
    .compare-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 20px; }
    @media (max-width: 850px) { .compare-grid { grid-template-columns: 1fr; } }
    .panel {
      background: var(--card-bg); border-radius: 12px; padding: 22px;
      border: 1px solid var(--card-border);
    }
    .panel.rag { border-top: 4px solid var(--green); }
    .panel.plain { border-top: 4px solid var(--red); }
    .panel-header { font-size: 1.05rem; font-weight: 700; margin-bottom: 14px; display: flex; align-items: center; gap: 8px; }
    .panel-body { font-size: 0.95rem; line-height: 1.6; white-space: pre-wrap; }

    /* Chunks Accordion */
    .chunks-section { margin-top: 24px; }
    .chunk-box {
      background: var(--code-bg); border: 1px solid var(--card-border);
      border-radius: 8px; padding: 14px 16px; margin-bottom: 12px;
    }
    .chunk-header {
      display: flex; justify-content: space-between; font-size: 0.8rem;
      color: var(--text-muted); font-family: 'JetBrains Mono', monospace;
      margin-bottom: 8px;
    }
    .chunk-content { font-size: 0.88rem; color: #cbd5e1; white-space: pre-wrap; }

    /* Tables */
    .data-table { width: 100%; border-collapse: collapse; margin-top: 16px; }
    .data-table th, .data-table td {
      text-align: left; padding: 12px 14px; border-bottom: 1px solid var(--card-border);
    }
    .data-table th { color: var(--text-muted); font-size: 0.82rem; text-transform: uppercase; }
    .data-table tr:hover { background: rgba(255, 255, 255, 0.02); }

    .loader {
      display: none; text-align: center; padding: 30px;
      color: var(--accent); font-weight: 500;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="brand-icon">⚡</div>
      <div>
        <h1>AeroPulse RAG Grounded QA</h1>
        <span>Vector Intelligence Engine v4.2</span>
      </div>
    </div>
    <div class="badges">
      <div class="badge"><div class="dot pulse"></div> ChromaDB Ready</div>
      <div class="badge" id="chunk-badge">Indexing Chunks...</div>
      <div class="badge" id="llm-badge">LLM: Inactive</div>
    </div>
  </header>

  <div class="container">
    <div class="nav-tabs">
      <button class="tab-btn active" onclick="switchTab('tab-qa')">🔍 Grounded RAG Q&A</button>
      <button class="tab-btn" onclick="switchTab('tab-compare')">⚖️ With RAG vs. Without RAG Showdown</button>
      <button class="tab-btn" onclick="switchTab('tab-corpus')">📚 Document Corpus (7 Chapters)</button>
      <button class="tab-btn" onclick="switchTab('tab-admin')">⚙️ Vector DB Admin</button>
    </div>

    <!-- TAB 1: Grounded QA -->
    <div id="tab-qa" class="tab-content active">
      <div class="search-card">
        <div class="input-group">
          <input type="text" id="qa-input" class="search-input" placeholder="Ask a question grounded in AeroPulse technical documentation..." value="What coolant and flow rate is required for the DockStation-TX900?">
          <button class="btn" onclick="executeQA()">Search RAG</button>
        </div>
        <div class="quick-tags">
          <span class="quick-tag-label">Try Questions:</span>
          <span class="quick-tag" onclick="setQA(this.innerText)">What coolant and flow rate is required for the DockStation-TX900?</span>
          <span class="quick-tag" onclick="setQA(this.innerText)">What is the AP-DeployLock velocity threshold for the ballistic parachute?</span>
          <span class="quick-tag" onclick="setQA(this.innerText)">What causes error ERR_ROTOR_ESC_DESYNC and how is it resolved?</span>
          <span class="quick-tag" onclick="setQA(this.innerText)">What are the factory certified PID coefficients for the AP-Gimbal-TX3?</span>
          <span class="quick-tag" onclick="setQA(this.innerText)">What are the mandatory battery retirement criteria at Cycle 600?</span>
        </div>
      </div>

      <div id="qa-loader" class="loader">Querying vector embeddings and synthesizing grounded answer...</div>

      <div id="qa-result" style="display: none;">
        <div class="answer-card">
          <div class="card-title">
            <span>Grounded Response</span>
            <span id="qa-meta" style="font-size: 0.8rem; color: var(--text-muted); font-weight: normal;"></span>
          </div>
          <div id="qa-answer-text" class="answer-text"></div>
          <div>
            <span style="font-size: 0.85rem; font-weight: 600; color: var(--text-muted);">Verified Document Sources:</span>
            <div id="qa-citations" class="citation-list"></div>
          </div>
        </div>

        <div class="chunks-section">
          <h3 style="font-size: 1rem; margin-bottom: 12px; color: var(--text-muted);">Retrieved Vector Chunks Injected into Context:</h3>
          <div id="qa-chunks-list"></div>
        </div>
      </div>
    </div>

    <!-- TAB 2: Compare Showdown -->
    <div id="tab-compare" class="tab-content">
      <div class="search-card">
        <h2 style="font-size: 1.15rem; margin-bottom: 8px;">The Proof: "Answerable ONLY from Your Documents"</h2>
        <p style="font-size: 0.88rem; color: var(--text-muted); margin-bottom: 16px;">
          Ask a question requiring proprietary internal engineering specifications. See how RAG accurately retrieves the exact facts while a plain ungrounded LLM call fails.
        </p>
        <div class="input-group">
          <input type="text" id="compare-input" class="search-input" value="What is the exact AP-DeployLock airspeed limit and squib firing squib current?">
          <button class="btn" onclick="executeCompare()">Run Showdown</button>
        </div>
      </div>

      <div id="compare-loader" class="loader">Running side-by-side evaluation (Grounded RAG vs. Plain LLM)...</div>

      <div id="compare-result" style="display: none;">
        <div class="compare-grid">
          <div class="panel rag">
            <div class="panel-header" style="color: var(--green);">
              <span>✓ WITH RAG (Grounded in Private Fleet Docs)</span>
            </div>
            <div id="compare-rag-ans" class="panel-body"></div>
            <div style="margin-top: 16px;">
              <span style="font-size: 0.8rem; color: var(--text-muted);">Sources Cited:</span>
              <div id="compare-rag-sources" class="citation-list"></div>
            </div>
          </div>

          <div class="panel plain">
            <div class="panel-header" style="color: var(--red);">
              <span>✗ WITHOUT RAG (Plain LLM Baseline / General Knowledge)</span>
            </div>
            <div id="compare-plain-ans" class="panel-body"></div>
            <div style="margin-top: 16px; font-size: 0.8rem; color: var(--text-muted);">
              Result: Lacks proprietary internal knowledge.
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- TAB 3: Corpus -->
    <div id="tab-corpus" class="tab-content">
      <div class="search-card">
        <h2 style="font-size: 1.15rem; margin-bottom: 8px;">Ingested Document Corpus</h2>
        <p style="font-size: 0.88rem; color: var(--text-muted);">Over 10,000 words across 7 chapters of authentic technical fleet specifications.</p>
        <table class="data-table" id="corpus-table">
          <thead>
            <tr>
              <th>Chapter / Document</th>
              <th>Doc ID</th>
              <th>Words</th>
              <th>Est. Tokens</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody id="corpus-tbody"></tbody>
        </table>
      </div>
      <div id="doc-modal" class="answer-card" style="display:none;">
        <div class="card-title">
          <span id="doc-modal-title">Document Content</span>
          <button class="btn btn-secondary" onclick="document.getElementById('doc-modal').style.display='none'">Close</button>
        </div>
        <pre id="doc-modal-content" style="background: var(--code-bg); padding: 16px; border-radius: 8px; font-family: 'JetBrains Mono', monospace; font-size: 0.85rem; max-height: 400px; overflow-y: auto; white-space: pre-wrap;"></pre>
      </div>
    </div>

    <!-- TAB 4: Admin -->
    <div id="tab-admin" class="tab-content">
      <div class="search-card">
        <h2 style="font-size: 1.15rem; margin-bottom: 12px;">Vector Database & Ingestion Controls</h2>
        <p style="font-size: 0.88rem; color: var(--text-muted); margin-bottom: 18px;">
          Manage ChromaDB persistent embeddings, re-index documents, and inspect vector properties.
        </p>
        <div style="display: flex; gap: 12px;">
          <button class="btn" onclick="triggerReindex(false)">Re-index Documents</button>
          <button class="btn btn-secondary" onclick="triggerReindex(true)">Reset & Full Rebuild</button>
        </div>
        <div id="admin-status" style="margin-top: 20px; font-size: 0.9rem;"></div>
      </div>
    </div>
  </div>

  <script>
    function switchTab(tabId) {
      document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
      document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
      document.getElementById(tabId).classList.add('active');
      event.target.classList.add('active');
      if (tabId === 'tab-corpus') loadCorpus();
    }

    function setQA(q) {
      document.getElementById('qa-input').value = q;
      executeQA();
    }

    async function readApiResponse(res) {
      const raw = await res.text();
      let data;
      try { data = raw ? JSON.parse(raw) : {}; }
      catch (_) { throw new Error(`Server returned non-JSON response (HTTP ${res.status}).`); }
      if (!res.ok) throw new Error(data.detail || data.message || data.error || `Request failed (HTTP ${res.status}).`);
      return data;
    }

    async function loadStatus() {
      try {
        const res = await fetch('/api/status');
        const data = await readApiResponse(res);
        document.getElementById('chunk-badge').innerText = `${data.total_chunks} Chunks Stored`;
        document.getElementById('llm-badge').innerText = `LLM: ${data.llm_provider.toUpperCase()}`;
      } catch (e) {
        console.error(e);
      }
    }

    async function executeQA() {
      const q = document.getElementById('qa-input').value.trim();
      if (!q) return;
      document.getElementById('qa-loader').style.display = 'block';
      document.getElementById('qa-result').style.display = 'none';

      try {
        const res = await fetch('/api/query', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({question: q, top_k: 4})
        });
        const data = await res.json();
        document.getElementById('qa-loader').style.display = 'none';
        document.getElementById('qa-result').style.display = 'block';

        document.getElementById('qa-answer-text').innerText = data.answer;
        document.getElementById('qa-meta').innerText = `Provider: ${data.provider} | Latency: ${data.duration_seconds}s`;

        const citContainer = document.getElementById('qa-citations');
        citContainer.innerHTML = '';
        data.sources.forEach(s => {
          const badge = document.createElement('span');
          badge.className = 'citation-badge';
          badge.innerText = s;
          citContainer.appendChild(badge);
        });

        const chunkList = document.getElementById('qa-chunks-list');
        chunkList.innerHTML = '';
        data.retrieved_chunks.forEach((c, idx) => {
          const div = document.createElement('div');
          div.className = 'chunk-box';
          div.innerHTML = `
            <div class="chunk-header">
              <span>#${idx+1} | ${c.source_file} (${c.section})</span>
              <span style="color: var(--green);">Match: ${c.similarity}%</span>
            </div>
            <div class="chunk-content">${c.text}</div>
          `;
          chunkList.appendChild(div);
        });
      } catch (e) {
        document.getElementById('qa-loader').style.display = 'none';
        alert('Query failed: ' + e);
      }
    }

    async function executeCompare() {
      const q = document.getElementById('compare-input').value.trim();
      if (!q) return;
      document.getElementById('compare-loader').style.display = 'block';
      document.getElementById('compare-result').style.display = 'none';

      try {
        const res = await fetch('/api/compare', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({question: q, top_k: 4})
        });
        const data = await res.json();
        document.getElementById('compare-loader').style.display = 'none';
        document.getElementById('compare-result').style.display = 'block';

        document.getElementById('compare-rag-ans').innerText = data.rag.answer;
        document.getElementById('compare-plain-ans').innerText = data.plain_llm.answer;

        const cit = document.getElementById('compare-rag-sources');
        cit.innerHTML = '';
        data.rag.sources.forEach(s => {
          const b = document.createElement('span');
          b.className = 'citation-badge';
          b.innerText = s;
          cit.appendChild(b);
        });
      } catch (e) {
        document.getElementById('compare-loader').style.display = 'none';
        alert('Comparison failed: ' + e);
      }
    }

    async function loadCorpus() {
      try {
        const res = await fetch('/api/documents');
        const docs = await res.json();
        const tbody = document.getElementById('corpus-tbody');
        tbody.innerHTML = '';
        docs.forEach(d => {
          const tr = document.createElement('tr');
          tr.innerHTML = `
            <td><strong>${d.title}</strong><br><small style="color:var(--text-muted);">${d.filename}</small></td>
            <td><code style="font-family:'JetBrains Mono'; color:var(--accent);">${d.doc_id}</code></td>
            <td>${d.words.toLocaleString()}</td>
            <td>${d.estimated_tokens.toLocaleString()}</td>
            <td><button class="btn btn-secondary" style="padding: 4px 10px; font-size: 0.8rem;" onclick="viewDoc('${d.filename}')">Inspect</button></td>
          `;
          tbody.appendChild(tr);
        });
      } catch (e) {
        console.error(e);
      }
    }

    async function viewDoc(fn) {
      try {
        const res = await fetch('/api/documents/' + encodeURIComponent(fn));
        const data = await res.json();
        document.getElementById('doc-modal-title').innerText = fn;
        document.getElementById('doc-modal-content').innerText = data.content;
        document.getElementById('doc-modal').style.display = 'block';
      } catch (e) {
        alert('Failed to load document: ' + e);
      }
    }

    async function triggerReindex(reset) {
      const statusDiv = document.getElementById('admin-status');
      statusDiv.innerHTML = '<span style="color:var(--accent);">Indexing documents... please wait.</span>';
      try {
        const res = await fetch('/api/ingest', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({reset_existing: reset})
        });
        const data = await res.json();
        statusDiv.innerHTML = `
          <div style="background: rgba(16,185,129,0.1); border: 1px solid var(--green); padding: 12px; border-radius: 8px; color: var(--green);">
            ✓ Ingestion Success! Indexed ${data.chunk_count} chunks from ${data.doc_count} documents in ${data.duration_seconds}s.
          </div>
        `;
        loadStatus();
      } catch (e) {
        statusDiv.innerHTML = '<span style="color:var(--red);">Ingestion failed: ' + e + '</span>';
      }
    }

    window.onload = () => {
      loadStatus();
    };
  </script>
</body>
</html>
"""

