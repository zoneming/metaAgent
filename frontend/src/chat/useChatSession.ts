import { useCallback, useEffect, useMemo, useState } from "react";

import { createWsClient, type ChatTransport } from "../protocol/wsClient";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  runId?: string;
};

export type PlanStepStatus = "queued" | "running" | "completed" | "failed";

export type RunPlanStep = {
  stepId: string;
  agentRole: string;
  goal: string;
  toolHints: string[];
};

export type RunPlan = {
  runId: string;
  conversationId: string;
  steps: RunPlanStep[];
};

export type RunStepStatus = {
  runId: string;
  conversationId: string;
  stepId: string;
  agentRole: string;
  status: PlanStepStatus;
};

export type RunEvaluation = {
  runId: string;
  conversationId: string;
  available: boolean;
  score: number | null;
  confidence: number | null;
  band: "strong" | "adequate" | "weak" | "unavailable";
  rationale: string;
  subscores: Record<string, number>;
  errorCode?: string | null;
};

export type DocumentUploadEntry = {
  documentId: string;
  filename: string;
  status: "uploading" | "processing" | "ready" | "failed" | "detached";
  message?: string;
  active: boolean;
};

type UploadApi = {
  uploadPdf: (
    conversationId: string,
    file: File
  ) => Promise<{ conversation_id: string; document_id: string; filename: string; status: string }>;
  detachDocument: (conversationId: string, documentId: string) => Promise<{ detached: boolean }>;
};

export type ChatSessionState = {
  conversationId: string | null;
  messages: ChatMessage[];
  uploads: DocumentUploadEntry[];
  isStreaming: boolean;
  activeRunId: string | null;
  activePlan: RunPlan | null;
  stepStatusById: Record<string, RunStepStatus>;
  evaluationByRunId: Record<string, RunEvaluation>;
  send: (text: string) => void;
  stop: () => void;
  newConversation: () => void;
  attachFile: (file: File) => Promise<void>;
  detachDocument: (documentId: string) => Promise<void>;
};

type PersistedConversation = {
  messages: ChatMessage[];
};

type SessionStore = {
  conversationId: string | null;
  messages: ChatMessage[];
  uploadsById: Record<string, DocumentUploadEntry>;
  isStreaming: boolean;
  activeRunId: string | null;
  planByRunId: Record<string, RunPlan>;
  stepStatusByRunId: Record<string, Record<string, RunStepStatus>>;
  evaluationByRunId: Record<string, RunEvaluation>;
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
    return {
      conversationId: null,
      messages: [],
      uploadsById: {},
      isStreaming: false,
      activeRunId: null,
      planByRunId: {},
      stepStatusByRunId: {},
      evaluationByRunId: {}
    };
  }
  const persisted = loadConversation(conversationId);
  return {
    conversationId,
    messages: persisted?.messages ?? [],
    uploadsById: {},
    isStreaming: false,
    activeRunId: null,
    planByRunId: {},
    stepStatusByRunId: {},
    evaluationByRunId: {}
  };
}

const defaultUploadApi: UploadApi = {
  async uploadPdf(conversationId, file) {
    const formData = new FormData();
    formData.append("conversation_id", conversationId);
    formData.append("file", file);

    const response = await fetch("/api/uploads", {
      method: "POST",
      body: formData
    });

    if (!response.ok) {
      const payload = (await response.json().catch(() => ({}))) as { detail?: string };
      throw new Error(payload.detail ?? "Upload failed. Please try again.");
    }

    return (await response.json()) as {
      conversation_id: string;
      document_id: string;
      filename: string;
      status: string;
    };
  },

  async detachDocument(conversationId, documentId) {
    const response = await fetch(`/api/uploads/${documentId}/detach`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ conversation_id: conversationId })
    });

    if (!response.ok) {
      return { detached: false };
    }

    return (await response.json()) as { detached: boolean };
  }
};

function ensureReadyMessage(messages: ChatMessage[], filename: string, documentId: string): ChatMessage[] {
  const marker = `Document "${filename}" is ready for Q&A. Grounding is active.`;
  if (messages.some((message) => message.content === marker)) {
    return messages;
  }
  return [...messages, { id: createId("msg"), role: "assistant", content: marker, runId: documentId }];
}

export function useChatSession(
  transportOverride?: ChatTransport,
  uploadApiOverride?: UploadApi
): ChatSessionState {
  const transport = useMemo(() => transportOverride ?? createWsClient(), [transportOverride]);
  const uploadApi = useMemo(() => uploadApiOverride ?? defaultUploadApi, [uploadApiOverride]);
  const [state, setState] = useState<SessionStore>(() => hydrateInitialState());

  useEffect(() => {
    transport.connect();
    return transport.onEvent((event) => {
      setState((previous) => {
        if (event.type === "conversation") {
          const persisted = loadConversation(event.conversation_id);
          const isSameConversation = previous.conversationId === event.conversation_id;
          return {
            ...previous,
            conversationId: event.conversation_id,
            messages: persisted?.messages ?? previous.messages,
            uploadsById: isSameConversation ? previous.uploadsById : {},
            isStreaming: isSameConversation ? previous.isStreaming : false,
            activeRunId: isSameConversation ? previous.activeRunId : null,
            planByRunId: isSameConversation ? previous.planByRunId : {},
            stepStatusByRunId: isSameConversation ? previous.stepStatusByRunId : {},
            evaluationByRunId: isSameConversation ? previous.evaluationByRunId : {}
          };
        }

        if (event.type === "upload_status") {
          const existing = previous.uploadsById[event.document_id];
          const nextStatus = event.status;
          const nextUploads = {
            ...previous.uploadsById,
            [event.document_id]: {
              documentId: event.document_id,
              filename: event.filename,
              status: nextStatus,
              message: event.message ?? undefined,
              active: nextStatus === "ready" || nextStatus === "processing" || nextStatus === "uploading"
            }
          };

          return {
            ...previous,
            conversationId: event.conversation_id,
            uploadsById: nextUploads,
            messages:
              nextStatus === "ready" && existing?.status !== "ready"
                ? ensureReadyMessage(previous.messages, event.filename, event.document_id)
                : previous.messages
          };
        }

        if (event.type === "document_detached") {
          const existing = previous.uploadsById[event.document_id];
          if (!existing) {
            return previous;
          }
          return {
            ...previous,
            uploadsById: {
              ...previous.uploadsById,
              [event.document_id]: {
                ...existing,
                status: "detached",
                active: false
              }
            }
          };
        }

        if (event.type === "plan_ready") {
          return {
            ...previous,
            conversationId: event.conversation_id,
            activeRunId: previous.activeRunId ?? event.run_id,
            planByRunId: {
              ...previous.planByRunId,
              [event.run_id]: {
                runId: event.run_id,
                conversationId: event.conversation_id,
                steps: event.steps.map((step) => ({
                  stepId: step.step_id,
                  agentRole: step.agent_role,
                  goal: step.goal,
                  toolHints: step.tool_hints
                }))
              }
            }
          };
        }

        if (event.type === "plan_step_status") {
          return {
            ...previous,
            conversationId: event.conversation_id,
            stepStatusByRunId: {
              ...previous.stepStatusByRunId,
              [event.run_id]: {
                ...(previous.stepStatusByRunId[event.run_id] ?? {}),
                [event.step_id]: {
                  runId: event.run_id,
                  conversationId: event.conversation_id,
                  stepId: event.step_id,
                  agentRole: event.agent_role,
                  status: event.status
                }
              }
            }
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

        if (event.type === "evaluation_completed") {
          return {
            ...previous,
            conversationId: event.conversation_id,
            evaluationByRunId: {
              ...previous.evaluationByRunId,
              [event.run_id]: {
                runId: event.run_id,
                conversationId: event.conversation_id,
                available: event.available,
                score: event.score ?? null,
                confidence: event.confidence ?? null,
                band: event.band,
                rationale: event.rationale,
                subscores: event.subscores ?? {},
                errorCode: event.error_code ?? null
              }
            }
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
          uploadsById: {},
          isStreaming: false,
          activeRunId: null,
          planByRunId: {},
          stepStatusByRunId: {},
          evaluationByRunId: {}
        };
      });
  }, [transport]);

  const attachFile = useCallback(
    async (file: File) => {
      const conversationId = state.conversationId ?? createId("conv");
      setState((previous) => ({
        ...previous,
        conversationId
      }));

      try {
        const result = await uploadApi.uploadPdf(conversationId, file);
        setState((previous) => {
          const existing = previous.uploadsById[result.document_id];
          const uploadsById = {
            ...previous.uploadsById,
            [result.document_id]: {
              documentId: result.document_id,
              filename: result.filename,
              status: "ready",
              active: true
            }
          };
          return {
            ...previous,
            conversationId: result.conversation_id,
            uploadsById,
            messages:
              existing?.status === "ready"
                ? previous.messages
                : ensureReadyMessage(previous.messages, result.filename, result.document_id)
          };
        });
      } catch (error) {
        const message = error instanceof Error ? error.message : "Upload failed. Please try again.";
        const documentId = createId("doc");
        setState((previous) => ({
          ...previous,
          uploadsById: {
            ...previous.uploadsById,
            [documentId]: {
              documentId,
              filename: file.name,
              status: "failed",
              message,
              active: false
            }
          }
        }));
      }
    },
    [state.conversationId, uploadApi]
  );

  const detachDocument = useCallback(
    async (documentId: string) => {
      if (!state.conversationId) {
        return;
      }

      const result = await uploadApi.detachDocument(state.conversationId, documentId);
      if (!result.detached) {
        return;
      }

      setState((previous) => {
        const existing = previous.uploadsById[documentId];
        if (!existing) {
          return previous;
        }
        return {
          ...previous,
          uploadsById: {
            ...previous.uploadsById,
            [documentId]: {
              ...existing,
              status: "detached",
              active: false
            }
          }
        };
      });
    },
    [state.conversationId, uploadApi]
  );

  return {
    conversationId: state.conversationId,
    messages: state.messages,
    uploads: Object.values(state.uploadsById),
    isStreaming: state.isStreaming,
    activeRunId: state.activeRunId,
    activePlan: state.activeRunId ? state.planByRunId[state.activeRunId] ?? null : null,
    stepStatusById: state.activeRunId ? state.stepStatusByRunId[state.activeRunId] ?? {} : {},
    evaluationByRunId: state.evaluationByRunId,
    send,
    stop,
    newConversation,
    attachFile,
    detachDocument
  };
}
