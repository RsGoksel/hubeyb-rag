"""Arama indeksini kurar: bge-m3 yoğun vektörler + parça meta verisi.

Kullanım:
    python api/build_index.py            # GPU varsa GPU
    python api/build_index.py --cpu
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from corpus import PROJECT_ROOT, build_chunks, embedding_text

INDEX_DIR = PROJECT_ROOT / "data" / "index"
CHUNKS_PATH = INDEX_DIR / "chunks.json"
EMBEDDINGS_PATH = INDEX_DIR / "embeddings.npy"
INFO_PATH = INDEX_DIR / "index_info.json"

MODEL_NAME = "BAAI/bge-m3"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()

    chunks = build_chunks()
    print(f"{len(chunks)} parça ({len({c['video_id'] for c in chunks})} video)")

    import torch
    from sentence_transformers import SentenceTransformer

    device = "cpu" if args.cpu or not torch.cuda.is_available() else "cuda"
    print(f"Model yükleniyor: {MODEL_NAME} ({device}) — ilk seferde ~2.2 GB indirilir...")
    t0 = time.time()
    model = SentenceTransformer(MODEL_NAME, device=device)
    print(f"Model hazır ({time.time() - t0:.0f}s)")

    # bge-m3 sorgu/belge öneki İSTEMEZ (e5 ailesinden farkı budur). Model kartı
    # düz metin bekler; yapay 'query:' / 'passage:' önekleri kaliteyi düşürür.
    texts = [embedding_text(c) for c in chunks]
    t0 = time.time()
    emb = model.encode(
        texts,
        batch_size=args.batch_size,
        normalize_embeddings=True,  # kosinüs = nokta çarpımı
        show_progress_bar=True,
        convert_to_numpy=True,
    ).astype(np.float32)
    print(f"Gömme üretildi: {emb.shape} ({time.time() - t0:.0f}s)")

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_PATH.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    np.save(EMBEDDINGS_PATH, emb)
    INFO_PATH.write_text(
        json.dumps(
            {
                "model": MODEL_NAME,
                "dimension": int(emb.shape[1]),
                "chunk_count": len(chunks),
                "video_count": len({c["video_id"] for c in chunks}),
                "normalized": True,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Yazıldı: {CHUNKS_PATH.name}, {EMBEDDINGS_PATH.name}, {INFO_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
