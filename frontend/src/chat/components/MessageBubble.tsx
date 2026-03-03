import React, { useState } from "react";

import type {
  ChatMessage,
  FeedbackSubmissionState,
  FeedbackType,
  RunEvaluation,
  RunStrategyUpdate
} from "../useChatSession";
import { MessageMarkdown } from "../../markdown/MessageMarkdown";
import { EvolutionBadge } from "./EvolutionBadge";
import { FeedbackActions } from "./FeedbackActions";
import { ScoreBadge } from "./ScoreBadge";

type MessageBubbleProps = {
  message: ChatMessage;
  evaluation?: RunEvaluation | null;
  strategyUpdate?: RunStrategyUpdate | null;
  feedbackState?: FeedbackSubmissionState;
  conversationId?: string | null;
  onSubmitFeedback?: (payload: { feedbackType: FeedbackType; runId: string; conversationId: string }) => void;
};

export function MessageBubble({
  message,
  evaluation = null,
  strategyUpdate = null,
  feedbackState,
  conversationId = null,
  onSubmitFeedback
}: MessageBubbleProps): React.JSX.Element {
  const [copyState, setCopyState] = useState<"idle" | "success" | "error">("idle");

  const isAssistant = message.role === "assistant";

  const copyLabel =
    copyState === "success" ? "Copied" : copyState === "error" ? "Copy failed" : "Copy response";

  return (
    <article>
      <strong>{message.role}:</strong>
      {isAssistant ? <MessageMarkdown content={message.content} /> : <p>{message.content}</p>}
      {isAssistant && evaluation ? <ScoreBadge evaluation={evaluation} /> : null}
      {isAssistant && strategyUpdate ? <EvolutionBadge update={strategyUpdate} /> : null}
      {isAssistant ? (
        <button
          type="button"
          aria-label={copyLabel}
          onClick={async () => {
            try {
              if (!navigator.clipboard) {
                throw new Error("Clipboard API unavailable");
              }
              await navigator.clipboard.writeText(message.content);
              setCopyState("success");
            } catch {
              setCopyState("error");
            }
          }}
        >
          {copyLabel}
        </button>
      ) : null}
      {isAssistant && message.runId && conversationId && onSubmitFeedback ? (
        <FeedbackActions
          state={feedbackState}
          onSubmit={(feedbackType) => {
            onSubmitFeedback({
              feedbackType,
              runId: message.runId as string,
              conversationId
            });
          }}
        />
      ) : null}
    </article>
  );
}
