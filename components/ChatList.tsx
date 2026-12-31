"use client";

import { useState } from "react";
import type { Chat } from "../lib/chatHistory";

/** Saved conversations, newest first. On small screens the list folds away. */
export default function ChatList({ chats, current, onOpen, onRemove }: {
  chats: Chat[]; current: string; onOpen: (id: string) => void; onRemove: (id: string) => void;
}) {
  const [shown, setShown] = useState(false);
  return <nav className="chat-list" aria-label="Your chats" data-shown={shown}>
    <button type="button" className="chat-list-toggle" aria-expanded={shown} onClick={() => setShown(!shown)}>
      Your chats ({chats.length})
    </button>
    <h2>Your chats</h2>
    <ul>
      {chats.map(chat => <li key={chat.id} data-current={chat.id === current}>
        <button type="button" className="chat-open" aria-current={chat.id === current ? "true" : undefined} title={chat.title}
          onClick={() => { setShown(false); onOpen(chat.id); }}>
          <small>{chat.article ? "Story" : "General"}</small>
          <span>{chat.title}</span>
        </button>
        <button type="button" className="chat-remove" aria-label={`Delete chat: ${chat.title}`} title="Delete chat"
          onClick={() => onRemove(chat.id)}>×</button>
      </li>)}
    </ul>
    <p>Each is deleted after 24 hours.</p>
  </nav>;
}
