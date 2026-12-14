import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Synaptix — Intelligence. Connected.",
  description: "AI-powered technology intelligence platform.",
  applicationName: "Synaptix",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
