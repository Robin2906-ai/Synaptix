import type { Metadata } from "next";
import PolicyPage from "../../components/PolicyPage";

export const metadata: Metadata = { title: "Terms — Synaptix", description: "What to expect from Synaptix, and how to use it fairly." };
export const dynamic = "force-dynamic";

export default function Terms() {
  return <PolicyPage title="Terms of use" updated="29 December 2026">
    <p>By using Synaptix, you agree to these terms.</p>

    <h2>AI can be wrong</h2>
    <p>AI writes the briefings and the assistant’s answers. They can contain mistakes, miss context or be out of date. Some briefings are based on a headline alone, and we label those when we know. Check the original source before you rely on anything here.</p>
    <p>Synaptix provides general information. It isn’t financial, legal, medical or security advice.</p>

    <h2>Publishers’ work</h2>
    <p>The original reports, headlines, photos and trademarks belong to their publishers. Synaptix links to each source and shows short excerpts only. It isn’t affiliated with or endorsed by the publishers or companies it covers.</p>

    <h2>Fair use of the service</h2>
    <ul>
      <li>Don’t try to get around usage limits, disrupt the service or access other people’s data.</li>
      <li>Don’t copy the service in bulk with automated tools.</li>
      <li>Don’t use the assistant to break the law or harm someone.</li>
    </ul>

    <h2>Availability</h2>
    <p>Synaptix is provided as it is. Features and limits can change, and the service may be unavailable at times. Nothing in these terms limits rights you have by law.</p>
  </PolicyPage>;
}
