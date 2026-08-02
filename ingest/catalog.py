"""Faz 1 / Adım 1 — Kanal kataloğunu çıkarır.

Kanaldaki tüm shorts'ları listeler, her biri için meta veriyi ve
ELLE yüklenmiş altyazı durumunu tespit eder -> data/catalog.json

Kullanım:
    python ingest/catalog.py            # eksikleri tamamlar (resumable)
    python ingest/catalog.py --refresh  # her şeyi yeniden çeker
"""
from __future__ import annotations

import argparse
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from yt_dlp import YoutubeDL

from common import CATALOG_PATH, CHANNEL_SHORTS_URL, read_json, write_json

# Elle yüklenmiş altyazıda kabul ettiğimiz dil kodları. YouTube otomatik ASR ve
# otomatik çevirileri 'automatic_captions' altında gelir; oraya hiç bakmıyoruz.
ACCEPTED_SUB_LANGS = ("tr", "tr-TR", "tr-orig")

_print_lock = threading.Lock()


def log(msg: str) -> None:
    with _print_lock:
        print(msg, flush=True)


def list_short_ids() -> list[str]:
    """Kanalın /shorts sekmesindeki tüm video id'lerini döndürür."""
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
    with YoutubeDL(opts) as ydl:
        playlist = ydl.extract_info(CHANNEL_SHORTS_URL, download=False)
    return [e["id"] for e in playlist.get("entries", []) if e.get("id")]


def fetch_metadata(video_id: str) -> dict:
    """Tek bir videonun tam meta verisini çeker."""
    opts = {"quiet": True, "no_warnings": True, "skip_download": True}
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)

    manual_subs = sorted((info.get("subtitles") or {}).keys())
    usable = [lang for lang in manual_subs if lang in ACCEPTED_SUB_LANGS]

    return {
        "id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
        "title": info.get("title"),
        "description": info.get("description"),
        "upload_date": info.get("upload_date"),
        "duration": info.get("duration"),
        "view_count": info.get("view_count"),
        "like_count": info.get("like_count"),
        "tags": info.get("tags") or [],
        "thumbnail": info.get("thumbnail"),
        "manual_subtitle_langs": manual_subs,
        "usable_manual_subtitle": usable[0] if usable else None,
        "auto_caption_count": len(info.get("automatic_captions") or {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="mevcut kayıtları da yeniden çek")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None, help="ilk N video (test için)")
    args = parser.parse_args()

    log("Kanal listeleniyor...")
    ids = list_short_ids()
    if args.limit:
        ids = ids[: args.limit]
    log(f"{len(ids)} short bulundu.")

    existing = {v["id"]: v for v in (read_json(CATALOG_PATH, default={}) or {}).get("videos", [])}
    todo = ids if args.refresh else [vid for vid in ids if vid not in existing]
    log(f"{len(todo)} video için meta veri çekilecek ({len(ids) - len(todo)} tanesi zaten var).")

    errors: list[dict] = []
    done = 0
    if todo:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(fetch_metadata, vid): vid for vid in todo}
            for fut in as_completed(futures):
                vid = futures[fut]
                try:
                    meta = fut.result()
                except Exception as exc:  # tek videonun hatası boru hattını durdurmaz
                    errors.append({"id": vid, "step": "catalog", "error": str(exc)})
                    log(f"  HATA {vid}: {exc}")
                    continue
                existing[vid] = meta
                done += 1
                sub = meta["usable_manual_subtitle"] or "-"
                log(f"  [{done}/{len(todo)}] {vid} altyazı={sub} {meta['duration']}s  {(meta['title'] or '')[:50]}")

    # Kanal sırasını koru
    ordered = [existing[vid] for vid in ids if vid in existing]
    with_subs = [v for v in ordered if v["usable_manual_subtitle"]]

    write_json(
        CATALOG_PATH,
        {
            "channel": CHANNEL_SHORTS_URL,
            "total": len(ordered),
            "with_manual_subtitles": len(with_subs),
            "needs_whisper": len(ordered) - len(with_subs),
            "videos": ordered,
        },
    )

    log("")
    log(f"Katalog yazıldı: {CATALOG_PATH}")
    log(f"  Toplam short          : {len(ordered)}")
    log(f"  Elle altyazısı olan   : {len(with_subs)}")
    log(f"  Whisper gerektiren    : {len(ordered) - len(with_subs)}")
    if errors:
        log(f"  Hatalı                : {len(errors)}  (bkz. errors.json)")
        from common import ERRORS_PATH

        write_json(ERRORS_PATH, errors)
    return 0


if __name__ == "__main__":
    sys.exit(main())
