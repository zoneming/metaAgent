import React, { useMemo, useState } from "react";

import { useChatSession } from "./useChatSession";
import { createWsClient, type ChatTransport } from "../protocol/wsClient";
import { Composer } from "./components/Composer";
import { MessageBubble } from "./components/MessageBubble";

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
          <MessageBubble key={message.id} message={message} />
        ))}
      </section>
      <Composer
        value={draft}
        onChange={setDraft}
        onSubmit={() => {
          if (!draft.trim()) {
            return;
          }
          session.send(draft);
          setDraft("");
        }}
      />
    </main>
  );
}
