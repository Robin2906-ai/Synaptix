const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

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
}

export interface ArticlesResponse {
    count: number;
    articles: Article[];
}

export interface SourceArticle {
    number: number;
    article_id: number;
    title: string;
    source: string;
    url: string;
    category: string;
    distance: number;
}

export interface ChatResponse {
    answer?: string | [string, SourceArticle[]];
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


export async function askTechAI(
    question: string
): Promise<ChatResponse> {

    const response = await fetch(
        `${API_URL}/chat`,
        {
            method: "POST",

            headers: {
                "Content-Type": "application/json",
            },

            body: JSON.stringify({
                question,
            }),
        }
    );

    if (!response.ok) {
        throw new Error(
            `Chat request failed: ${response.status}`
        );
    }

    return response.json();
}
