"use client";

import type { SourceArticle } from "../lib/api";
import { sampleMode, type Article } from "../lib/edition";
import { useRef, useState, type CSSProperties } from "react";
import { useTextSize } from "../lib/textSize";
import TextSizeSlider from "./TextSizeSlider";
import AnswerMarkdown from "./AnswerMarkdown";
import CopyAnswer from "./CopyAnswer";
import ProofClipping from "./ProofClipping";
import ArticlePreview from "./ArticlePreview";
import ChatList from "./ChatList";
import type { Assistant } from "./useAssistant";

const NEWS_QUESTIONS = [
  "What are the latest developments in AI?",
  "Explain recent semiconductor developments.",
  "What is happening in cybersecurity?",
  "Which companies are featured in recent news?",
];
const STORY_QUESTIONS = [
  "Explain this story in simple terms.",
  "Why does this matter, and who does it affect?",
  "What background do I need to understand this?",
  "What is still uncertain or disputed here?",
];

export default function AssistantView({ assistant, onRead }: {
  assistant: Assistant; onRead: (article: Article) => void;
}) {
  const {
    messages, historyBlocked, question, setQuestion, asking, chatError, publicMode, betaKey, setBetaKey,
    showBetaKey, streamedAnswer, chatPhase, chatContext, chatExcerpt, setChatExcerpt, previewSource,
    previewLoading, activePreview, reset, clearContext, clearSourcePreview, showSource, sendQuestion, stop,
    chats, chatId, open, remove, answeringHere,
  } = assistant;
  const textSize = useTextSize();
  const rail = useRef<HTMLElement | null>(null);
  // Small screens keep the chat in view: the story opens there only on request.
  const [requested, setRequested] = useState(false);
  function openSource(source: SourceArticle) {
    setRequested(true);
    void showSource(source);
    requestAnimationFrame(() => {
      if (window.matchMedia("(max-width: 1050px)").matches) rail.current?.scrollIntoView({ block: "center", behavior: "instant" });
    });
  }
  function ask(text: string) {
    setRequested(false);
    void sendQuestion(text);
  }
  return (
    <section className={`ai-workspace ${activePreview || previewSource ? "with-preview" : ""} ${chats.length ? "with-chats" : ""}`}>
      {chats.length > 0 && <ChatList chats={chats} current={chatId} onOpen={open} onRemove={remove} />}
      <div className="chat-main">
      <div className="ai-header">
        <div>
          <h1>Synaptix AI</h1>
          <p>{sampleMode ? "Preview mode · Search the sample edition locally. No AI service is connected." : "Answers from the news, with sources you can check."}</p>
        </div>

        <button type="button" className="secondary-button new-chat" title="New chat" onClick={reset}>+ New chat</button>
        <TextSizeSlider />
      </div>

      {publicMode && (
        <p className="feed-freshness" role="note">
          Free AI usage is limited per anonymous session and across the service. A temporary secure cookie tracks the allowance. Chat history is local to this browser for up to 24 hours; AI providers process your requests. Answers may use indexed news and general knowledge rather than live web research. Avoid sharing sensitive information.
        </p>
      )}
      {showBetaKey && !publicMode && (
        <div className="beta-access">
          <label htmlFor="beta-access-key">Beta access key (not your OpenAI key)</label>
          <input id="beta-access-key" type="password" autoComplete="off"
            autoCapitalize="none" spellCheck={false} value={betaKey} maxLength={256}
            onChange={(event) => setBetaKey(event.target.value)} />
          <small>Kept only in this page memory. Refreshing clears it.</small>
        </div>
      )}

      {chatContext && (
        <div className="context-bar">
          <button type="button" className="context-story" title="Open story" onClick={() => onRead(chatContext)}>About: {chatContext.title}</button>
          <button aria-label="Remove article context" onClick={clearContext}>×</button>
        </div>
      )}

      {chatExcerpt && <div className="context-bar">
        <span>Selected text: “{chatExcerpt}”</span>
        <button type="button" aria-label="Clear selected text" onClick={() => setChatExcerpt("")}>×</button>
      </div>}

      <div className="messages" style={{ "--text-scale": textSize / 100 } as CSSProperties}>
        {messages.length === 0 && (
          <div className="ai-welcome">
            <div className="ai-symbol">✳</div>
            <h2>{chatContext ? "Ask about this story" : "What would you like to understand?"}</h2>
            <p>{chatContext ? "Choose a question or write your own." : "Explore the technology shaping our world."}</p>

            <div className="suggestion-grid">
              {(chatContext ? STORY_QUESTIONS : NEWS_QUESTIONS).map((text) => (
                <button
                  key={text}
                  onClick={() => ask(text)}
                >
                  {text} ↗
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message, index) => (
          <div
            className={`message ${message.role}`}
            key={index}
          >
            <strong>
              {message.role === "user" ? "You" : "Synaptix AI"}
            </strong>
            {message.role === "assistant" ? (
              <AnswerMarkdown text={message.content} sources={message.sources} onSource={openSource} />
            ) : <p>{message.content}</p>}

            {message.sources?.filter(source => source.quote).slice(0, 2).map(source => (
              <ProofClipping key={source.number} source={source} onSource={openSource} />
            ))}

            {!!message.sources?.length && (
              <div className="source-list">
                <small>Sources</small>
                {message.sources.map((source) => (
                  <button
                    type="button"
                    className="source-preview-button"
                    key={source.number}
                    onClick={() => openSource(source)}
                  >
                    [{source.number}] {source.title} ↗
                  </button>
                ))}
              </div>
            )}
            {message.role === "assistant" && <CopyAnswer text={message.content} />}
          </div>
        ))}

        {answeringHere && streamedAnswer && <div className="message assistant">
          <strong>Synaptix AI</strong>
          <AnswerMarkdown text={streamedAnswer} onSource={openSource} />
        </div>}
        {answeringHere && !streamedAnswer && (
          <div className="thinking" role="status">
            {chatPhase === "generating" ? "Composing your answer…" : "Researching articles and evidence…"}
          </div>
        )}

        {chatError && <p className="error" role="alert">{chatError}</p>}
      </div>

      <form
        className="chat-composer"
        onSubmit={(event) => {
          event.preventDefault();
          ask(question);
        }}
      >
        <textarea
          rows={1}
          placeholder="Ask a technology question..."
          aria-label="Your question"
          enterKeyHint="send"
          maxLength={5000}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            // Enter sends and Shift+Enter starts a new line, except while composing text.
            if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }}
        />
        <div className="composer-action" data-busy={asking}>
          {asking ? <>
            <div className="progress-track" role="progressbar" aria-label="Generating response"><i /></div>
            <button className="stop-response" type="button" aria-label="Stop response" onClick={stop}>■</button>
          </> : <button type="submit" disabled={!question.trim()} aria-label="Send question">↑</button>}
        </div>
      </form>

      <p className="ai-disclaimer">
        AI answers may contain errors. Verify important claims using the original sources.
        {sampleMode ? " Demo chat stays in this tab." : <>
          {historyBlocked ? " Browser storage unavailable. History changes may not persist." :
            " This browser keeps your chats for 24 hours. New chat starts another one."}
          {" "}Recent context goes to OpenAI and relevant queries may go to the search provider. Avoid sensitive information.
        </>}
      </p>
      </div>
      {(activePreview || previewSource) && (
        <aside ref={rail} className={`chat-preview-rail${requested && previewSource ? "" : " quiet"}`} aria-label="Referenced article">
          <ArticlePreview
            article={activePreview}
            source={previewSource}
            loading={previewLoading}
            onRead={activePreview ? () => onRead(activePreview) : undefined}
            onClose={() => {
              if (previewSource) clearSourcePreview();
              else clearContext();
            }}
          />
        </aside>
      )}
    </section>
  );
}
