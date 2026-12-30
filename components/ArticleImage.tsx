"use client";

import StoryArt from "./StoryArt";
import { useState } from "react";
import type { Article } from "../lib/api";

// The same hosts as MEDIA_HOSTS in backend/article_images.py. A backend test compares them.
const MEDIA_HOSTS = new Set(["anthropic.com", "apple.com", "arstechnica.com", "assets.newatlas.com", "aws.amazon.com", "blog.cloudflare.com", "blog.github.com", "blog.google", "blog.google.com", "blogger.googleusercontent.com", "blogs.microsoft.com", "blogs.nvidia.com", "cdn-dynmedia-1.microsoft.com", "cdn-uploads.huggingface.co", "cdn.arstechnica.net", "cdn.mos.cms.futurecdn.net", "cdn.openai.com", "cdn.sanity.io", "cdn.stackoverflow.co", "cdn.vox-cdn.com", "cleantechnica.com", "d2908q01vomqb2.cloudfront.net", "deepmind.google", "developer.nvidia.com", "engineering.fb.com", "github.blog", "huggingface.co", "images.apple.com", "images.arstechnica.net", "images.ctfassets.net", "images.macrumors.com", "images.nvidia.com", "images.openai.com", "krebsonsecurity.com", "lh3.googleusercontent.com", "media.wired.com", "newatlas.com", "news.microsoft.com", "news.mit.edu", "nvidianews.nvidia.com", "openai.com", "platform.theverge.com", "res.infoq.com", "research.google", "science.nasa.gov", "semiengineering.com", "spectrum.ieee.org", "stackoverflow.blog", "storage.googleapis.com", "techcrunch.com", "thehackernews.com", "theverge.com", "wired.com", "wp.technologyreview.com", "www.anthropic.com", "www.apple.com", "www.arstechnica.com", "www.blog.google", "www.eff.org", "www.engadget.com", "www.gstatic.com", "www.infoq.com", "www.krebsonsecurity.com", "www.macrumors.com", "www.microsoft.com", "www.nasa.gov", "www.openai.com", "www.quantamagazine.org", "www.securityweek.com", "www.semiengineering.com", "www.servethehome.com", "www.space.com", "www.techcrunch.com", "www.technologyreview.com", "www.therobotreport.com", "www.theverge.com", "www.tomshardware.com", "www.wired.com"]);

function imageUrl(value: string | null | undefined) {
  if (!value) return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.username || url.password || url.port || !MEDIA_HOSTS.has(url.hostname)) return null;
    if (url.hostname === "storage.googleapis.com" && !/^\/(gweb-uniblog-publish-prod|gweb-research2023-media)\//.test(url.pathname)) return null;
    return url.href;
  } catch { return null; }
}

/** Publisher-supplied media. No generic substitutes, proxy or referrer leakage. */
export default function ArticleImage({ article, priority = false, compact = false, className = "" }: {article: Article; priority?: boolean; compact?: boolean; className?: string}) {
  const url = imageUrl(article.image_url);
  let publisher = article.source;
  try { publisher = new URL(article.url).hostname.replace(/^www\./, ""); } catch { /* use source label */ }
  const fallback = ["deck-photo", "card-photo", "queue-photo"].includes(className)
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
