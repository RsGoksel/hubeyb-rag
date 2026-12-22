# Hubeyb RAG

`youtube.com/@Hubeyb` kanalındaki 133 kısa videonun transkriptleri üzerinde,
kaynak gösteren bir soru-cevap arayüzü.

## Çalıştırma

İki süreç gerekiyor. Ayrı terminallerde:

```bash
# 1) Getirim servisi — bge-m3 + reranker, GPU'da
python api/serve.py            # http://127.0.0.1:8008

# 2) Web arayüzü
cd web && npm run dev          # http://localhost:3000
```

Getirim servisi ilk açılışta modelleri yükler (~40 sn). Web arayüzü ona
`RETRIEVAL_URL` üzerinden bağlanır.

## Yapı

```
data/
├─ catalog.json                    133 videonun meta verisi
├─ shorts/<yıl>/<tarih>__<id>__<slug>/
│   ├─ meta.json                   başlık, tarih, süre, izlenme, kaynak
│   ├─ transcript.json             zaman damgalı segmentler
│   └─ transcript.txt              düz metin
└─ index/
    ├─ chunks.json                 145 arama parçası
    ├─ embeddings.npy              145 × 1024 (bge-m3)
    └─ index_info.json

ingest/     katalog + transkripsiyon (yt-dlp, faster-whisper)
api/        getirim servisi (FastAPI, bge-m3, BM25, reranker)
web/        arayüz (Next.js, TypeScript, Tailwind)
tests/      pytest
```

## Boru hattı

```
python ingest/catalog.py       kanalı listele          -> data/catalog.json
python ingest/transcribe.py    transkript üret         -> data/shorts/**
python api/build_index.py      gömme indeksini kur     -> data/index/**
```

Üçü de **resumable** — yarıda kalırsa kaldığı yerden devam eder.

`transcribe.py` her video için önce kanal sahibinin ELLE yüklediği altyazıyı
arar; yoksa sesi geçici indirip `faster-whisper large-v3` ile yerelde
transkribe eder ve sesi siler. YouTube'un otomatik ASR'si kullanılmaz.

## Getirim

Hibrit: **BM25** (birebir terim — "Nisa 34", "Göbeklitepe") + **bge-m3** yoğun
vektör (anlamsal), **RRF** ile birleştirilir, **bge-reranker-v2-m3**
cross-encoder ile yeniden sıralanır.

Reranker skoru `MIN_SCORE` eşiğini geçen parça yoksa sistem LLM'i hiç çağırmaz
ve "kanalda bu konuda içerik yok" der. Ölçümde kanaldaki konular 0.6–1.0,
kanalda olmayanlar 0.00 dönüyor.

## Cevap üretimi

`grok-4.5`, yalnızca getirilen transkript parçalarına dayanarak. Her iddia
`[1]`, `[2]` ile kaynağa bağlanır. Model fetva vermez, Hubeyb'in ne anlattığını
aktarır. Kaynak yetmiyorsa bunu söyler.

## Gereksinimler

- Python 3.13, `pip install -r requirements.txt`
- Node 22+
- ffmpeg, deno (yt-dlp'nin YouTube JS challenge'ını çözmesi için)
- CUDA'lı PyTorch (yoksa `--cpu`, çok daha yavaş)
- `.env` ve `web/.env.local` içinde API anahtarları

## Yeniden indirme gerekirse

YouTube bot kontrolü nedeniyle `cookies.txt` (Netscape biçimi) gerekiyor.
Proje köküne konursa `ingest/transcribe.py` onu otomatik kullanır.

## Durum

| Faz | Durum |
|-----|-------|
| 1 · katalog + transkript | tamam — 133/133, 2.444 segment |
| 2 · özet/konu/ayet çıkarımı | yapılmadı |
| 3 · indeks + getirim | tamam — 145 parça |
| 4 · web arayüzü | temel sürüm çalışıyor |

## Lisans

Kod MIT lisanslıdır ([LICENSE](LICENSE)). `data/` klasöründeki transkriptler ve video meta verileri [@Hubeyb](https://www.youtube.com/@Hubeyb) kanalındaki videolardan üretilmiştir; içeriğin hakları kanal sahibine aittir ve MIT lisansının kapsamında değildir.
