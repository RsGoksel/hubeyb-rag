"""Transkriptleri arama parçalarına (chunk) çevirir.

Shorts kısa olduğu için varsayılan olarak her video TEK parçadır — bu, kaynak
gösterimini de temiz tutar (bir sonuç = bir video). Yalnızca uzun olanlar
segment sınırlarından bölünür.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SHORTS_GLOB = str(PROJECT_ROOT / "data" / "shorts" / "**" / "meta.json")

# Bu uzunluğun üstündeki transkriptler bölünür. Medyan 1156 karakter olduğu için
# 133 videonun yalnızca 12'si etkilenir.
MAX_CHARS = 1800
OVERLAP_SEGMENTS = 1  # parçalar arası bağlam kopmasın diye bir segment örtüşme


def _split_segments(segments: list[dict], max_chars: int) -> list[list[dict]]:
    """Segmentleri, her biri max_chars'ı aşmayan gruplara böler.

    Bölme her zaman segment (yani cümle) sınırındadır; kelime ortasından kesmez.
    """
    total = sum(len(s["text"]) + 1 for s in segments)
    if total <= max_chars:
        return [segments]

    groups: list[list[dict]] = []
    current: list[dict] = []
    size = 0
    for seg in segments:
        seg_len = len(seg["text"]) + 1
        if current and size + seg_len > max_chars:
            groups.append(current)
            current = current[-OVERLAP_SEGMENTS:] if OVERLAP_SEGMENTS else []
            size = sum(len(s["text"]) + 1 for s in current)
        current.append(seg)
        size += seg_len
    if current:
        groups.append(current)
    return groups


def build_chunks() -> list[dict]:
    """Diskteki tüm transkriptleri okuyup arama parçalarına çevirir."""
    chunks: list[dict] = []
    for meta_path in sorted(glob.glob(SHORTS_GLOB, recursive=True)):
        folder = os.path.dirname(meta_path)
        meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
        tr = json.loads(Path(folder, "transcript.json").read_text(encoding="utf-8"))
        segments = tr["segments"]
        groups = _split_segments(segments, MAX_CHARS)

        for i, group in enumerate(groups):
            text = " ".join(s["text"] for s in group).strip()
            if not text:
                continue
            chunks.append(
                {
                    "chunk_id": f"{meta['id']}#{i}",
                    "video_id": meta["id"],
                    "part": i,
                    "part_count": len(groups),
                    "title": meta["title"],
                    "text": text,
                    "start": group[0]["start"],
                    "end": group[-1]["end"],
                    "upload_date": meta.get("upload_date"),
                    "duration": meta.get("duration"),
                    "view_count": meta.get("view_count"),
                    "thumbnail": meta.get("thumbnail"),
                    "url": meta["url"],
                    "shorts_url": meta.get("shorts_url"),
                    "transcript_source": meta.get("transcript_source"),
                }
            )
    return chunks


def embedding_text(chunk: dict) -> str:
    """Gömme için metin. Başlık dahil edilir çünkü başlıklar sorunun kendisidir
    ('Göbeklitepe İslamı Çürütür Mü?') ve kullanıcı sorusuna doğrudan benzer."""
    return f"{chunk['title']}\n\n{chunk['text']}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cs = build_chunks()
    videos = {c["video_id"] for c in cs}
    multi = sorted({c["video_id"] for c in cs if c["part_count"] > 1})
    lens = sorted(len(c["text"]) for c in cs)
    print(f"video: {len(videos)} | parça: {len(cs)}")
    print(f"birden fazla parçaya bölünen: {len(multi)}")
    print(f"parça uzunluğu: min={lens[0]} medyan={lens[len(lens)//2]} max={lens[-1]}")
