import { RetrievalDown, corpus } from "@/lib/retrieval";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    return Response.json(await corpus());
  } catch (err) {
    const down = err instanceof RetrievalDown;
    return Response.json(
      { error: down ? err.message : "Korpus yüklenemedi", count: 0, videos: [] },
      { status: down ? 503 : 500 },
    );
  }
}
