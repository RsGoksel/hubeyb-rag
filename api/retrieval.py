"""Hibrit getirim: BM25 + yoğun vektör -> RRF -> cross-encoder yeniden sıralama.

Neden hibrit: dini içerikte "Nisa 34", "Göbeklitepe", "Zariyat 49" gibi birebir
eşleşmeler kritik; saf vektör araması bunları kaçırabiliyor. Neden reranker:
cross-encoder sorgu ile parçayı birlikte okuduğu için hassasiyeti belirgin artırır.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from build_index import CHUNKS_PATH, EMBEDDINGS_PATH, INFO_PATH, MODEL_NAME

RERANKER_NAME = "BAAI/bge-reranker-v2-m3"
RRF_K = 60  # Reciprocal Rank Fusion sabiti (literatürdeki standart değer)

# Reranker skoru için alt eşik. Ölçümde kanaldaki konular ~0.6–1.0, kanalda
# OLMAYAN konular ise 0.00 dönüyor; aradaki boşluk çok net. 0.15 güvenli bir sınır:
# eşiği geçen parça kalmazsa "kanalda bu konuda içerik yok" diyebiliyoruz.
MIN_SCORE = 0.15

# Türkçe: küçültme + aksan sadeleştirme. 'I'.lower() Python'da 'i' verir ama
# Türkçe'de 'ı' olmalı; str.translate ile açıkça eşliyoruz.
_TR_LOWER = str.maketrans("IİĞÜŞÖÇ", "iigusoc")
_DEASCII = str.maketrans({"ı": "i", "ğ": "g", "ü": "u", "ş": "s", "ö": "o", "ç": "c", "â": "a", "î": "i", "û": "u"})
_TOKEN = re.compile(r"[a-z0-9]+")

# Türkçe eklerin kaba temizliği. Tam bir stemmer değil; amaç "ayetin"/"ayete"/
# "ayetler" gibi biçimleri BM25 için aynı kökte buluşturmak. Yoğun vektör zaten
# anlamsal eşleşmeyi taşıdığı için burada agresif olmaya gerek yok.
_SUFFIXES = (
    "lerinden", "larindan", "lerimiz", "larimiz", "lerinin", "larinin",
    "leri", "lari", "lerin", "larin", "lere", "lara", "lerde", "larda",
    "ler", "lar", "nin", "nin", "nun", "nun", "in", "in", "un", "un",
    "de", "da", "te", "ta", "den", "dan", "ten", "tan", "ye", "ya",
    "yi", "yi", "yu", "yu", "si", "si", "su", "su", "i", "e", "a",
)


def normalize(text: str) -> str:
    return text.translate(_TR_LOWER).lower().translate(_DEASCII)


def stem(token: str) -> str:
    """Kelime en az 4 harf kalacak şekilde bilinen bir eki atar."""
    for suf in _SUFFIXES:
        if len(token) - len(suf) >= 4 and token.endswith(suf):
            return token[: -len(suf)]
    return token


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(normalize(text))]


class BM25:
    """Okapi BM25. Korpus 145 parça olduğu için harici bağımlılığa değmiyor."""

    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.doc_count = len(docs)
        self.doc_len = np.array([len(d) for d in docs], dtype=np.float32)
        self.avg_len = float(self.doc_len.mean()) if self.doc_count else 0.0
        self.freqs = [Counter(d) for d in docs]
        df: Counter = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {
            term: math.log(1 + (self.doc_count - n + 0.5) / (n + 0.5)) for term, n in df.items()
        }
        self.postings: dict[str, list[int]] = defaultdict(list)
        for i, d in enumerate(docs):
            for term in set(d):
                self.postings[term].append(i)

    def scores(self, query: str) -> np.ndarray:
        out = np.zeros(self.doc_count, dtype=np.float32)
        for term in tokenize(query):
            idf = self.idf.get(term)
            if idf is None:
                continue
            for i in self.postings[term]:
                f = self.freqs[i][term]
                denom = f + self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avg_len)
                out[i] += idf * (f * (self.k1 + 1)) / denom
        return out


def rrf(rankings: list[list[int]], k: int = RRF_K) -> dict[int, float]:
    """Reciprocal Rank Fusion: skorları değil SIRALARI birleştirir, bu yüzden
    BM25 ve kosinüs gibi farklı ölçekli skorları normalize etmeye gerek kalmaz."""
    fused: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, idx in enumerate(ranking):
            fused[idx] += 1.0 / (k + rank + 1)
    return fused


class Retriever:
    def __init__(self, use_reranker: bool = True, device: str | None = None):
        self.chunks: list[dict] = json.loads(Path(CHUNKS_PATH).read_text(encoding="utf-8"))
        self.embeddings: np.ndarray = np.load(EMBEDDINGS_PATH)
        self.info = json.loads(Path(INFO_PATH).read_text(encoding="utf-8"))
        self.bm25 = BM25([tokenize(f"{c['title']} {c['text']}") for c in self.chunks])

        import torch

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")

        from sentence_transformers import SentenceTransformer

        self.encoder = SentenceTransformer(MODEL_NAME, device=self.device)

        self.reranker = None
        if use_reranker:
            from sentence_transformers import CrossEncoder

            self.reranker = CrossEncoder(RERANKER_NAME, device=self.device, max_length=1024)

    def search(
        self,
        query: str,
        top_k: int = 6,
        candidates: int = 25,
        min_score: float = MIN_SCORE,
    ) -> list[dict]:
        """Aday havuzunu hibrit kur, reranker ile sırala, videoya göre tekilleştir.

        Aynı videonun birden fazla parçası listeye girebiliyordu; kullanıcıya
        bir video iki kez kaynak olarak gösterilmesin diye en iyi parçayı tutuyoruz.
        """
        query = (query or "").strip()
        if not query:
            return []

        q_emb = self.encoder.encode(
            [query], normalize_embeddings=True, convert_to_numpy=True
        ).astype(np.float32)[0]
        dense = self.embeddings @ q_emb  # normalize edildiği için kosinüs
        sparse = self.bm25.scores(query)

        pool = min(candidates, len(self.chunks))
        dense_rank = list(np.argsort(-dense)[:pool])
        sparse_rank = [int(i) for i in np.argsort(-sparse)[:pool] if sparse[i] > 0]

        fused = rrf([list(map(int, dense_rank)), sparse_rank])
        order = sorted(fused, key=lambda i: -fused[i])[:pool]

        if self.reranker is not None and order:
            pairs = [[query, f"{self.chunks[i]['title']}\n{self.chunks[i]['text']}"] for i in order]
            scores = self.reranker.predict(pairs)
            ranked = sorted(zip(order, scores), key=lambda p: -p[1])
            reranked = True
        else:
            ranked = sorted(((i, fused[i]) for i in order), key=lambda p: -p[1])
            reranked = False

        # Videoya göre tekilleştir: her videodan yalnızca en iyi parça kalır.
        best_per_video: dict[str, dict] = {}
        for i, score in ranked:
            c = self.chunks[i]
            if reranked and score < min_score:
                continue
            if c["video_id"] in best_per_video:
                continue
            best_per_video[c["video_id"]] = {
                **c,
                "score": float(score),
                "dense_score": float(dense[i]),
                "bm25_score": float(sparse[i]),
            }
            if len(best_per_video) >= top_k:
                break
        return list(best_per_video.values())
