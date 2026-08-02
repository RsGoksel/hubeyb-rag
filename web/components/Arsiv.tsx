"use client";

import { ustuneKaydir } from "@/lib/kaydir";
import type { CorpusVideo } from "@/lib/types";

/**
 * Arşiv — tüm videolar, yıla göre açılır bölümlerde.
 *
 * Başlıkların 133'te 102'si zaten bir SORU ("Göbeklitepe İslamı Çürütür Mü?").
 * Yani başlık listesi, hiçbir çıkarım yapılmadan, kanalın kendi SSS'i.
 * Bir başlığa tıklamak o soruyu arşive sorar.
 */
export function Arsiv({
  videos,
  onSor,
  mesgul,
}: {
  videos: CorpusVideo[];
  onSor: (soru: string) => void;
  mesgul: boolean;
}) {
  if (videos.length === 0) return null;

  const yillar = new Map<string, CorpusVideo[]>();
  for (const v of videos) {
    const yil = v.upload_date?.slice(0, 4) ?? "bilinmeyen";
    (yillar.get(yil) ?? yillar.set(yil, []).get(yil)!).push(v);
  }
  const sirali = [...yillar.entries()].sort((a, b) => b[0].localeCompare(a[0]));

  return (
    <section className="mt-16 border-t border-cizgi pt-8">
      <h2 className="koordinat text-sessiz">Arşiv · bir başlığa tıklayarak sor</h2>

      <div className="mt-4">
        {sirali.map(([yil, liste], i) => (
          <details key={yil} open={i === 0} className="group border-b border-cizgi">
            <summary className="flex cursor-pointer list-none items-baseline justify-between py-3.5 transition-colors hover:text-vurgu [&::-webkit-details-marker]:hidden">
              <span className="display text-[1.125rem] font-semibold">{yil}</span>
              <span className="koordinat text-sessiz">
                {liste.length} video
                <span className="ml-3 inline-block transition-transform group-open:rotate-90">
                  ›
                </span>
              </span>
            </summary>

            <ul className="pb-4">
              {liste.map((v) => (
                <li key={v.video_id}>
                  <button
                    type="button"
                    disabled={mesgul}
                    onClick={() => {
                      onSor(v.title);
                      ustuneKaydir();
                    }}
                    className="w-full cursor-pointer border-l-2 border-transparent py-1.5 pl-3 text-left text-[0.9375rem] leading-snug text-murekkep transition-colors hover:border-altin hover:text-vurgu disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {v.title}
                  </button>
                </li>
              ))}
            </ul>
          </details>
        ))}
      </div>
    </section>
  );
}
