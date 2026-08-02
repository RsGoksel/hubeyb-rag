"use client";

import { useState } from "react";
import type { Source } from "@/lib/types";

function zaman(sn: number): string {
  const d = Math.floor(sn / 60);
  const s = Math.floor(sn % 60);
  return `${d}:${String(s).padStart(2, "0")}`;
}

function tarih(ymd: string | null): string {
  if (!ymd || ymd.length !== 8) return "";
  return `${ymd.slice(6, 8)}.${ymd.slice(4, 6)}.${ymd.slice(0, 4)}`;
}

/**
 * Kaynak kartı — 9:16 dikey, çünkü kaynağın kendisi dikey bir short.
 * Yatay kart kullanmak içeriğin biçimini gizlerdi.
 */
export function KaynakKarti({ kaynak, sira }: { kaynak: Source; sira: number }) {
  const [oynat, setOynat] = useState(false);
  const basla = Math.floor(kaynak.start);

  return (
    <article className="flex w-[190px] shrink-0 flex-col">
      <div className="relative aspect-9/16 overflow-hidden rounded-sm bg-kagit-3">
        {oynat ? (
          <iframe
            className="h-full w-full"
            src={`https://www.youtube.com/embed/${kaynak.video_id}?start=${basla}&autoplay=1`}
            title={kaynak.title}
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        ) : (
          <button
            type="button"
            onClick={() => setOynat(true)}
            className="group relative h-full w-full cursor-pointer"
            aria-label={`${kaynak.title} videosunu ${zaman(kaynak.start)} saniyesinden oynat`}
          >
            {kaynak.thumbnail && (
              // Kapak YouTube'dan geliyor; next/image için uzak alan tanımlamaya
              // değmeyecek kadar basit bir kullanım.
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={kaynak.thumbnail}
                alt=""
                className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
              />
            )}
            <span className="absolute inset-0 bg-murekkep/25 transition-colors group-hover:bg-murekkep/10" />
            <span className="absolute left-2 top-2 koordinat rounded-xs bg-altin px-1.5 py-0.5 text-kagit">
              {sira}
            </span>
            <span className="absolute bottom-2 left-2 koordinat rounded-xs bg-murekkep/75 px-1.5 py-0.5 text-kagit">
              ▶ {zaman(kaynak.start)}
            </span>
          </button>
        )}
      </div>

      <h3 className="mt-2.5 text-[0.8125rem] leading-snug font-medium text-murekkep line-clamp-3">
        {kaynak.title}
      </h3>

      <div className="mt-1.5 flex items-center gap-2 koordinat text-sessiz">
        <span>{tarih(kaynak.upload_date)}</span>
        {kaynak.part_count > 1 && (
          <span className="text-vurgu">
            bölüm {kaynak.part + 1}/{kaynak.part_count}
          </span>
        )}
      </div>
    </article>
  );
}
