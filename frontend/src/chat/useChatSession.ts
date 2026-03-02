import { useCallback, useEffect, useMemo, useState } from "react";

import { createWsClient, type ChatTransport } from "../protocol/wsClient";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  runId?: string;
};

export type ChatSessionState = {
  conversationId: string | null;
  messages: ChatMessage[];
  isStreaming: boolean;
  activeRunId: string | null;
  send: (text: string) => void;
  stop: () => void;
  newConversation: () => void;
};

type PersistedConversation = {
  messages: ChatMessage[];
};

type SessionStore = {
  conversationId: string | null;
  messages: ChatMessage[];
  isStreaming: boolean;
  activeRunId: string | null;
};

const ACTIVE_CONVERSATION_STORAGE_KEY = "metaAgent.chat.activeConversationId";
const CONVERSATION_STORAGE_PREFIX = "metaAgent.chat.conversation";

function createId(prefix: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

function getConversationStorageKey(conversationId: string): string {
  return `${CONVERSATION_STORAGE_PREFIX}:${conversationId}`;
}

function safeStorageGet(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeStorageSet(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Ignore storage write errors so chat interaction remains usable.
  }
}

function safeStorageRemove(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch {
    // Ignore storage remove errors so chat interaction remains usable.
  }
}

function appendToken(content: string, token: string): string {
  if (!content) {
    return token;
  }
  if (token.startsWith(" ") || content.endsWith(" ")) {
    return `${content}${token}`;
  }
  return `${content} ${token}`;
}

function loadConversation(conversationId: string): PersistedConversation | null {
  const raw = safeStorageGet(getConversationStorageKey(conversationId));
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as PersistedConversation;
    if (!Array.isArray(parsed.messages)) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

function hydrateInitialState(): SessionStore {
  const conversationId = safeStorageGet(ACTIVE_CONVERSATION_STORAGE_KEY);
  if (!conversationId) {
    return { conversationId: null, messages: [], isStreaming: false, activeRunId: null };
  }
  const persisted = loadConversation(conversationId);
  return {
    conversationId,
    messages: persisted?.messages ?? [],
    isStreaming: false,
    activeRunId: null
  };
}

export function useChatSession(transportOverride?: ChatTransport): ChatSessionState {
  const transport = useMemo(() => transportOverride ?? createWsClient(), [transportOverride]);
  const [state, setState] = useState<SessionStore>(() => hydrateInitialState());

  useEffect(() => {
    transport.connect();
    return transport.onEvent((event) => {
      setState((previous) => {
        if (event.type === "conversation") {
          const persisted = loadConversation(event.conversation_id);
          return {
            ...previous,
            conversationId: event.conversation_id,
            messages: persisted?.messages ?? previous.messages
          };
        }

        if (event.type === "ack") {
          const hasAssistant = previous.messages.some(
            (message) => message.role === "assistant" && message.runId === event.run_id
          );
          return {
            ...previous,
            conversationId: event.conversation_id,
            isStreaming: true,
            activeRunId: event.run_id,
            messages: hasAssistant
              ? previous.messages
              : [
                  ...previous.messages,
                  { id: createId("msg"), role: "assistant", content: "", runId: event.run_id }
                ]
          };
        }

        if (event.type === "token") {
          let didAppend = false;
          const nextMessages = previous.messages.map((message) => {
            if (message.role === "assistant" && message.runId === event.run_id) {
              didAppend = true;
              return { ...message, content: appendToken(message.content, event.token) };
            }
            return message;
          });

          return {
            ...previous,
            conversationId: event.conversation_id,
            isStreaming: true,
            activeRunId: event.run_id,
            messages: didAppend
              ? nextMessages
              : [
                  ...previous.messages,
                  { id: createId("msg"), role: "assistant", content: event.token, runId: event.run_id }
                ]
          };
        }

        if (event.type === "done" || event.type === "cancelled") {
          if (previous.activeRunId && event.run_id !== previous.activeRunId) {
            return previous;
          }
          return {
            ...previous,
            conversationId: event.conversation_id ?? previous.conversationId,
            isStreaming: false,
            activeRunId: null
          };
        }

        return previous;
      });
    });
  }, [transport]);

  useEffect(() => {
    if (!state.conversationId) {
      return;
    }
    safeStorageSet(ACTIVE_CONVERSATION_STORAGE_KEY, state.conversationId);
    safeStorageSet(
      getConversationStorageKey(state.conversationId),
      JSON.stringify({ messages: state.messages } satisfies PersistedConversation)
    );
  }, [state.conversationId, state.messages]);

  const send = useCallback(
    (text: string) => {
      const content = text.trim();
      if (!content) {
        return;
      }
      let nextConversationId = state.conversationId ?? createId("conv");
      setState((previous) => {
        nextConversationId = previous.conversationId ?? createId("conv");
        return {
          ...previous,
          conversationId: nextConversationId,
          isStreaming: true,
          messages: [...previous.messages, { id: createId("msg"), role: "user", content }]
        };
      });
      transport.send(content, nextConversationId);
    },
    [state.conversationId, transport]
  );

  const stop = useCallback(() => {
    setState((previous) => {
      if (previous.activeRunId) {
        transport.cancel(previous.activeRunId);
      }
      return {
        ...previous,
        isStreaming: false,
        activeRunId: null
      };
    });
  }, [transport]);

  const newConversation = useCallback(() => {
    setState((previous) => {
      if (previous.activeRunId) {
        transport.cancel(previous.activeRunId);
      }
      if (previous.conversationId) {
        safeStorageRemove(getConversationStorageKey(previous.conversationId));
      }
      const nextConversationId = createId("conv");
      safeStorageSet(ACTIVE_CONVERSATION_STORAGE_KEY, nextConversationId);
      transport.newConversation();
      return {
        conversationId: nextConversationId,
        messages: [],
        isStreaming: false,
        activeRunId: null
      };
    });
  }, [transport]);

  return {
    conversationId: state.conversationId,
    messages: state.messages,
    isStreaming: state.isStreaming,
    activeRunId: state.activeRunId,
    send,
    stop,
    newConversation
  };
}
