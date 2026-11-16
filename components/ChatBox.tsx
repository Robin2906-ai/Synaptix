"use client";

import { useState } from "react";
import { askTechAI, type SourceArticle } from "../lib/api";

interface ChatBoxProps {
    selectedText?: string;
    onClearSelection?: () => void;
}

export default function ChatBox({
    selectedText = "",
    onClearSelection,
}: ChatBoxProps) {
    const [question, setQuestion] = useState("");
    const [answer, setAnswer] = useState("");
    const [sources, setSources] = useState<SourceArticle[]>([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");

    async function askQuestion(presetQuestion?: string) {
        const prompt = presetQuestion || question.trim();
        if (!prompt || loading) {
            return;
        }

        setLoading(true);
        setError("");
        setAnswer("");
        setSources([]);

        try {
            const context = selectedText
                ? `Use this selected article excerpt as important context:\n"""${selectedText}"""\n\nUser question: ${prompt}`
                : prompt;
            const result = await askTechAI(context);

            console.log("CHAT RESPONSE:", result);

            /*
             Backend response:
      
             {
               "answer": [
                 "AI generated answer",
                 [
                   {
                     number: 1,
                     article_id: 59,
                     title: "...",
                     source: "...",
                     url: "...",
                     category: "...",
                     distance: 0.45
                   }
                 ]
               ]
             }
            */

            if (result && typeof result.answer === "string") {
                setAnswer(result.answer);
                return;
            }

            if (result && Array.isArray(result.answer)) {
                const aiAnswer = result.answer[0];
                const retrievedSources = result.answer[1];

                if (typeof aiAnswer === "string") {
                    setAnswer(aiAnswer);
                }

                if (Array.isArray(retrievedSources)) {
                    setSources(retrievedSources);
                }

                return;
            }

            setError("No valid answer received from TechPulse AI.");

        } catch (err) {
            console.error("CHAT ERROR:", err);

            setError(
                "Sorry, I could not connect to the Tech Intelligence AI. Make sure the FastAPI backend is running on port 8000."
            );

        } finally {
            setLoading(false);
        }
    }

    function handleKeyDown(
        event: React.KeyboardEvent<HTMLInputElement>
    ) {
        if (event.key === "Enter") {
            askQuestion();
        }
    }

    return (
        <div className="mt-5">

            {selectedText && (
                <div className="mb-4 rounded-xl border border-blue-200 bg-blue-50 p-3">
                    <div className="flex items-center justify-between gap-3">
                        <p className="text-xs font-bold uppercase tracking-wider text-blue-700">
                            Selected article text
                        </p>
                        <button
                            onClick={onClearSelection}
                            className="text-xs font-semibold text-slate-500 hover:text-slate-900"
                        >
                            Clear
                        </button>
                    </div>
                    <p className="mt-2 line-clamp-4 text-sm leading-5 text-slate-700">
                        “{selectedText}”
                    </p>
                    <button
                        onClick={() => void askQuestion("Explain this selection in simple terms.")}
                        disabled={loading}
                        className="mt-3 w-full rounded-lg border border-blue-200 bg-white px-3 py-2 text-xs font-bold text-blue-700 transition hover:bg-blue-100 disabled:opacity-50"
                    >
                        Explain selected text
                    </button>
                </div>
            )}

            {/* INPUT */}

            <div className="flex flex-col gap-3">

                <input
                    type="text"
                    value={question}
                    onChange={(event) =>
                        setQuestion(event.target.value)
                    }
                    onKeyDown={handleKeyDown}
                    placeholder={selectedText ? "Ask about the selected text…" : "Ask something about technology…"}
                    className="flex-1 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-500"
                />

                <button
                    onClick={() => void askQuestion()}
                    disabled={
                        loading ||
                        !question.trim()
                    }
                    className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                    {loading ? "Thinking..." : "Ask"}
                </button>

            </div>


            {/* ERROR */}

            {error && (
                <div className="mt-5 rounded-xl border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-400">
                    {error}
                </div>
            )}


            {/* AI ANSWER */}

            {answer && (
                <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">

                    {/* HEADER */}

                    <div className="flex items-center gap-3">

                        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-500/10 text-blue-400">
                            ✦
                        </div>

                        <div>
                            <p className="text-sm font-semibold text-slate-900">
                                TechPulse AI
                            </p>

                            <p className="text-xs text-slate-500">
                                Intelligence response
                            </p>
                        </div>

                    </div>


                    {/* ANSWER */}

                    <div className="mt-5 border-t border-slate-200 pt-5">

                        <p className="whitespace-pre-wrap text-sm leading-7 text-slate-700">
                            {answer}
                        </p>

                    </div>

                </div>
            )}


            {/* SOURCES */}

            {sources.length > 0 && (

                <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">

                    <div className="mb-5">

                        <p className="text-sm font-semibold text-slate-900">
                            Sources used
                        </p>

                        <p className="mt-1 text-xs text-slate-600">
                            Retrieved from the TechPulse intelligence database
                        </p>

                    </div>


                    <div className="space-y-3">

                        {sources.map((source) => (

                            <a
                                key={source.article_id}
                                href={source.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="block rounded-xl border border-slate-200 p-4 transition hover:border-blue-200 hover:bg-white"
                            >

                                <div className="flex items-start justify-between gap-4">

                                    <div className="min-w-0">

                                        <p className="text-sm font-medium leading-6 text-slate-200">
                                            {source.title}
                                        </p>

                                        <div className="mt-2 flex flex-wrap gap-2">

                                            <span className="rounded-full bg-slate-800 px-2.5 py-1 text-xs text-slate-400">
                                                {source.source}
                                            </span>

                                            {source.category && (
                                                <span className="rounded-full bg-blue-500/10 px-2.5 py-1 text-xs text-blue-400">
                                                    {source.category}
                                                </span>
                                            )}

                                        </div>

                                    </div>

                                    <span className="shrink-0 text-xs text-slate-600">
                                        #{source.number}
                                    </span>

                                </div>

                            </a>

                        ))}

                    </div>

                </div>

            )}

        </div>
    );
}
