import type { Metadata } from "next";
import SynaptixApp from "../components/SynaptixApp";
import { SITE_DESCRIPTION, SITE_TITLE, siteOrigin } from "../lib/site";

// The public address is known when the site runs, not when it is built.
export const dynamic = "force-dynamic";

export function generateMetadata(): Metadata {
  const origin = siteOrigin();
  return {
    ...(origin ? { metadataBase: new URL(origin), alternates: { canonical: "/" } } : {}),
    openGraph: { type: "website", siteName: "Synaptix", title: SITE_TITLE, description: SITE_DESCRIPTION,
      ...(origin ? { url: "/" } : {}) },
  };
}

export default function Home() {
  return <SynaptixApp />;
}
