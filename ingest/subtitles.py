"""WebVTT / SRT ayrıştırma. Harici bağımlılık kullanmaz."""
from __future__ import annotations

import re

# 00:01:02.500  ya da  01:02,500  (saat kısmı opsiyonel)
_TS = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")
_CUE = re.compile(r"(.+?)\s*-->\s*(\S+)")
_TAG = re.compile(r"<[^>]+>")


def parse_timestamp(raw: str) -> float | None:
    """'00:01:02.500' -> 62.5 saniye."""
    m = _TS.search(raw)
    if not m:
        return None
    hours, minutes, seconds, frac = m.groups()
    return (
        int(hours or 0) * 3600
        + int(minutes) * 60
        + int(seconds)
        + int(frac.ljust(3, "0")) / 1000
    )


def _overlap_words(prev: str, new: str) -> int:
    """prev'in sonu ile new'in başı kaç kelime örtüşüyor (en uzun eşleşme)."""
    a, b = prev.split(), new.split()
    for k in range(min(len(a), len(b)), 0, -1):
        if a[-k:] == b[:k]:
            return k
    return 0


def parse_cues(text: str) -> list[dict]:
    """VTT ya da SRT metnini [{start, end, text}] listesine çevirir.

    Aynı biçim ikisi için de çalışır: zaman satırını bulur, ardından gelen
    metin satırlarını sonraki boş satıra kadar toplar.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cues: list[dict] = []
    i = 0
    while i < len(lines):
        cue = _CUE.match(lines[i].strip())
        if not cue:
            i += 1
            continue
        start = parse_timestamp(cue.group(1))
        end = parse_timestamp(cue.group(2))
        i += 1
        body: list[str] = []
        while i < len(lines) and lines[i].strip():
            body.append(lines[i])
            i += 1
        content = _TAG.sub("", " ".join(body))
        content = re.sub(r"\s+", " ", content).strip()
        if content and start is not None:
            # YouTube'un kayan (rolling) altyazısında ardışık cue'lar örtüşür:
            # "...ayetini konuşacağız" -> "konuşacağız ayrıca...". Örtüşen kısmı
            # tekrar yazmayıp yalnızca yeni kelimeleri ekliyoruz.
            if cues:
                prev = cues[-1]
                k = _overlap_words(prev["text"], content)
                if k:
                    rest = content.split()[k:]
                    if rest:
                        prev["text"] = prev["text"] + " " + " ".join(rest)
                    prev["end"] = end
                    continue
            cues.append({"start": start, "end": end, "text": content})
    return cues


def cues_to_plain_text(cues: list[dict]) -> str:
    return " ".join(c["text"] for c in cues).strip()
