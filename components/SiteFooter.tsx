import Link from "next/link";

export default function SiteFooter() {
  return <footer className="site-footer">
    <span>Briefings are written by AI from publishers’ reports. Check the original source.</span>
    <nav aria-label="Site information">
      <Link href="/privacy">Privacy</Link>
      <Link href="/terms">Terms</Link>
    </nav>
  </footer>;
}
