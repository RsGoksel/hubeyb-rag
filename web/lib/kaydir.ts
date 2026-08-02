/**
 * Sayfanın en üstüne yumuşak kaydırma.
 *
 * Tarayıcının yerleşik `behavior: "smooth"` eğrisi kısa ve sert biter. Burada
 * yumuşak çıkışlı (ease-out) bir eğri kullanıyoruz: hareket hızlı başlıyor,
 * sona doğru süzülerek duruyor.
 *
 * Kullanıcı hareketi azaltmayı tercih ettiyse animasyon yok, anında atlar.
 */
export function ustuneKaydir(sure = 700): void {
  const baslangic = window.scrollY;
  if (baslangic === 0) return;

  const azalt = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (azalt) {
    window.scrollTo(0, 0);
    return;
  }

  const t0 = performance.now();
  let iptal = false;

  // Kullanıcı arada tekerleğe/parmağına dokunursa animasyonu bırak — kendi
  // kaydırmasıyla yarışmak sinir bozucu olur.
  const birak = () => {
    iptal = true;
  };
  window.addEventListener("wheel", birak, { passive: true, once: true });
  window.addEventListener("touchstart", birak, { passive: true, once: true });

  function adim(simdi: number) {
    if (iptal) return temizle();
    const ilerleme = Math.min((simdi - t0) / sure, 1);
    // easeOutCubic
    const egri = 1 - Math.pow(1 - ilerleme, 3);
    window.scrollTo(0, baslangic * (1 - egri));
    if (ilerleme < 1) {
      requestAnimationFrame(adim);
    } else {
      temizle();
    }
  }

  function temizle() {
    window.removeEventListener("wheel", birak);
    window.removeEventListener("touchstart", birak);
  }

  requestAnimationFrame(adim);
}
