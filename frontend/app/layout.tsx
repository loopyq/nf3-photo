import type { Metadata, Viewport } from "next";
import { Golos_Text, IBM_Plex_Mono, PT_Sans_Narrow } from "next/font/google";
import { PwaRegister } from "@/components/PwaRegister";
import "./globals.css";

// Big Shoulders/Work Sans пришлось заменить — не поддерживают кириллицу вовсе
// (проверено по node_modules/next .../google/font-data.json), а UI почти целиком
// на русском. PT Sans Narrow — сжатый, "билетный" по духу, полная кириллица от
// Paratype. Golos Text — читаемый гротеск, тоже с кириллицей с рождения.
const ptSansNarrow = PT_Sans_Narrow({
  variable: "--font-big-shoulders",
  subsets: ["latin", "cyrillic"],
  weight: ["400", "700"],
  display: "swap",
});

const golosText = Golos_Text({
  variable: "--font-work-sans",
  subsets: ["latin", "cyrillic"],
  weight: ["400", "500", "600"],
  display: "swap",
});

const plexMono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin", "cyrillic"],
  weight: ["400", "500"],
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "NF3 Лента",
    template: "%s — NF3 Лента",
  },
  description: "Общая лента фото и видео с вашего мероприятия — гости добавляют кадры по ссылке или QR, без регистрации.",
  manifest: "/manifest.webmanifest",

};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#faf8f4" },
    { media: "(prefers-color-scheme: dark)", color: "#1c1b17" },
  ],
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru" className={`${ptSansNarrow.variable} ${golosText.variable} ${plexMono.variable}`}>
      <body className="antialiased">
        {children}
        <PwaRegister />
      </body>
    </html>
  );
}
