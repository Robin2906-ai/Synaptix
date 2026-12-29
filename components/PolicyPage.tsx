import Link from "next/link";
import type { ReactNode } from "react";

export default function PolicyPage({ title, updated, children }: { title: string; updated: string; children: ReactNode }) {
  const contact = process.env.SYNAPTIX_CONTACT_EMAIL?.trim();
  return <main className="policy">
    <Link href="/">← Synaptix</Link>
    <h1>{title}</h1>
    <p className="muted">Last updated {updated}</p>
    {children}
    {contact && <><h2>Contact</h2><p>Write to <a href={`mailto:${contact}`}>{contact}</a>.</p></>}
  </main>;
}
