import type { Metadata } from "next";
import PolicyPage from "../../components/PolicyPage";

export const metadata: Metadata = { title: "Privacy — Synaptix", description: "What Synaptix stores, and who processes your questions." };
// The contact address is read when the page is requested, not when the site is built.
export const dynamic = "force-dynamic";

export default function Privacy() {
  return <PolicyPage title="Privacy" updated="29 December 2026">
    <p>You can read Synaptix without an account. This page explains what stays in your browser, what reaches our server and what other companies receive.</p>

    <h2>Stored in your browser</h2>
    <ul>
      <li><strong>Conversations:</strong> your chats with the AI assistant, up to 50 questions in each. Every question and its answer is deleted after 24 hours. Anyone using the same browser profile can read them. You can delete a chat from the list at any time.</li>
      <li><strong>Saved stories and settings:</strong> the stories you bookmark, your theme, reading level, text size and animation preference. They stay until you clear this site’s data.</li>
      <li><strong>A usage cookie:</strong> on the free public service, the AI assistant sets a cookie that lasts up to 24 hours. It counts your questions against the free allowance and isn’t used for advertising or tracking.</li>
    </ul>

    <h2>On our server</h2>
    <ul>
      <li>We don’t save your questions, the answers or your searches.</li>
      <li>To apply usage limits, we store a scrambled form of the cookie or invitation and the time of each question. These records stop counting after 24 hours and are removed in routine cleanup.</li>
      <li>Your IP address is held briefly in memory to stop one visitor from overloading the service. We don’t write it to a log.</li>
    </ul>

    <h2>Sent to other companies</h2>
    <ul>
      <li><strong>OpenAI</strong> receives your question, recent messages from the conversation and any story text you ask about, so that it can write an answer.</li>
      <li><strong>Tavily</strong> receives search queries based on your question when web research is turned on.</li>
      <li><strong>Publishers</strong> receive a direct request from your browser, including your IP address, when a story shows their photo or you open their site.</li>
    </ul>
    <p>These companies keep data under their own policies. Don’t include personal, confidential or sensitive information in a question.</p>

    <h2>Read aloud</h2>
    <p>Read aloud uses a voice made by Synaptix’s own server or one installed on your device. The text isn’t sent to an outside speech service.</p>
  </PolicyPage>;
}
