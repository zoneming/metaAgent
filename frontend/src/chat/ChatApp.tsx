import React, { useMemo, useState } from "react";

import { useChatSession } from "./useChatSession";
import { createWsClient, type ChatTransport } from "../protocol/wsClient";
import { Composer } from "./components/Composer";
import { MessageBubble } from "./components/MessageBubble";
import { PlanTimeline } from "./components/PlanTimeline";
import { RunProgress } from "./components/RunProgress";
import { UploadStatus } from "./components/UploadStatus";
import { getErrorMessage } from "./errorMessages";

type ChatAppProps = {
  transport?: ChatTransport;
};

export function ChatApp({ transport }: ChatAppProps): React.JSX.Element {
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const client = useMemo(() => transport ?? createWsClient(), [transport]);
  const interceptedClient = useMemo<ChatTransport>(
    () => ({
      connect: () => client.connect(),
      send: (content, conversationId) => client.send(content, conversationId),
      cancel: (runId) => client.cancel(runId),
      newConversation: () => client.newConversation(),
      onEvent(handler) {
        return client.onEvent((event) => {
          if (event.type === "error") {
            const withCode = event as Record<string, unknown>;
            const code = typeof withCode.code === "string" ? withCode.code : undefined;
            const retryAfterSec =
              typeof withCode.retry_after_sec === "number" ? withCode.retry_after_sec : undefined;
            setErrorMessage(getErrorMessage({ code, retryAfterSec }));
          }
          handler(event);
        });
      }
    }),
    [client]
  );
  const session = useChatSession(interceptedClient);
  const [draft, setDraft] = useState("");

  const status = session.isStreaming ? "Streaming" : "Idle";

  return (
    <main>
      <header>
        <h1>MetaAgent Chat</h1>
        <p data-testid="chat-status">{status}</p>
      </header>
      <section>
        <button
          type="button"
          onClick={() => {
            setErrorMessage(null);
            session.newConversation();
          }}
        >
          New Conversation
        </button>
        <button type="button" onClick={session.stop} disabled={!session.isStreaming}>
          Stop
        </button>
      </section>
      {errorMessage ? <p role="alert">{errorMessage}</p> : null}
      <section aria-label="messages">
        {session.messages.map((message) => (
          <MessageBubble
            key={message.id}
            message={message}
            evaluation={message.runId ? session.evaluationByRunId[message.runId] ?? null : null}
            strategyUpdate={message.runId ? session.strategyUpdateByRunId[message.runId] ?? null : null}
            feedbackState={message.runId ? session.feedbackByRunId[message.runId] : undefined}
            conversationId={session.conversationId}
            onSubmitFeedback={({ feedbackType, runId, conversationId }) => {
              void session.submitFeedback({
                feedbackType,
                runId,
                conversationId
              });
            }}
          />
        ))}
      </section>
      <PlanTimeline plan={session.activePlan} />
      <RunProgress plan={session.activePlan} stepStatusById={session.stepStatusById} />
      <UploadStatus
        uploads={session.uploads}
        onDetach={(documentId) => {
          void session.detachDocument(documentId);
        }}
        onRetry={() => {
          setErrorMessage(null);
        }}
      />
      <Composer
        value={draft}
        onChange={setDraft}
        onSubmit={() => {
          if (!draft.trim()) {
            return;
          }
          setErrorMessage(null);
          session.send(draft);
          setDraft("");
        }}
        onAttach={(file) => {
          setErrorMessage(null);
          void session.attachFile(file);
        }}
        onExport={() => {
          setErrorMessage(null);
          void session.exportConversation().catch((error) => {
            const message = error instanceof Error ? error.message : "Export failed. Please try again.";
            setErrorMessage(message);
          });
        }}
        canExport={Boolean(session.conversationId)}
      />
    </main>
  );
}
