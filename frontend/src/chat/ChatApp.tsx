import React, { useMemo, useState } from "react";

import { useChatSession } from "./useChatSession";
import { createWsClient, type ChatTransport } from "../protocol/wsClient";

type ChatAppProps = {
  transport?: ChatTransport;
};

export function ChatApp({ transport }: ChatAppProps): React.JSX.Element {
  const client = useMemo(() => transport ?? createWsClient(), [transport]);
  const session = useChatSession(client);
  const [draft, setDraft] = useState("");

  const status = session.isStreaming ? "Streaming" : "Idle";

  return (
    <main>
      <header>
        <h1>MetaAgent Chat</h1>
        <p data-testid="chat-status">{status}</p>
      </header>
      <section>
        <button type="button" onClick={session.newConversation}>
          New Conversation
        </button>
        <button type="button" onClick={session.stop} disabled={!session.isStreaming}>
          Stop
        </button>
      </section>
      <section aria-label="messages">
        {session.messages.map((message) => (
          <article key={message.id}>
            <strong>{message.role}:</strong> {message.content}
          </article>
        ))}
      </section>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (!draft.trim()) {
            return;
          }
          session.send(draft);
          setDraft("");
        }}
      >
        <label htmlFor="chat-input">Message</label>
        <input
          id="chat-input"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          autoComplete="off"
        />
        <button type="submit" disabled={!draft.trim()}>
          Send
        </button>
      </form>
    </main>
  );
}
