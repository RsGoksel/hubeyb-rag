# Hubeyb RAG — Tasarım Dokümanı

**Tarih:** 2026-08-02
**Durum:** Onaylandı (Faz 1 uygulanıyor)

## Amaç

`youtube.com/@Hubeyb` kanalındaki dini içerikli 133 short videoyu indirip transkribe etmek,
hiyerarşik olarak diske kaydetmek ve bu korpus üzerine kaynak gösteren bir RAG web uygulaması kurmak.

## Kapsam

- **Dahil:** 133 short (`/shorts` sekmesi)
- **Hariç (şimdilik):** 89 uzun video — aynı boru hattı sonradan çalıştırılabilir
- **Medya:** Kalıcı olarak saklanmaz. Ses geçici indirilir, transkripsiyon sonrası silinir.

## Fazlar

| Faz | İçerik | Durum |
|-----|--------|-------|
| 1 | Katalog + transkript + hiyerarşik kayıt | **Tamamlandı** — 133/133, 2.444 segment, 169.809 karakter |
| 2 | Zenginleştirme (özet, konu, ayet ref, SSS) + konu taksonomisi | Sırada |
| 3 | İndeks (bge-m3 gömme + BM25) + retrieval servisi | Sırada |
| 4 | Next.js web uygulaması | Sırada |

## Faz 1 — Katalog ve Transkript

### Akış

```
yt-dlp (flat)          → catalog.json          133 short'un meta verisi
  ↓
her video için:
  elle altyazı var mı? ─evet→ altyazıyı indir, ayrıştır
       │hayır
       ↓
  bestaudio indir → ffmpeg 16kHz mono → Groq whisper-large-v3 (lang=tr) → ses sil
  ↓
transcript.json (zaman damgalı segmentler) + transcript.txt (düz metin)
```

### Altyazı kuralı (kullanıcı kararı)

Kanal sahibinin **elle yüklediği** altyazı varsa o kullanılır. YouTube'un otomatik ASR'si
(`tr-orig`) ve otomatik çevirileri **kullanılmaz** — bunun yerine Whisper çalışır.

Örneklem (12 video) sonucu: elle yüklenmiş altyazı bulunamadı → pratikte tüm korpus Whisper'dan geçecek.
Boru hattı yine de her video için tek tek kontrol eder.

### Dizin yapısı

```
data/
├─ catalog.json
├─ shorts/
│   └─ <yıl>/
│       └─ <YYYY-MM-DD>__<videoId>__<slug>/
│           ├─ meta.json          # başlık, tarih, süre, url, kaynak(manual|whisper)
│           ├─ transcript.json    # zaman damgalı segmentler
│           └─ transcript.txt     # düz metin
└─ index/                          # Faz 3
```

**Neden tarih hiyerarşisi:** çakışmasız, kararlı, tek doğruluk kaynağı.
Konu hiyerarşisi ayrı bir katman (`index/topics.json`) olarak gelir — bir video birden çok
konuya girebildiği için klasör ağacı buna uygun değil.

### Dayanıklılık

- **Resumable:** transkripti mevcut video atlanır
- **Rate limit:** 429'da üstel geri çekilme
- **Hata izolasyonu:** bir videonun hatası boru hattını durdurmaz, `errors.json`'a yazılır

## Faz 2 — Zenginleştirme

Her short için Groq LLM (`llama-3.3-70b-versatile`) ile:

- `ozet` — 2-3 cümle
- `konular[]` — dondurulmuş taksonomiden etiketler
- `ayet_referanslari[]` — geçen sure/ayet atıfları
- `sss` — `{soru, kisa_cevap}` — web'deki açılır konu barlarını besler

**Taksonomi veriden çıkarılır:** 133 başlık + özet LLM'e verilir, iki seviyeli konu ağacı
önerilir, kullanıcı onayından sonra dondurulur, sonra atama yapılır.

## Faz 3 — Retrieval

- **Gömme:** `BAAI/bge-m3` (1024 boyut, Python + sentence-transformers)
- **Yeniden sıralama:** `BAAI/bge-reranker-v2-m3` cross-encoder
- **Hibrit:** vektör + BM25, RRF ile birleştirme
- **Gerekçe:** dini içerikte "Nisa 34", "talak", özel isimler gibi birebir eşleşmeler kritik;
  saf vektör araması bunları kaçırır. Reranker hassasiyeti belirgin artırır.
- **Prefix uyarısı:** e5 ailesi kullanılırsa `query:` / `passage:` önekleri zorunlu.
  bge-m3'te gerekmez, ancak model değişirse kontrol edilmeli.

**Mimari sonuç:** gömme ve reranker Python'da yaşadığı için sorgu anında da Python gerekir.
Next.js'in konuşacağı küçük bir **FastAPI retrieval servisi** kurulur.

## Faz 4 — Web (Next.js 15 + TypeScript + Tailwind)

- Üstte arama/soru kutusu → akan (streaming) cevap + kaynak short kartları (gömülü oynatıcı,
  ilgili saniyeye atlar)
- **SSS bölümü:** konu başlıklarına göre açılır barlar (ör. "Dinde gereksiz detaycılık",
  "Bakara suresi") — Faz 2 verisinden otomatik dolar
- `/short/[id]` — oynatıcı + tam transkript + ilgili shorts

**Cevap disiplini:** LLM yalnızca verilen transkript parçalarına dayanır; kaynakta yoksa
"bu konuda kanalda içerik bulamadım" der. Her iddia kaynak short'a bağlanır.
Dini içerikte uydurma cevap en büyük risk — kaynaksız cevap üretilmez.

## Sırlar

`GROQ_API_KEY` yalnızca `.env` içinde, `.gitignore`'da. Tarayıcıya asla gönderilmez.
Proje kökündeki `grok_api.txt` `.env`'e taşınır.

**Not:** Anahtar `gsk_` ile başlıyor → xAI **Grok** değil, **Groq** (console.groq.com).

## Test

- Python: altyazı ayrıştırma, chunk'lama, slug üretimi için pytest + fixture
- Uçtan uca duman testi: 3 short'luk mini korpus

## Tahminler

| Kalem | Değer |
|-------|-------|
| Toplam ses | ~2,6 saat |
| Transkripsiyon süresi | 15–25 dk |
| Kalıcı disk (sadece metin) | ~5 MB |
| Whisper maliyeti | birkaç kuruş |
