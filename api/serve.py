"""Getirim servisi — Next.js'in konuştuğu FastAPI uygulaması.

Modeller (bge-m3 + reranker) burada bir kez yüklenir ve bellekte kalır.
Cevap üretimi burada YAPILMAZ; onu Next.js Grok ile yapar. Bu ayrım sayesinde
LLM sağlayıcısını değiştirmek getirim tarafına dokunmaz.

Çalıştırma:
    python api/serve.py            # http://127.0.0.1:8008
"""
from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from corpus import PROJECT_ROOT
from retrieval import MIN_SCORE, Retriever

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Getirim modelleri yükleniyor (bge-m3 + bge-reranker-v2-m3)...", flush=True)
    state["retriever"] = Retriever()
    r = state["retriever"]
    print(f"Hazır: {len(r.chunks)} parça, cihaz={r.device}", flush=True)
    yield
    state.clear()


app = FastAPI(title="Hubeyb Getirim Servisi", lifespan=lifespan)

# Yalnızca yereldeki Next.js geliştirme sunucusu
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=6, ge=1, le=20)
    min_score: float = MIN_SCORE


def _retriever() -> Retriever:
    r = state.get("retriever")
    if r is None:
        raise HTTPException(503, "Getirim servisi henüz hazır değil")
    return r


@app.get("/health")
def health():
    r = state.get("retriever")
    return {
        "ready": r is not None,
        "chunks": len(r.chunks) if r else 0,
        "device": r.device if r else None,
    }


@app.post("/search")
def search(req: SearchRequest):
    results = _retriever().search(req.query, top_k=req.top_k, min_score=req.min_score)
    return {
        "query": req.query,
        "found": len(results) > 0,
        "results": [
            {
                "chunk_id": c["chunk_id"],
                "video_id": c["video_id"],
                "title": c["title"],
                "text": c["text"],
                "start": c["start"],
                "end": c["end"],
                "part": c["part"],
                "part_count": c["part_count"],
                "upload_date": c["upload_date"],
                "duration": c["duration"],
                "view_count": c["view_count"],
                "thumbnail": c["thumbnail"],
                "url": c["url"],
                "shorts_url": c["shorts_url"],
                "score": round(c["score"], 4),
            }
            for c in results
        ],
    }


@app.get("/corpus")
def corpus():
    """Tüm videoların hafif listesi — arayüzdeki korpus şeridi bunu kullanır."""
    r = _retriever()
    seen: dict[str, dict] = {}
    for c in r.chunks:
        if c["video_id"] not in seen:
            seen[c["video_id"]] = {
                "video_id": c["video_id"],
                "title": c["title"],
                "upload_date": c["upload_date"],
                "duration": c["duration"],
                "view_count": c["view_count"],
                "shorts_url": c["shorts_url"],
            }
    videos = sorted(seen.values(), key=lambda v: v["upload_date"] or "")
    return {"count": len(videos), "videos": videos}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=int(os.environ.get("RETRIEVAL_PORT", 8008)),
        log_level="info",
    )
