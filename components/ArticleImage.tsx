"use client";

import StoryArt from "./StoryArt";
import { useState } from "react";
import type { Article } from "../lib/api";

const MEDIA_HOSTS = new Set(["arstechnica.com", "www.arstechnica.com", "cdn.arstechnica.net", "images.arstechnica.net", "openai.com", "www.openai.com", "images.openai.com", "cdn.openai.com", "images.ctfassets.net", "blog.google", "www.blog.google", "blog.google.com", "storage.googleapis.com", "lh3.googleusercontent.com", "www.gstatic.com", "techcrunch.com", "www.techcrunch.com", "theverge.com", "www.theverge.com", "platform.theverge.com", "cdn.vox-cdn.com", "wired.com", "www.wired.com", "media.wired.com", "apple.com", "www.apple.com", "images.apple.com", "anthropic.com", "www.anthropic.com", "cdn.sanity.io", "github.blog", "news.microsoft.com", "blogs.microsoft.com", "www.microsoft.com", "cdn-dynmedia-1.microsoft.com", "blogs.nvidia.com", "developer.nvidia.com", "nvidianews.nvidia.com", "images.nvidia.com"]);

function imageUrl(value: string | null | undefined) {
  if (!value) return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.username || url.password || url.port || !MEDIA_HOSTS.has(url.hostname)) return null;
    if (url.hostname === "storage.googleapis.com" && !url.pathname.startsWith("/gweb-uniblog-publish-prod/")) return null;
    return url.href;
  } catch { return null; }
}

/** Publisher-supplied media. No generic substitutes, proxy or referrer leakage. */
export default function ArticleImage({ article, priority = false, compact = false, className = "" }: {article: Article; priority?: boolean; compact?: boolean; className?: string}) {
  const url = imageUrl(article.image_url);
  let publisher = article.source;
  try { publisher = new URL(article.url).hostname.replace(/^www\./, ""); } catch { /* use source label */ }
  const fallback = ["deck-photo", "card-photo", "queue-photo", "reader-photo"].includes(className)
    ? <span className={`article-media ${className.replace("-photo", "-print")}`} aria-hidden="true"><StoryArt article={article} large={priority} /></span>
    : null;
  return url ? <PublisherPhoto fallback={fallback} key={url} url={url} source={publisher} priority={priority} compact={compact} className={className} /> : fallback;
}

function PublisherPhoto({url, source, priority, compact, className, fallback}: {fallback: React.ReactNode; url:string;source:string;priority:boolean;compact:boolean;className:string}) {
  const [failed, setFailed] = useState(false);
  if (failed) return fallback;
  return <figure className={`article-media ${className}`}>
    {/* Native image loading deliberately avoids turning the backend into an image proxy. */}
    {/* eslint-disable-next-line @next/next/no-img-element */}
    <img src={url} alt={compact ? "" : `Publisher image from ${source}`} loading={priority ? "eager" : "lazy"} fetchPriority={priority ? "high" : "auto"} decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />
    {!compact && <figcaption>Image via {source}</figcaption>}
  </figure>;
}
