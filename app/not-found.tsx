import Link from "next/link";

export default function NotFound() {
  return <main className="policy">
    <h1>Page not found</h1>
    <p>This story may have been removed, or the address may be incomplete.</p>
    <p><Link href="/">Go to today’s briefing</Link></p>
  </main>;
}
