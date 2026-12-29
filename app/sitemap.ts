import type { MetadataRoute } from "next";
import { loadLatest } from "../lib/serverArticles";
import { siteOrigin, storyPath } from "../lib/site";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const origin = siteOrigin();
  if (!origin) return [];
  const stories = await loadLatest(200);
  return [
    { url: origin, changeFrequency: "hourly", priority: 1 },
    ...["/privacy", "/terms"].map(path => ({ url: origin + path })),
    ...stories.map(article => ({
      url: origin + storyPath(article.id),
      ...(article.published_at ? { lastModified: article.published_at } : {}),
    })),
  ];
}
