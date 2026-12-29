import type { Metadata } from "next";
import "./globals.css";
import "katex/dist/katex.min.css";
import "./editorial.css";
import "./spotlight.css";
import "./magazine.css";
import "./press.css";
import { SITE_TITLE } from "../lib/site";
import { THEME_BOOTSTRAP } from "../lib/theme";

export const metadata: Metadata = {
  title: SITE_TITLE,
  description: "AI-powered technology intelligence platform.",
  applicationName: "Synaptix",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_BOOTSTRAP }} /></head>
      <body>{children}</body>
    </html>
  );
}
