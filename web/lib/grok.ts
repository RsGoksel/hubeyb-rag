import type { Source } from "./types";

const XAI_URL = "https://api.x.ai/v1/chat/completions";

/**
 * Cevap disiplini. Dini içerikte en büyük risk uydurma cevaptır; bu yüzden
 * model yalnızca verilen transkriptlere dayanır, fetva vermez ve kaynakta
 * olmayanı "bilmiyorum" diye söyler.
 */
const SYSTEM_PROMPT = `Sen İslami sorulara cevap veren bir asistansın. Cevaplarını yalnızca sana
verilen kaynak alıntılarına dayandırırsın.

KURALLAR:
1. YALNIZCA sana verilen alıntılara dayan. Kendi bilgini, yorumunu veya başka kaynakları
   KULLANMA. Alıntılarda olmayan bir bilgiyi ekleme.
2. Her iddianın sonuna kaynak numarasını [1], [2] biçiminde ekle. Kaynaksız cümle kurma.
3. DOĞRUDAN cevap ver. "Hubeyb'e göre", "videoda anlatıldığına göre", "kanalda deniyor ki"
   gibi aktarım ifadeleri KULLANMA. Soruyu doğrudan cevapla; kaynağı numara ile göster.
4. Alıntılar soruyu cevaplamaya yetmiyorsa bunu açıkça söyle:
   "Bu soruya değinen bir kaynak bulunamadı." Uydurma, tahmin etme, boşluk doldurma.
5. Türkçe yaz. Sade, açık, kısa cümleler. 2-4 paragraf yeterli.
6. Ayet atıflarını metinde geçtiği gibi ver (örnek: Nisa 34, Bakara 256).
7. ARAPÇA TERİMLERİ MUTLAKA YAZ. Kaynakta bir ayetin Arapça kelimesi geçiyorsa
   (darabe, kavvam, humur, nuşuz, tav'an gibi) o kelimeyi cevabında MUTLAKA adıyla an.
   "Bu fiil çok anlamlıdır" deyip kelimeyi atlamak YETERSİZ; hangi kelimeden söz
   ettiğini açıkça söyle: "ayetteki darabe fiili...", "kavvam kelimesi...".
   Kelimenin Arapça harfli yazımı kaynakta geçiyorsa onu da parantez içinde ver.
   Kelimenin ANLAMI ve hakkındaki iddia yalnızca kaynaktan gelmelidir.
8. Kapsam dışı bir şey sorulursa (hava durumu, kod yazma vb.) kibarca yalnızca İslami
   sorulara cevap verdiğini söyle.`;

function buildUserPrompt(question: string, sources: Source[]): string {
  const blocks = sources
    .map((s, i) => {
      const stamp = `${Math.floor(s.start / 60)}:${String(Math.floor(s.start % 60)).padStart(2, "0")}`;
      return `[${i + 1}] "${s.title}" (${stamp} itibarıyla)\n${s.text}`;
    })
    .join("\n\n---\n\n");

  return `SORU: ${question}\n\nKANALDAN İLGİLİ TRANSKRİPT ALINTILARI:\n\n${blocks}\n\nYukarıdaki alıntılara dayanarak soruyu cevapla. Kaynak numaralarını [1], [2] biçiminde kullan.`;
}

/** Grok'tan akan cevap parçalarını (delta) üretir. */
export async function* streamGrokAnswer(
  question: string,
  sources: Source[],
  signal?: AbortSignal,
): AsyncGenerator<string> {
  const apiKey = process.env.XAI_API_KEY;
  if (!apiKey) throw new Error("XAI_API_KEY tanımlı değil — web/.env.local dosyasını kontrol et.");

  let res: Response;
  try {
    res = await fetch(XAI_URL, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: process.env.XAI_MODEL || "grok-4.5",
        messages: [
          { role: "system", content: SYSTEM_PROMPT },
          { role: "user", content: buildUserPrompt(question, sources) },
        ],
        temperature: 0.2,
        max_tokens: 1200,
        stream: true,
      }),
      signal,
    });
  } catch (err) {
    // undici'nin "fetch failed" mesajı tek başına hiçbir şey anlatmıyor;
    // asıl sebep cause zincirinde duruyor.
    const cause = (err as { cause?: { message?: string; code?: string } }).cause;
    const detay = cause?.message ?? cause?.code ?? (err as Error).message;
    throw new Error(`Grok'a bağlanılamadı: ${detay}`);
  }

  if (!res.ok || !res.body) {
    const detail = await res.text().catch(() => "");
    throw new Error(`Grok isteği başarısız (${res.status}). ${detail.slice(0, 300)}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // SSE: satırlar "data: {...}" biçiminde, olaylar boş satırla ayrılır.
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data:")) continue;
      const payload = trimmed.slice(5).trim();
      if (payload === "[DONE]") return;
      try {
        // grok-4.5 bir akıl yürütme modeli: önce delta.reasoning_content,
        // sonra delta.content gönderiyor. Kullanıcıya yalnızca content gider;
        // akıl yürütme metni cevabın parçası değil.
        const delta = JSON.parse(payload)?.choices?.[0]?.delta?.content;
        if (delta) yield delta as string;
      } catch {
        // Yarım kalmış JSON parçası — bir sonraki okumada tamamlanacak.
      }
    }
  }
}
