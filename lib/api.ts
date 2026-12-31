export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export interface Article {
    id: number;
    title: string;
    source: string;
    url: string;
    category: string | null;
    companies: string[];
    technologies: string[];
    importance: number;
    ai_summary: string | null;
    beginner_explanation: string | null;
    why_it_matters: string | null;
    published_at: string | null;
    image_url?: string | null;
    /** What the briefing was written from. Null when an older story did not record it. */
    analysis_basis?: "page" | "feed" | "title" | null;
    samplePassage?: string;
}

export interface ArticlesResponse {
    count: number;
    articles: Article[];
}

export interface NewsHealth {
    latest_published_at: string | null;
    indexed_last_24h: number;
    worker_status: "running" | "ok" | "degraded" | "error" | "not_started" | "not_configured";
    last_cycle_started_at: string | null;
    last_cycle_finished_at: string | null;
    last_successful_cycle_at: string | null;
}

export async function getNewsHealth(signal?: AbortSignal): Promise<NewsHealth> {
    const response = await fetch(`${API_URL}/health/news`, { cache: "no-store", signal });
    if (!response.ok) throw new Error("News status unavailable");
    return response.json();
}

export interface SourceArticle {
    number: number;
    article_id: number;
    title: string;
    source: string;
    url: string;
    category: string;
    distance: number | null;
    chunk_ids?: number[];
    type?: string;
    /** One sentence copied from the stored article, when it clearly matches the answer. */
    quote?: string;
}

export interface ChatResponse {
    answer?: string | [string, SourceArticle[]];
    error?: string;
}

export async function getArticles(
    limit: number = 12
): Promise<ArticlesResponse> {

    const response = await fetch(
        `${API_URL}/articles?limit=${limit}`,
        {
            cache: "no-store",
        }
    );

    if (!response.ok) {
        throw new Error("Failed to fetch articles");
    }

    return response.json();
}


export async function getArticle(id: number, signal?: AbortSignal): Promise<Article> {
    const response = await fetch(`${API_URL}/articles/${id}`, { cache: "no-store", signal });
    if (!response.ok) throw new Error("Article unavailable");
    return response.json();
}

export interface NewsSearchRequest {
    query?: string;
    category?: string;
    company?: string;
    ids?: number[];
    sort?: "latest" | "impact";
    offset?: number;
    limit?: number;
}

export interface NewsSearchResponse extends ArticlesResponse {
    has_more: boolean;
}

export async function searchNews(request: NewsSearchRequest, signal?: AbortSignal): Promise<NewsSearchResponse> {
    const response = await fetch(`${API_URL}/articles/search`, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(request),
        cache: "no-store",
        signal,
    });
    if (!response.ok) throw new Error("Unable to search the news database.");
    return response.json();
}

type ChatCallbacks = {
    onDelta?: (text: string) => void;
    onStatus?: (stage: string) => void;
    signal?: AbortSignal;
    conversationContext?: string;
    /** The open story, so the answer can use its full text. */
    articleId?: number;
    accessKey?: string;
};

export class ChatRequestError extends Error {
    readonly status: number;
    /** In seconds, or null when the service did not say. */
    readonly retryAfter: number | null;

    constructor(status: number, retryAfter: number | null = null) {
        super(`Chat request failed: ${status}`);
        this.name = "ChatRequestError";
        this.status = status;
        this.retryAfter = retryAfter;
    }
}

export async function askTechAI(
    question: string,
    callbacks?: ChatCallbacks
): Promise<ChatResponse> {
    let streaming = process.env.NEXT_PUBLIC_SYNAPTIX_STREAM !== "0" && !!callbacks?.onDelta;
    const send = () => fetch(
        `${API_URL}/chat${streaming ? "/stream" : ""}`,
        {
            method: "POST",
            headers: { "Content-Type": "application/json", ...(callbacks?.accessKey ? { Authorization: `Bearer ${callbacks.accessKey}` } : {}) },
            body: JSON.stringify({ question, conversation_context: callbacks?.conversationContext ?? "", ...(callbacks?.articleId ? { article_id: callbacks.articleId } : {}) }),
            signal: callbacks?.signal,
            cache: "no-store",
        }
    );

    let response = await send();
    // Only fall back when routing failed before a chat lease was acquired.
    // Never replay a partial answer, network error, quota or auth failure.
    if (streaming && (response.status === 404 || response.status === 405 ||
        (response.status === 409 && ["Experimental streaming is disabled.", "Streaming is disabled."]
            .includes((await response.json().catch(() => null))?.detail)))) {
        callbacks?.signal?.throwIfAborted();
        streaming = false;
        response = await send();
    }
    if (!response.ok) {
        const wait = Number.parseInt(response.headers.get("retry-after") ?? "", 10);
        throw new ChatRequestError(response.status, wait > 0 ? wait : null);
    }
    if (!streaming || response.headers.get("content-type")?.startsWith("application/json")) {
        const result: ChatResponse = await response.json();
        if (result.error) throw new Error("Chat request failed");
        return result;
    }

    if (!response.body) throw new Error("No response stream");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let accumulated = "";

    function handleLine(line: string): ChatResponse | undefined {
        if (!line.trim()) return;
        const event = JSON.parse(line);
        switch (event.type) {
            case "status":
                if (typeof event.stage === "string") callbacks?.onStatus?.(event.stage);
                return;
            case "delta":
                if (typeof event.text === "string") {
                    accumulated += event.text;
                    callbacks?.onDelta?.(accumulated);
                }
                return;
            case "done":
                if (typeof event.answer !== "string" || !Array.isArray(event.sources)) {
                    throw new Error("Invalid final response");
                }
                return { answer: [event.answer, event.sources] };
            case "error":
                throw new Error("Chat stream failed");
            default:
                return;
        }
    }

    try {
        while (true) {
            const { value, done } = await reader.read();
            buffer += decoder.decode(value, { stream: !done });
            let newline = buffer.indexOf("\n");
            while (newline !== -1) {
                const line = buffer.slice(0, newline);
                buffer = buffer.slice(newline + 1);
                const result = handleLine(line);
                if (result) return result;
                newline = buffer.indexOf("\n");
            }
            if (done) {
                const result = handleLine(buffer);
                if (result) return result;
                throw new Error("Incomplete chat stream");
            }
        }
    } finally {
        await reader.cancel().catch(() => undefined);
        reader.releaseLock();
    }
}

export type WireItem = Pick<Article, "title" | "source" | "url" | "published_at">;

const publisherHosts: Record<string, string[]> = {
    "OpenAI": ["openai.com", "www.openai.com"],
    "Ars Technica": ["arstechnica.com", "www.arstechnica.com"],
    "Google AI": ["blog.google", "www.blog.google", "blog.google.com"],
    "TechCrunch": ["techcrunch.com", "www.techcrunch.com"],
    "Krebs on Security": ["krebsonsecurity.com", "www.krebsonsecurity.com"],
    "IEEE Spectrum": ["spectrum.ieee.org"],
    "Semiconductor Engineering": ["semiengineering.com", "www.semiengineering.com"],
    "NASA": ["www.nasa.gov", "science.nasa.gov"],
    "Engadget": ["www.engadget.com"],
    "MIT Technology Review": ["www.technologyreview.com"],
    "Tom's Hardware": ["www.tomshardware.com"],
    "ServeTheHome": ["www.servethehome.com"],
    "The Robot Report": ["www.therobotreport.com"],
    "Quanta Magazine": ["www.quantamagazine.org"],
    "MIT News": ["news.mit.edu"],
    "Google DeepMind": ["deepmind.google"],
    "Google Research": ["research.google"],
    "Hugging Face": ["huggingface.co"],
    "Microsoft": ["blogs.microsoft.com", "news.microsoft.com", "www.microsoft.com"],
    "Meta Engineering": ["engineering.fb.com"],
    "AWS Machine Learning": ["aws.amazon.com"],
    "Cloudflare": ["blog.cloudflare.com"],
    "NVIDIA": ["blogs.nvidia.com", "developer.nvidia.com", "nvidianews.nvidia.com"],
    "Apple": ["apple.com", "www.apple.com"],
    "Stack Overflow": ["stackoverflow.blog"],
    "MacRumors": ["www.macrumors.com"],
    "New Atlas": ["newatlas.com"],
    "InfoQ": ["www.infoq.com"],
    "The Hacker News": ["thehackernews.com"],
    "SecurityWeek": ["www.securityweek.com"],
    "EFF": ["www.eff.org"],
    "Space.com": ["www.space.com"],
    "CleanTechnica": ["cleantechnica.com"],
    "GitHub Blog": ["github.blog", "blog.github.com"],
    "Google Cloud": ["cloud.google.com"],
    "Android Developers": ["developer.android.com"],
    "Apple Developer": ["developer.apple.com"],
    "Apple Machine Learning": ["machinelearning.apple.com"],
    "WebKit": ["webkit.org"],
    "Windows": ["blogs.windows.com"],
    "PlayStation": ["blog.playstation.com"],
    "Meta": ["about.fb.com"],
    "TechRadar": ["www.techradar.com"],
    "AppleInsider": ["appleinsider.com"],
    "SlashGear": ["www.slashgear.com"],
    "TechSpot": ["www.techspot.com"],
    "Hackaday": ["hackaday.com"],
    "Tech.eu": ["tech.eu"],
    "The Next Web": ["thenextweb.com"],
    "Universe Today": ["www.universetoday.com"],
    "MarkTechPost": ["www.marktechpost.com"],
    "Help Net Security": ["www.helpnetsecurity.com"],
    "Droid Life": ["www.droid-life.com"],
};

function isPublisherItem(item: WireItem) {
    if (typeof item?.title !== "string" || !item.title.trim() ||
        typeof item.source !== "string" || !Object.hasOwn(publisherHosts, item.source) ||
        typeof item.url !== "string" || !item.url.startsWith("https://") ||
        typeof item.published_at !== "string" || !Number.isFinite(Date.parse(item.published_at))) return false;
    try {
        const url = new URL(item.url);
        return !url.username && !url.password && !url.port &&
            publisherHosts[item.source].includes(url.hostname);
    } catch { return false; }
}

export async function publisherHeadlines(signal: AbortSignal): Promise<WireItem[]> {
    // A stalled publisher must not leave the previous edition on screen indefinitely.
    const request = new AbortController();
    const cancel = () => request.abort();
    if (signal.aborted) return [];
    signal.addEventListener("abort", cancel, {once:true});
    const timer = setTimeout(cancel, 18_000);
    try {
        const response = await fetch(API_URL + "/wire", {signal:request.signal, cache:"no-store"});
        if (!response.ok) return [];
        const data = await response.json();
        return Array.isArray(data?.headlines) ? data.headlines.filter(isPublisherItem).slice(0, 60) : [];
    } catch {
        return [];
    } finally {
        clearTimeout(timer);
        signal.removeEventListener("abort", cancel);
    }
}

export async function fetchOriginal(id: number, signal: AbortSignal) {
    const response = await fetch(`${API_URL}/articles/${id}/original`, { cache: "no-store", signal });
    if (response.status === 429) throw new Error("busy");
    if (!response.ok) throw new Error("unavailable");
    const data = await response.json();
    if (typeof data.excerpt !== "string" || !data.excerpt.trim() || typeof data.publisher !== "string") return null;
    return { publisher: data.publisher as string, excerpt: data.excerpt as string };
}
