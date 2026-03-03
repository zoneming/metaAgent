import React, { useState } from "react";

import type { ChatMessage, RunEvaluation } from "../useChatSession";
import { MessageMarkdown } from "../../markdown/MessageMarkdown";
import { ScoreBadge } from "./ScoreBadge";

type MessageBubbleProps = {
  message: ChatMessage;
  evaluation?: RunEvaluation | null;
};

export function MessageBubble({ message, evaluation = null }: MessageBubbleProps): React.JSX.Element {
  const [copyState, setCopyState] = useState<"idle" | "success" | "error">("idle");

  const isAssistant = message.role === "assistant";

  const copyLabel =
    copyState === "success" ? "Copied" : copyState === "error" ? "Copy failed" : "Copy response";

  return (
    <article>
      <strong>{message.role}:</strong>
      {isAssistant ? <MessageMarkdown content={message.content} /> : <p>{message.content}</p>}
      {isAssistant && evaluation ? <ScoreBadge evaluation={evaluation} /> : null}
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
    </article>
  );
}
