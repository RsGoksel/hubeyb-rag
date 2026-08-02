import { streamGrokAnswer } from "@/lib/grok";
import { RetrievalDown, search } from "@/lib/retrieval";
import type { StreamEvent } from "@/lib/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const encoder = new TextEncoder();

function line(event: StreamEvent): Uint8Array {
  return encoder.encode(JSON.stringify(event) + "\n");
}

export async function POST(req: Request) {
  let question = "";
  try {
    question = String(((await req.json()) as { question?: unknown }).question ?? "").trim();
  } catch {
    return Response.json({ error: "Geçersiz istek gövdesi" }, { status: 400 });
  }

  if (!question) {
    return Response.json({ error: "Soru boş olamaz" }, { status: 400 });
  }
  if (question.length > 500) {
    return Response.json({ error: "Soru 500 karakteri aşamaz" }, { status: 400 });
  }

  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      try {
        const { results } = await search(question, 5);
        controller.enqueue(line({ type: "sources", sources: results }));

        // Getirim eşiği hiçbir şeyi geçirmediyse modeli hiç çağırmıyoruz:
        // bağlamsız bir LLM bu noktada uydurmaya en yatkın haldedir.
        if (results.length === 0) {
          controller.enqueue(
            line({
              type: "delta",
              text: "Bu soruya değinen bir kaynak bulunamadı. Soruyu başka türlü sormayı ya da daha genel tutmayı deneyebilirsin.",
            }),
          );
          controller.enqueue(line({ type: "done" }));
          return; // kapatmayı finally yapar — burada close() çağırmak çift
          // kapatma olur ve akışı TypeError ile kopartır
        }

        for await (const delta of streamGrokAnswer(question, results, req.signal)) {
          controller.enqueue(line({ type: "delta", text: delta }));
        }
        controller.enqueue(line({ type: "done" }));
      } catch (err) {
        const message =
          err instanceof RetrievalDown
            ? err.message
            : err instanceof Error
              ? err.message
              : "Beklenmeyen bir hata oluştu";
        controller.enqueue(line({ type: "error", message }));
      } finally {
        controller.close();
      }
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "application/x-ndjson; charset=utf-8",
      "Cache-Control": "no-store, no-transform",
    },
  });
}
