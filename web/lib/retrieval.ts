import type { CorpusVideo, Source } from "./types";

const BASE = process.env.RETRIEVAL_URL || "http://127.0.0.1:8008";

export class RetrievalDown extends Error {
  constructor() {
    super("Getirim servisine ulaşılamıyor. `python api/serve.py` çalışıyor mu?");
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new RetrievalDown();
  }
  if (!res.ok) throw new Error(`Getirim servisi ${res.status} döndü`);
  return res.json() as Promise<T>;
}

export function search(query: string, topK = 5) {
  return call<{ query: string; found: boolean; results: Source[] }>("/search", {
    method: "POST",
    body: JSON.stringify({ query, top_k: topK }),
  });
}

export function corpus() {
  return call<{ count: number; videos: CorpusVideo[] }>("/corpus");
}
