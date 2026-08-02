"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Arsiv } from "@/components/Arsiv";
import { Cevap } from "@/components/Cevap";
import { KaynakKarti } from "@/components/KaynakKarti";
import { KorpusSeridi } from "@/components/KorpusSeridi";
import { TemaDugmesi } from "@/components/TemaDugmesi";
import type { CorpusVideo, Source, StreamEvent } from "@/lib/types";
import { useDaktilo } from "@/lib/useDaktilo";

// Kanalda gerçekten cevabı olan sorular — arşivin neyi kapsadığını bir
// açıklama cümlesinden daha hızlı anlatıyorlar.
const ORNEK_SORULAR = [
  "Nisa 34 kadına şiddeti mi emrediyor?",
  "Göbeklitepe İslam'ı çürütür mü?",
  "Kutuplarda oruç nasıl tutulur?",
  "Kur'an yetmez diyenlere ne cevap veriliyor?",
];

type Durum = "bos" | "araniyor" | "yaziyor" | "bitti" | "hata";

export default function Home() {
  const [soru, setSoru] = useState("");
  const [durum, setDurum] = useState<Durum>("bos");
  const [cevap, setCevap] = useState("");
  const [kaynaklar, setKaynaklar] = useState<Source[]>([]);
  const [hata, setHata] = useState("");
  const [korpus, setKorpus] = useState<CorpusVideo[]>([]);
  const [korpusYukleniyor, setKorpusYukleniyor] = useState(true);
  const iptal = useRef<AbortController | null>(null);

  useEffect(() => {
    fetch("/api/corpus")
      .then((r) => r.json())
      .then((d: { videos?: CorpusVideo[] }) => setKorpus(d.videos ?? []))
      .catch(() => setKorpus([]))
      .finally(() => setKorpusYukleniyor(false));
  }, []);

  const sor = useCallback(async (metin: string) => {
    const q = metin.trim();
    if (!q) return;

    iptal.current?.abort();
    const ctrl = new AbortController();
    iptal.current = ctrl;

    setDurum("araniyor");
    setCevap("");
    setKaynaklar([]);
    setHata("");

    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
        signal: ctrl.signal,
      });
      if (!res.ok || !res.body) throw new Error(`Sunucu ${res.status} döndü`);

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let tampon = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        tampon += decoder.decode(value, { stream: true });

        const satirlar = tampon.split("\n");
        tampon = satirlar.pop() ?? "";

        for (const satir of satirlar) {
          if (!satir.trim()) continue;
          const olay = JSON.parse(satir) as StreamEvent;
          if (olay.type === "sources") {
            setKaynaklar(olay.sources);
            setDurum("yaziyor");
          } else if (olay.type === "delta") {
            setCevap((c) => c + olay.text);
          } else if (olay.type === "error") {
            setHata(olay.message);
            setDurum("hata");
          } else if (olay.type === "done") {
            setDurum("bitti");
          }
        }
      }
    } catch (err) {
      if ((err as Error).name === "AbortError") return;
      setHata((err as Error).message);
      setDurum("hata");
    }
  }, []);

  const mesgul = durum === "araniyor" || durum === "yaziyor";

  // Metin ekrana daktilo hızında akar; `cevap` ham gelen, `gosterilen` açığa
  // çıkmış olan. Kaynak kartları da açığa çıkan metne göre belirir.
  const { gosterilen, yaziyor } = useDaktilo(cevap);

  // Getirim 5 aday döndürebilir ama cevap hepsine atıf yapmayabilir. Yalnızca
  // metinde gerçekten [n] ile anılan kaynakları gösteriyoruz — kullanılmamış bir
  // videoyu "kaynak" diye listelemek yanıltıcı olur. Numaralar cevap metniyle
  // eşleşmesi için korunur (atıf [1] ve [3] ise kartlar da 1 ve 3 olarak kalır).
  const atifNolari = new Set(
    [...gosterilen.matchAll(/\[(\d+)\]/g)]
      .map((m) => Number(m[1]))
      .filter((n) => n >= 1 && n <= kaynaklar.length),
  );
  const gosterilecek = kaynaklar
    .map((kaynak, i) => ({ kaynak, no: i + 1 }))
    .filter(({ no }) => atifNolari.has(no));
  const aydinlanan = new Set(gosterilecek.map(({ kaynak }) => kaynak.video_id));

  return (
    <main className="mx-auto w-full max-w-5xl grow px-6 py-10 sm:px-8 sm:py-14">
      <header className="flex items-start justify-between gap-4">
        <h1
          className="display max-w-[14ch] text-[2.25rem] leading-[1.06] font-semibold sm:text-[3.25rem]"
          style={{ textWrap: "balance" }}
        >
          İslami Sorular ve Cevaplar
        </h1>
        <TemaDugmesi />
      </header>

      <p className="mt-5 max-w-[52ch] text-[1.0625rem] leading-relaxed text-sessiz">
        Sorunu yaz; cevabı, dayandığı kaynaklarla birlikte gelsin. Karşılığı bulunamayan
        soruya cevap üretilmez.
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sor(soru);
        }}
        className="mt-8"
      >
        <div className="flex items-stretch gap-2 border-b-2 border-murekkep pb-2 focus-within:border-vurgu">
          <input
            value={soru}
            onChange={(e) => setSoru(e.target.value)}
            placeholder="Örnek: Ay ikiye bölündü mü?"
            maxLength={500}
            aria-label="Sorun"
            className="min-w-0 grow bg-transparent py-2 text-[1.125rem] outline-none placeholder:text-sessiz/70"
          />
          <button
            type="submit"
            disabled={mesgul || !soru.trim()}
            className="shrink-0 cursor-pointer rounded-xs bg-murekkep px-5 py-2 text-[0.9375rem] font-medium text-kagit transition-colors hover:bg-vurgu disabled:cursor-not-allowed disabled:opacity-35"
          >
            {mesgul ? "Aranıyor…" : "Sor"}
          </button>
        </div>

        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5">
          {ORNEK_SORULAR.map((ornek) => (
            <button
              key={ornek}
              type="button"
              onClick={() => {
                setSoru(ornek);
                sor(ornek);
              }}
              disabled={mesgul}
              className="cursor-pointer text-[0.8125rem] text-sessiz underline decoration-cizgi underline-offset-4 transition-colors hover:text-vurgu hover:decoration-vurgu disabled:cursor-not-allowed disabled:opacity-40"
            >
              {ornek}
            </button>
          ))}
        </div>
      </form>

      {/* İmza öğesi */}
      <div className="mt-10">
        <KorpusSeridi
          videos={korpus}
          aydinlanan={aydinlanan}
          yukleniyor={korpusYukleniyor}
        />
      </div>

      {durum === "hata" && (
        <div className="mt-10 border-l-2 border-altin bg-kagit-2 px-4 py-3">
          <p className="koordinat text-altin">Bir sorun çıktı</p>
          <p className="mt-1 text-[0.9375rem] text-murekkep">{hata}</p>
        </div>
      )}

      {(cevap || durum === "araniyor") && (
        <section className="mt-12 border-t border-cizgi pt-8">
          <h2 className="display text-[1.75rem] leading-tight font-semibold sm:text-[2rem]">
            Cevap
          </h2>
          <div className="mt-5">
            {durum === "araniyor" && !gosterilen ? (
              <p className="imlec text-[1.25rem] text-sessiz">Arşiv taranıyor</p>
            ) : (
              <Cevap
                metin={gosterilen}
                kaynaklar={kaynaklar}
                akiyor={durum === "yaziyor" || yaziyor}
              />
            )}
          </div>
        </section>
      )}

      {gosterilecek.length > 0 && (
        <section className="mt-12 border-t border-cizgi pt-8">
          <h2 className="koordinat text-sessiz">Kaynaklar · şeritte altınla işaretli</h2>
          <div className="mt-5 flex gap-5 overflow-x-auto pb-3">
            {gosterilecek.map(({ kaynak, no }) => (
              <div key={kaynak.chunk_id} id={`kaynak-${no}`} className="scroll-mt-8">
                <KaynakKarti kaynak={kaynak} sira={no} />
              </div>
            ))}
          </div>
        </section>
      )}

      <Arsiv
        videos={korpus}
        mesgul={mesgul}
        onSor={(baslik) => {
          setSoru(baslik);
          sor(baslik);
        }}
      />

      <div className="mt-16" />
    </main>
  );
}
