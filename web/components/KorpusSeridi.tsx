"use client";

import type { CorpusVideo } from "@/lib/types";

type Props = {
  videos: CorpusVideo[];
  /** Cevapta kaynak olarak kullanılan video id'leri — bunlar altınla yanar. */
  aydinlanan: Set<string>;
  yukleniyor: boolean;
};

/**
 * Korpus şeridi — arşivin tamamı, her video bir dikey çizgi.
 *
 * Çizgi yüksekliği videonun SÜRESİNİ gösterir; sıralama kronolojiktir. Bir soru
 * sorulduğunda cevaba kaynak olan çizgiler altınla yanar. Amaç dekorasyon değil:
 * kullanıcı hem arşivin tamamını hem de cevabın tam olarak nereden geldiğini
 * tek bakışta görür. Dini içerikte "bu cevap nereden çıktı" sorusunun görünür
 * cevabı olması, sistemin en önemli dürüstlük sinyali.
 */
export function KorpusSeridi({ videos, aydinlanan, yukleniyor }: Props) {
  if (yukleniyor) {
    return <div className="h-16 animate-pulse rounded-sm bg-kagit-2" aria-hidden />;
  }
  if (videos.length === 0) return null;

  const enUzun = Math.max(...videos.map((v) => v.duration ?? 60), 1);

  return (
    <section aria-label="Arşivdeki videolar" className="select-none">
      <div className="flex items-end gap-[2px] h-16" role="list">
        {videos.map((v) => {
          const yanik = aydinlanan.has(v.video_id);
          const oran = (v.duration ?? 60) / enUzun;
          const yukseklik = 28 + oran * 72; // %28–%100 arası
          return (
            <a
              key={v.video_id}
              href={v.shorts_url ?? "#"}
              target="_blank"
              rel="noreferrer"
              role="listitem"
              title={`${v.title} · ${v.duration ?? "?"} sn`}
              aria-label={`${v.title}${yanik ? " — bu cevapta kaynak olarak kullanıldı" : ""}`}
              className="group relative block flex-1 min-w-[2px] origin-bottom transition-[background-color,transform] duration-500"
              style={{
                height: `${yukseklik}%`,
                backgroundColor: yanik ? "var(--altin)" : "var(--cizgi)",
                transform: yanik ? "scaleY(1.12)" : undefined,
              }}
            >
              <span className="sr-only">{v.title}</span>
            </a>
          );
        })}
      </div>

      <div className="mt-2 flex items-baseline justify-between koordinat text-sessiz">
        <span>{videos[0]?.upload_date?.slice(0, 4) ?? ""}</span>
        <span className="text-murekkep">
          {aydinlanan.size > 0
            ? `${aydinlanan.size} kaynak kullanıldı`
            : `${videos.length} video · çubuk yüksekliği süre`}
        </span>
        <span>{videos.at(-1)?.upload_date?.slice(0, 4) ?? ""}</span>
      </div>
    </section>
  );
}
