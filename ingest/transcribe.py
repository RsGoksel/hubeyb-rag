"""Faz 1 / Adım 2 — Transkriptleri üretir ve hiyerarşik olarak kaydeder.

Her video için:
  1. Elle yüklenmiş Türkçe altyazı varsa onu indirir ve ayrıştırır.
  2. Yoksa sesi geçici indirir, faster-whisper (large-v3, yerel GPU) ile
     transkribe eder ve sesi siler.

Çıktı: data/shorts/<yıl>/<tarih>__<id>__<slug>/{meta.json, transcript.json, transcript.txt}

Kullanım:
    python ingest/transcribe.py                 # tümü, resumable
    python ingest/transcribe.py --limit 3       # ilk 3 (duman testi)
    python ingest/transcribe.py --model medium  # daha hızlı/düşük VRAM
"""
from __future__ import annotations

import argparse
import queue
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

from yt_dlp import YoutubeDL

from common import (
    CATALOG_PATH,
    ERRORS_PATH,
    ensure_js_runtime,
    read_json,
    video_dir,
    write_json,
    ydl_base_opts,
)
from subtitles import cues_to_plain_text, parse_cues

PREFETCH_WORKERS = 3  # GPU çalışırken ses indirmeyi paralel yürüt

# main() tarafından doldurulur: tüm yt-dlp çağrılarına eklenen kimlik seçenekleri
AUTH_OPTS: dict = {}

# yt-dlp kapanırken çerez kavanozunu cookiefile'a GERİ YAZAR. Birden fazla indirme
# thread'i aynı dosyayı paylaşırsa biri yazarken diğeri okur ve dosya bozuk görünür
# ("does not look like a Netscape format cookies file"). Her thread'e kendi kopyasını veriyoruz.
_thread_local = threading.local()
_cookie_dir: Path | None = None


def auth_opts() -> dict:
    """Çağıran thread'e özel çerez kopyasıyla yt-dlp seçenekleri."""
    opts = dict(AUTH_OPTS)
    src = opts.get("cookiefile")
    if not src or _cookie_dir is None:
        return opts
    mine = getattr(_thread_local, "cookiefile", None)
    if mine is None:
        mine = _cookie_dir / f"cookies_{threading.get_ident()}.txt"
        shutil.copyfile(src, mine)
        _thread_local.cookiefile = mine
    opts["cookiefile"] = str(mine)
    return opts


def log(msg: str) -> None:
    print(msg, flush=True)


def transcript_paths(video: dict) -> tuple[Path, Path, Path, Path]:
    d = video_dir(video.get("upload_date"), video["id"], video.get("title") or "")
    return d, d / "meta.json", d / "transcript.json", d / "transcript.txt"


def fetch_manual_subtitle(video: dict, workdir: Path) -> list[dict]:
    """Elle yüklenmiş altyazıyı indirip cue listesine çevirir."""
    lang = video["usable_manual_subtitle"]
    out = workdir / video["id"]
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": False,  # otomatik ASR/çeviri ASLA alınmaz
        "subtitleslangs": [lang],
        "subtitlesformat": "vtt",
        "outtmpl": str(out),
        **auth_opts(),
    }
    with YoutubeDL(opts) as ydl:
        ydl.download([video["url"]])
    files = sorted(workdir.glob(f"{video['id']}*.vtt")) + sorted(workdir.glob(f"{video['id']}*.srt"))
    if not files:
        raise FileNotFoundError(f"altyazı dosyası indirilemedi ({lang})")
    cues = parse_cues(files[0].read_text(encoding="utf-8", errors="replace"))
    for f in files:
        f.unlink(missing_ok=True)
    if not cues:
        raise ValueError("altyazı boş çıktı")
    return cues


def download_audio(video: dict, workdir: Path) -> Path:
    """Sesi indirip 16 kHz mono WAV'a çevirir (Whisper'ın beklediği biçim)."""
    out = workdir / video["id"]
    opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "bestaudio/best",
        "outtmpl": str(out) + ".%(ext)s",
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "wav"},
        ],
        "postprocessor_args": {"extractaudio": ["-ar", "16000", "-ac", "1"]},
        **auth_opts(),
    }
    with YoutubeDL(opts) as ydl:
        ydl.download([video["url"]])
    wav = workdir / f"{video['id']}.wav"
    if not wav.exists():
        found = list(workdir.glob(f"{video['id']}.*"))
        raise FileNotFoundError(f"ses indirilemedi; bulunanlar: {[f.name for f in found]}")
    return wav


def transcribe_audio(model, wav: Path) -> list[dict]:
    """faster-whisper ile transkripsiyon.

    condition_on_previous_text=False: shorts'larda arka plan müziği/tekrar
    Whisper'ı döngüye sokup aynı cümleyi tekrarlatabiliyor; bu onu engeller.
    """
    segments, _info = model.transcribe(
        str(wav),
        language="tr",
        task="transcribe",
        beam_size=5,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        condition_on_previous_text=False,
    )
    return [
        {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
        for s in segments
        if s.text and s.text.strip()
    ]


def save(video: dict, cues: list[dict], source: str) -> Path:
    d, meta_p, json_p, txt_p = transcript_paths(video)
    d.mkdir(parents=True, exist_ok=True)

    plain = cues_to_plain_text(cues)
    meta = {
        "id": video["id"],
        "title": video.get("title"),
        "url": video["url"],
        "shorts_url": video.get("shorts_url"),
        "upload_date": video.get("upload_date"),
        "duration": video.get("duration"),
        "view_count": video.get("view_count"),
        "like_count": video.get("like_count"),
        "tags": video.get("tags") or [],
        "thumbnail": video.get("thumbnail"),
        "description": video.get("description"),
        "transcript_source": source,  # "manual_subtitle" | "whisper:<model>"
        "segment_count": len(cues),
        "char_count": len(plain),
    }
    write_json(meta_p, meta)
    write_json(json_p, {"id": video["id"], "source": source, "segments": cues})
    txt_p.write_text(plain, encoding="utf-8")
    return d


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="ilk N video (test için)")
    parser.add_argument("--model", default="large-v3")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--compute-type", default="float16")
    parser.add_argument("--force", action="store_true", help="mevcut transkriptleri yeniden üret")
    parser.add_argument("--cookies", default=None, help="cookies.txt yolu (varsayılan: proje kökü)")
    parser.add_argument("--cookies-from-browser", default=None, help="chrome | brave | edge | firefox")
    args = parser.parse_args()

    deno = ensure_js_runtime()
    if deno:
        log(f"JS runtime: {deno}")
    else:
        log("UYARI: deno bulunamadı. YouTube 'n challenge' çözülemez, ses formatları görünmez.")

    global AUTH_OPTS
    AUTH_OPTS = ydl_base_opts(args.cookies, args.cookies_from_browser)
    if AUTH_OPTS.get("cookiefile"):
        log(f"Çerez dosyası kullanılıyor: {AUTH_OPTS['cookiefile']}")
    elif AUTH_OPTS.get("cookiesfrombrowser"):
        log(f"Tarayıcı çerezleri kullanılıyor: {AUTH_OPTS['cookiesfrombrowser'][0]}")
    else:
        log("UYARI: çerez yok. YouTube bot kontrolüne takılabilir (bkz. cookies.txt).")

    catalog = read_json(CATALOG_PATH)
    if not catalog:
        log(f"Katalog yok: {CATALOG_PATH}. Önce 'python ingest/catalog.py' çalıştır.")
        return 1

    videos = catalog["videos"][: args.limit] if args.limit else catalog["videos"]
    pending = [v for v in videos if args.force or not transcript_paths(v)[2].exists()]
    log(f"{len(videos)} video, {len(pending)} tanesi işlenecek ({len(videos) - len(pending)} zaten hazır).")
    if not pending:
        return 0

    needs_whisper = [v for v in pending if not v.get("usable_manual_subtitle")]
    model = None
    if needs_whisper:
        from faster_whisper import WhisperModel

        log(f"Whisper yükleniyor: {args.model} ({args.device}/{args.compute_type})... ilk seferde model indirilir.")
        t0 = time.time()
        model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)
        log(f"Model hazır ({time.time() - t0:.0f}s). {len(needs_whisper)} video Whisper'a gidecek.")

    workdir = Path(tempfile.mkdtemp(prefix="hubeyb_audio_"))
    global _cookie_dir
    _cookie_dir = workdir
    # Yalnızca bu çalışmanın hataları yazılır; önceki çalışmadan kalan kayıtlar
    # yanıltıcı oluyordu (düzelen videolar hâlâ hatalı görünüyordu).
    errors: list[dict] = []
    ready: queue.Queue = queue.Queue(maxsize=PREFETCH_WORKERS * 2)

    def producer() -> None:
        """Sesleri/altyazıları önden indirir; GPU'yu beklemede bırakmaz."""
        with __import__("concurrent.futures", fromlist=["x"]).ThreadPoolExecutor(
            max_workers=PREFETCH_WORKERS
        ) as pool:
            futures = {}
            for v in pending:
                if v.get("usable_manual_subtitle"):
                    futures[pool.submit(fetch_manual_subtitle, v, workdir)] = (v, "manual")
                else:
                    futures[pool.submit(download_audio, v, workdir)] = (v, "audio")
            for fut in __import__("concurrent.futures", fromlist=["x"]).as_completed(futures):
                v, kind = futures[fut]
                try:
                    ready.put((v, kind, fut.result(), None))
                except Exception as exc:
                    ready.put((v, kind, None, exc))
        ready.put(None)  # bitiş işareti

    threading.Thread(target=producer, daemon=True).start()

    done = failed = 0
    total_audio = 0.0
    t_start = time.time()
    try:
        while True:
            item = ready.get()
            if item is None:
                break
            video, kind, payload, exc = item
            label = (video.get("title") or "")[:45]
            if exc is not None:
                failed += 1
                errors.append({"id": video["id"], "step": f"fetch:{kind}", "error": str(exc)})
                log(f"  HATA {video['id']} ({kind}): {exc}")
                continue
            try:
                if kind == "manual":
                    cues, source = payload, "manual_subtitle"
                else:
                    cues = transcribe_audio(model, payload)
                    source = f"whisper:{args.model}"
                    payload.unlink(missing_ok=True)
                    total_audio += video.get("duration") or 0
                if not cues:
                    raise ValueError("transkript boş çıktı (sessiz video olabilir)")
                out_dir = save(video, cues, source)
            except Exception as e:
                failed += 1
                errors.append({"id": video["id"], "step": "transcribe", "error": str(e)})
                log(f"  HATA {video['id']}: {e}")
                continue
            done += 1
            elapsed = time.time() - t_start
            rate = f"{total_audio / elapsed:.1f}x" if elapsed > 0 and total_audio else "-"
            log(f"  [{done + failed}/{len(pending)}] {video['id']} {source:18s} {len(cues):3d} segment  hız={rate}  {label}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        if errors:
            write_json(ERRORS_PATH, errors)
        else:
            ERRORS_PATH.unlink(missing_ok=True)

    log("")
    log(f"Bitti: {done} başarılı, {failed} hatalı. Süre: {(time.time() - t_start) / 60:.1f} dk.")
    if failed:
        log(f"Hatalar: {ERRORS_PATH}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
