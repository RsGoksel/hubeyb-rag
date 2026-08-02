"""LLM sağlayıcı katmanı — xAI Grok ve Groq için tek arayüz.

İkisi de OpenAI uyumlu /chat/completions sunduğu için tek istemci yeter;
fark yalnızca uç nokta, anahtar ve model adında.

Yeni sağlayıcı eklemek: PROVIDERS sözlüğüne bir satır.
"""
from __future__ import annotations

import json
import os
import re
import time

import requests

from common import PROJECT_ROOT

PROVIDERS = {
    "xai": {
        "url": "https://api.x.ai/v1/chat/completions",
        "key_env": "XAI_API_KEY",
        "model_env": "XAI_MODEL",
        "default_model": "grok-4.5",
    },
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key_env": "GROQ_API_KEY",
        "model_env": "GROQ_MODEL",
        "default_model": "llama-3.3-70b-versatile",
    },
}

_RETRYABLE = {408, 429, 500, 502, 503, 504}
# ```json ... ``` çitleri; bazı modeller JSON'u kod bloğuna sarar
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def load_env() -> dict[str, str]:
    """.env dosyasını okur (python-dotenv'e bağımlı olmadan)."""
    env: dict[str, str] = {}
    path = PROJECT_ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip("\"'")
    # Gerçek ortam değişkenleri .env'i ezer
    for k in list(env) + ["XAI_API_KEY", "GROQ_API_KEY", "LLM_PROVIDER"]:
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, provider: str | None = None, model: str | None = None):
        env = load_env()
        self.provider = provider or env.get("LLM_PROVIDER", "xai")
        if self.provider not in PROVIDERS:
            raise LLMError(f"bilinmeyen sağlayıcı: {self.provider} (seçenekler: {', '.join(PROVIDERS)})")
        cfg = PROVIDERS[self.provider]
        self.url = cfg["url"]
        self.model = model or env.get(cfg["model_env"]) or cfg["default_model"]
        self.key = env.get(cfg["key_env"])
        if not self.key:
            raise LLMError(f"{cfg['key_env']} bulunamadı — .env dosyasını kontrol et")
        self.session = requests.Session()

    def complete(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float = 0.0,
        max_tokens: int = 1500,
        max_retries: int = 4,
        timeout: int = 120,
    ) -> str:
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}
        ]
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        delay = 2.0
        last: Exception | None = None
        for attempt in range(max_retries):
            try:
                r = self.session.post(
                    self.url,
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=timeout,
                )
                if r.status_code in _RETRYABLE:
                    # Sunucu Retry-After verdiyse ona uy
                    wait = float(r.headers.get("Retry-After") or delay)
                    if attempt < max_retries - 1:
                        time.sleep(wait)
                        delay *= 2
                        continue
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
            except requests.RequestException as exc:
                last = exc
                if attempt < max_retries - 1:
                    time.sleep(delay)
                    delay *= 2
        raise LLMError(f"{self.provider} isteği {max_retries} denemede başarısız: {last}")

    def complete_json(self, prompt: str, system: str | None = None, **kw) -> dict:
        """JSON bekler; kod bloğu çitlerini temizler."""
        raw = self.complete(prompt, system=system, **kw)
        text = raw.strip()
        fence = _FENCE.match(text)
        if fence:
            text = fence.group(1)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            # Bazen model JSON'un etrafına açıklama yazar; ilk { ... } bloğunu dene
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end > start:
                try:
                    return json.loads(text[start : end + 1])
                except json.JSONDecodeError:
                    pass
            raise LLMError(f"JSON ayrıştırılamadı: {exc}\nYanıt: {raw[:400]}") from exc


if __name__ == "__main__":
    # Hızlı bağlantı kontrolü: python ingest/llm.py
    for name in PROVIDERS:
        try:
            c = LLMClient(provider=name)
            out = c.complete("Sadece 'tamam' yaz.", max_tokens=10)
            print(f"{name:6s} ({c.model}): CALISIYOR -> {out.strip()[:40]}")
        except Exception as e:
            print(f"{name:6s}: HATA -> {e}")
