import type { Metadata, Viewport } from "next";
import "./globals.css";
import "katex/dist/katex.min.css";
import "./editorial.css";
import "./spotlight.css";
import "./magazine.css";
import "./press.css";
import "./posters.css";
import "./frontpage.css";
import { SITE_DESCRIPTION, SITE_TITLE } from "../lib/site";
import BackForward from "../components/BackForward";
import { THEME_BOOTSTRAP } from "../lib/theme";

export const metadata: Metadata = {
  title: SITE_TITLE,
  description: SITE_DESCRIPTION,
  applicationName: "Synaptix",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#faf9f6" },
    { media: "(prefers-color-scheme: dark)", color: "#0b0b0c" },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_BOOTSTRAP }} /></head>
      <body><BackForward />{children}</body>
    </html>
  );
}
