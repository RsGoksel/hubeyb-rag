"use client";

import type { Source } from "@/lib/types";

/**
 * Cevap metnini paragraflara böler ve [1] [2] atıflarını tıklanabilir
 * işaretlere çevirir. Atıf işareti, kanalın kendi atıf sistemiyle aynı
 * tipografiyi kullanır — koordinat gibi okunur, süs gibi değil.
 */
export function Cevap({
  metin,
  kaynaklar,
  akiyor,
}: {
  metin: string;
  kaynaklar: Source[];
  akiyor: boolean;
}) {
  const paragraflar = metin.split(/\n{2,}/).filter((p) => p.trim());

  return (
    <div className="max-w-[62ch] text-[1.0625rem] leading-[1.75] text-murekkep">
      {paragraflar.map((p, pi) => {
        const sonParagraf = pi === paragraflar.length - 1;
        return (
          <p key={pi} className={`${pi > 0 ? "mt-4" : ""} ${akiyor && sonParagraf ? "imlec" : ""}`}>
            {satirParcala(p, kaynaklar)}
          </p>
        );
      })}
    </div>
  );
}

// Model markdown üretiyor (**kalın**) ve atıf veriyor ([1]). İkisini tek geçişte
// ayrıştırıyoruz; aksi halde yıldızlar metinde ham görünüyor.
const PARCA = /(\*\*[^*]+\*\*|\[\d+\])/g;

function satirParcala(metin: string, kaynaklar: Source[]) {
  return metin.split(PARCA).map((parca, i) => {
    const kalin = parca.match(/^\*\*([^*]+)\*\*$/);
    if (kalin) {
      return (
        <strong key={i} className="font-semibold">
          {kalin[1]}
        </strong>
      );
    }

    const atif = parca.match(/^\[(\d+)\]$/);
    if (!atif) return <span key={i}>{parca}</span>;

    const no = Number(atif[1]);
    const kaynak = kaynaklar[no - 1];
    if (!kaynak) return <span key={i}>{parca}</span>;

    return (
      <a
        key={i}
        href={`#kaynak-${no}`}
        title={kaynak.title}
        className="koordinat mx-0.5 rounded-xs bg-altin/15 px-1 py-0.5 align-baseline text-altin transition-colors hover:bg-altin hover:text-kagit"
      >
        {no}
      </a>
    );
  });
}
