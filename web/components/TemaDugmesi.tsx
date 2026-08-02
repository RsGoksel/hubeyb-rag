"use client";

/**
 * Açık/koyu tema anahtarı.
 *
 * İkon seçimi tamamen CSS ile yapılır (bkz. globals.css, .tema-gunes/.tema-hilal):
 * böylece düğme sunucu HTML'inde de yer alır, JavaScript yüklenmeden doğru ikonu
 * gösterir ve hidrasyon uyuşmazlığı oluşmaz.
 */
export function TemaDugmesi() {
  function degistir() {
    const kok = document.documentElement;
    const mevcut =
      kok.getAttribute("data-theme") ??
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const yeni = mevcut === "dark" ? "light" : "dark";
    kok.setAttribute("data-theme", yeni);
    try {
      localStorage.setItem("tema", yeni);
    } catch {
      // Gizli sekmede localStorage kapalı olabilir; tema bu oturumda yine çalışır.
    }
  }

  return (
    <button
      type="button"
      onClick={degistir}
      aria-label="Temayı değiştir"
      title="Temayı değiştir"
      className="flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-xs border border-cizgi text-sessiz transition-colors hover:border-vurgu hover:text-vurgu"
    >
      <svg
        className="tema-gunes"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <circle cx="12" cy="12" r="4.2" />
        <path d="M12 2.4v2.2M12 19.4v2.2M4.2 12H2M22 12h-2.2M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6M18.4 5.6l-1.6 1.6M7.2 16.8l-1.6 1.6" />
      </svg>
      <svg
        className="tema-hilal"
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M20.5 14.2A8.6 8.6 0 1 1 10.3 3.6a6.9 6.9 0 0 0 10.2 10.6z" />
      </svg>
    </button>
  );
}
