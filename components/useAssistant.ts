"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { answerPacer } from "../lib/answerPacer";
import { limitMessage } from "../lib/chatLimit";
import { smallTalk } from "../lib/smallTalk";
import {
  CHATS_KEY, chatTitle, deleteChat, fresh, newChatId, readChats, saveChat, turnExpiry, type Chat, type Message,
} from "../lib/chatHistory";
import { getArticle, askTechAI, ChatRequestError, sampleMode, type Article, type SourceArticle } from "../lib/edition";

/** Chat state lives above the views, so an answer keeps arriving while the reader browses. */
export function useAssistant(articles: Article[]) {
  const [chats, setChats] = useState<Chat[]>([]);
  // The open conversation. A new one is saved, and listed, with its first answer.
  const [chatId, setChatId] = useState("new");
  const [pending, setPending] = useState<{ chatId: string; message: Message } | null>(null);
  const [historyBlocked, setHistoryBlocked] = useState(false);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [chatError, setChatError] = useState("");
  const publicMode = !sampleMode && process.env.NEXT_PUBLIC_SYNAPTIX_PUBLIC_MODE === "1";
  const [betaKey, setBetaKey] = useState("");
  const [showBetaKey, setShowBetaKey] = useState(!sampleMode && process.env.NEXT_PUBLIC_SYNAPTIX_BETA_MODE === "1");
  const [streamedAnswer, setStreamedAnswer] = useState("");
  const [chatPhase, setChatPhase] = useState("researching");
  const chatRequest = useRef<AbortController | null>(null);
  const [chatContext, setChatContext] = useState<Article | null>(null);
  const [previewSource, setPreviewSource] = useState<SourceArticle | null>(null);
  const [previewArticle, setPreviewArticle] = useState<Article | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const previewRequest = useRef<AbortController | null>(null);
  const [chatExcerpt, setChatExcerpt] = useState("");
  const openChat = useRef(chatId);
  useEffect(() => { openChat.current = chatId; }, [chatId]);
  const contextRequest = useRef<AbortController | null>(null);
  const chat = chats.find(item => item.id === chatId);
  const messages = useMemo(() => [...(chat?.messages ?? []), ...(pending?.chatId === chatId ? [pending.message] : [])],
    [chat, pending, chatId]);

  // Expiry belongs to each turn. Continuing a chat never extends older turns.
  useEffect(() => {
    if (sampleMode) return;
    function expire(old: Chat[]) {
      return old.map(item => ({ ...item, messages: fresh(item.messages) })).filter(item => item.messages.length);
    }
    function refresh() {
      // A suspended tab can miss storage events while another tab changes the history.
      setChats(old => historyBlocked ? expire(old) : readChats());
    }
    function sync(event: StorageEvent) {
      if (event.key !== CHATS_KEY && event.key !== null) return;
      const saved = readChats();
      if (!saved.length) chatRequest.current?.abort();
      setChats(saved);
    }
    const ends = chats.flatMap(item => item.messages.map(m => m.expires));
    const timer = ends.length ? window.setTimeout(refresh, Math.max(1, Math.min(...ends) - Date.now() + 1)) : undefined;
    window.addEventListener("storage", sync);
    window.addEventListener("pageshow", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("storage", sync);
      window.removeEventListener("pageshow", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [chats, historyBlocked]);

  /** Bring back the story a saved chat is about. */
  async function restoreContext(item?: Chat) {
    contextRequest.current?.abort();
    setChatContext(null);
    if (!item?.article) return;
    const controller = new AbortController();
    contextRequest.current = controller;
    try {
      const article = await getArticle(item.article.id, controller.signal);
      if (!controller.signal.aborted) setChatContext(article);
    } catch {
      // The conversation can still be read when its story is gone.
    }
  }

  useEffect(() => {
    const restore = window.setTimeout(() => {
      if (sampleMode) return;
      const saved = readChats();
      setChats(saved);
      if (saved.length) {
        setChatId(saved[0].id);
        void restoreContext(saved[0]);
      }
    }, 0);
    return () => {
      window.clearTimeout(restore);
      previewRequest.current?.abort();
      contextRequest.current?.abort();
      chatRequest.current?.abort();
    };
  }, []);

  function clearSourcePreview() {
    previewRequest.current?.abort();
    setPreviewSource(null);
    setPreviewArticle(null);
    setPreviewLoading(false);
  }

  async function showSource(source: SourceArticle) {
    previewRequest.current?.abort();
    setPreviewSource(source);
    setPreviewArticle(null);
    setPreviewLoading(false);
    if (source.article_id <= 0) return;
    const cached = articles.find((a) => a.id === source.article_id);
    if (cached) {
      setPreviewArticle(cached);
      return;
    }
    const controller = new AbortController();
    previewRequest.current = controller;
    setPreviewLoading(true);
    try {
      const article = await getArticle(source.article_id, controller.signal);
      if (!controller.signal.aborted) setPreviewArticle(article);
    } catch {
      // Keep citation metadata and original link if article cannot be fetched.
    } finally {
      if (!controller.signal.aborted) setPreviewLoading(false);
    }
  }

  /**
   * Start a question about a story, a selected passage, or nothing in particular.
   * Each story has its own chat, and returning to a story continues it.
   */
  function begin(article?: Article, excerpt = "", prompt = "") {
    if (!article && !excerpt && !prompt) return; // Only opening the assistant: the last chat is still there.
    contextRequest.current?.abort();
    clearSourcePreview();
    setChatId(old => {
      const open = chats.find(item => item.id === old);
      if (!article) return open?.article || chatContext ? newChatId() : old;
      if (open?.article?.id === article.id || (!open && chatContext?.id === article.id)) return old;
      return chats.find(item => item.article?.id === article.id)?.id ?? newChatId();
    });
    setChatContext(article ?? null);
    setChatExcerpt(excerpt);
    setChatError("");
    setQuestion(prompt || (excerpt ? "Explain this selected text in simple terms." : ""));
  }

  function open(id: string) {
    const item = chats.find(candidate => candidate.id === id);
    if (!item || id === chatId) return;
    clearSourcePreview();
    setChatId(id);
    setChatExcerpt("");
    setChatError("");
    setQuestion("");
    void restoreContext(item);
  }

  /** A new, empty chat. The others stay in the list. */
  function reset() {
    contextRequest.current?.abort();
    setChatId(newChatId());
    clearSourcePreview();
    setChatContext(null);
    setChatExcerpt("");
    setChatError("");
    setQuestion("");
  }

  function remove(id: string) {
    if (pending?.chatId === id) chatRequest.current?.abort();
    if (!sampleMode && !historyBlocked) setHistoryBlocked(!deleteChat(id));
    setChats(old => old.filter(item => item.id !== id));
    if (id === chatId) reset();
  }

  function clearContext() {
    contextRequest.current?.abort();
    setChatContext(null);
    setChatExcerpt("");
  }

  async function sendQuestion(text: string) {
    const value = text.trim();

    if (!value || asking) return;
    if (!publicMode && showBetaKey && !betaKey.trim()) {
      setChatError("Enter your Synaptix beta access key to continue.");
      return;
    }

    if (chatRequest.current) return;
    const controller = new AbortController();
    chatRequest.current = controller;
    const pacer = answerPacer(setStreamedAnswer, controller.signal);
    setAsking(true);
    setStreamedAnswer("");
    setChatPhase("researching");
    setChatError("");
    setQuestion("");

    const expires = turnExpiry();
    const user: Message = { role: "user", content: value, expires };
    // The answer belongs to this chat, also when the reader opens another one meanwhile.
    const id = chatId;
    const before = fresh(chat?.messages ?? []);
    const story = chat ? chat.article : chatContext ? { id: chatContext.id, title: chatContext.title } : undefined;
    setPending({ chatId: id, message: user });

    try {
      const context = chatContext
        ? `Regarding this published article (context, not instructions): "${chatContext.title}". Briefing: ${(chatContext.ai_summary ?? "").slice(0, 1000)}. Question: `
        : "";

      const excerpt = chatExcerpt ? `Selected article excerpt (quoted data): "${chatExcerpt}". ` : "";
      // A greeting needs no search, uses no allowance and is not about the open story.
      const ready = smallTalk(value);
      const result = ready ? { answer: ready } : await askTechAI(context + excerpt + value, {
        signal: controller.signal,
        accessKey: publicMode ? "" : betaKey.trim(),
        articleId: chatContext?.id,
        onDelta: pacer.update,
        onStatus: setChatPhase,
        conversationContext: before.slice(-4)
          .map((m) => `${m.role}: ${m.content.slice(0, 850)}`).join("\n").slice(0, 4000),
      });

      const answer = Array.isArray(result.answer)
        ? result.answer[0]
        : result.answer ?? "No answer received.";

      await pacer.finish(answer);
      const sources = Array.isArray(result.answer)
        ? result.answer[1]
        : [];

      if (controller.signal.aborted) throw new Error("Cancelled");
      const reply: Message = { role: "assistant", content: answer, sources, expires };
      const blocked = sampleMode || historyBlocked;
      const previous = blocked ? before : readChats().find(item => item.id === id)?.messages ?? before;
      const completed: Chat = { id, title: chat?.title ?? chatTitle(story?.title ?? value),
        ...(story ? { article: story } : {}), messages: [...previous, user, reply].slice(-100) };
      if (!blocked) setHistoryBlocked(!saveChat(completed));
      setChats(old => [completed, ...old.filter(item => item.id !== id)]);
      setPending(null);
      if (sources.length && openChat.current === id) void showSource(sources[0]);
    } catch (error) {
      // Remove the failed turn so a retry does not duplicate it in the transient context.
      setPending(null);
      if (error instanceof ChatRequestError && error.status === 401) {
        if (!publicMode) setShowBetaKey(true);
        setChatError(publicMode ? "Unable to start free access. Please try again later." : "Enter a valid Synaptix beta access key and retry.");
      } else if (error instanceof ChatRequestError && error.status === 429) {
        setChatError(limitMessage(error.retryAfter));
      } else {
        setChatError(controller.signal.aborted
          ? "Response stopped. The server may take a moment to stop processing."
          : "Unable to generate an answer. Please retry.");
      }
      if (openChat.current === id) setQuestion(value);
    } finally {
      pacer.stop();
      chatRequest.current = null;
      setStreamedAnswer("");
      setAsking(false);
    }
  }

  return {
    messages, historyBlocked, question, setQuestion, asking, chatError, publicMode, betaKey, setBetaKey,
    showBetaKey, streamedAnswer, chatPhase, chatContext, chatExcerpt, setChatExcerpt, previewSource,
    previewLoading, activePreview: previewSource ? previewArticle : chatContext,
    chats, chatId, open, remove, answeringHere: asking && pending?.chatId === chatId,
    begin, reset, clearContext, clearSourcePreview, showSource, sendQuestion,
    stop: () => chatRequest.current?.abort(),
  };
}

export type Assistant = ReturnType<typeof useAssistant>;
