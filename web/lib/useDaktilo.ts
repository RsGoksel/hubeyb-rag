import { useEffect, useRef, useState } from "react";

const TABAN_HIZ = 55; // saniyede karakter
const YETISME_ORANI = 7; // birikme büyüdükçe hızlan, geride kalma

/**
 * Daktilo etkisi: gelen metni karakter karakter açığa çıkarır.
 *
 * Grok parçaları düzensiz aralıklarla ve topaklar hâlinde gönderiyor; doğrudan
 * basınca metin kesik kesik sıçrıyor. Burada gelen metni hedef olarak tutup
 * ekrana sabit hızda akıtıyoruz.
 *
 * Hız sabit değil: model bizden hızlı yazarsa birikmeyle orantılı olarak
 * hızlanır, böylece cevap bittikten çok sonra hâlâ yazıyor olmayız.
 *
 * Hareket azaltma tercihi varsa animasyon yok, metin doğrudan görünür.
 */
export function useDaktilo(hedef: string): { gosterilen: string; yaziyor: boolean } {
  const [gosterilen, setGosterilen] = useState("");
  const uzunluk = useRef(0);
  const sonKare = useRef(0);
  const rafId = useRef<number | null>(null);

  useEffect(() => {
    // Yeni soru: hedef kısaldıysa baştan başla.
    if (hedef.length < uzunluk.current) {
      uzunluk.current = 0;
      setGosterilen("");
    }

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      uzunluk.current = hedef.length;
      setGosterilen(hedef);
      return;
    }

    sonKare.current = 0;

    const adim = (simdi: number) => {
      if (!sonKare.current) sonKare.current = simdi;
      const gecen = (simdi - sonKare.current) / 1000;
      sonKare.current = simdi;

      const birikme = hedef.length - uzunluk.current;
      if (birikme <= 0) {
        rafId.current = null;
        return;
      }

      const hiz = TABAN_HIZ + birikme * YETISME_ORANI;
      uzunluk.current = Math.min(hedef.length, uzunluk.current + hiz * gecen);
      setGosterilen(hedef.slice(0, Math.floor(uzunluk.current)));
      rafId.current = requestAnimationFrame(adim);
    };

    rafId.current = requestAnimationFrame(adim);
    return () => {
      if (rafId.current !== null) cancelAnimationFrame(rafId.current);
    };
  }, [hedef]);

  return { gosterilen, yaziyor: gosterilen.length < hedef.length };
}
