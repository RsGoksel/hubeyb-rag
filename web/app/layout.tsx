import type { Metadata } from "next";
import { Fraunces, IBM_Plex_Mono, Instrument_Sans } from "next/font/google";
import "./globals.css";

// Fraunces: SOFT/WONK eksenleriyle karakterli bir serif — varsayılan
// "editorial serif" görünümünden uzaklaşmak için değişken eksenleri açık.
const fraunces = Fraunces({
  variable: "--font-fraunces",
  subsets: ["latin", "latin-ext"],
  axes: ["SOFT", "WONK", "opsz"],
  display: "swap",
});

const instrument = Instrument_Sans({
  variable: "--font-instrument",
  subsets: ["latin", "latin-ext"],
  display: "swap",
});

// Ayet koordinatları ve sayısal veri için. Türkçe kapsaması tam.
const plexMono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "İslami Sorular ve Cevaplar",
  description:
    "Sorunu yaz, cevabı dayandığı kaynaklarla birlikte gör.",
};

// Sayfa boyanmadan önce temayı yerleştirir; aksi halde koyu temada bir kare
// beyaz parlama olur. Kayıtlı tercih yoksa sistem tercihine bırakılır.
const TEMA_SCRIPT = `(function(){try{var t=localStorage.getItem("tema");if(t==="dark"||t==="light"){document.documentElement.setAttribute("data-theme",t)}}catch(e){}})();`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="tr"
      className={`${fraunces.variable} ${instrument.variable} ${plexMono.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: TEMA_SCRIPT }} />
      </head>
      {/* suppressHydrationWarning: bazı tarayıcı eklentileri <body>'ye kendi
          özniteliklerini enjekte ediyor ve React bunu uyuşmazlık sanıyor. */}
      <body className="min-h-full flex flex-col" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
