import type { Metadata } from "next";
import { notFound } from "next/navigation";
import SynaptixApp from "../../../components/SynaptixApp";
import { sampleMode } from "../../../lib/edition";
import { loadStory } from "../../../lib/serverArticles";
import { siteOrigin, storyIdFrom, storyPath } from "../../../lib/site";

type Props = { params: Promise<{ id: string }> };

async function story({ params }: Props) {
  const id = storyIdFrom(`/story/${(await params).id}`);
  if (id === null) return "missing";
  // Sample stories exist only in the browser, which loads them from the address.
  return sampleMode ? null : loadStory(id);
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  const article = await story(props);
  if (!article || article === "missing") return {};
  const title = `${article.title} — Synaptix`;
  const description = (article.ai_summary ?? article.beginner_explanation ?? "").slice(0, 200) || undefined;
  const origin = siteOrigin();
  return {
    title, description,
    ...(origin ? { metadataBase: new URL(origin), alternates: { canonical: storyPath(article.id) } } : {}),
    openGraph: { type: "article", siteName: "Synaptix", title: article.title, description,
      ...(origin ? { url: storyPath(article.id) } : {}),
      // Replacing openGraph drops the shared picture, so name it again.
      ...(origin ? { images: [{ url: "/opengraph-image.jpg", width: 1200, height: 630, alt: "Synaptix Daily Briefing" }] } : {}),
      ...(article.published_at ? { publishedTime: article.published_at } : {}) },
    twitter: { card: "summary_large_image", title: article.title, description },
  };
}

export default async function StoryPage(props: Props) {
  const article = await story(props);
  if (article === "missing") notFound();
  // When the news service is unreachable the browser tries again itself.
  return <SynaptixApp initialArticle={article} />;
}
