export type Role = "user" | "assistant";

export type ServerEvent =
  | { type: "conversation"; conversation_id: string; v?: string }
  | { type: "ack"; run_id: string; conversation_id: string; v?: string }
  | { type: "token"; run_id: string; conversation_id: string; token: string; v?: string }
  | { type: "done"; run_id: string; conversation_id: string; v?: string }
  | { type: "cancelled"; run_id: string; conversation_id?: string; v?: string }
  | {
      type: "upload_status";
      conversation_id: string;
      document_id: string;
      filename: string;
      status: "uploading" | "processing" | "ready" | "failed";
      message?: string | null;
      v?: string;
    }
  | {
      type: "document_detached";
      conversation_id: string;
      document_id: string;
      filename: string;
      v?: string;
    }
  | {
      type: "plan_ready";
      run_id: string;
      conversation_id: string;
      steps: Array<{ step_id: string; agent_role: string; goal: string; tool_hints: string[] }>;
      v?: string;
    }
  | {
      type: "plan_step_status";
      run_id: string;
      conversation_id: string;
      step_id: string;
      agent_role: string;
      status: "queued" | "running" | "completed" | "failed";
      v?: string;
    }
  | {
      type: "evaluation_completed";
      run_id: string;
      conversation_id: string;
      available: boolean;
      score?: number | null;
      confidence?: number | null;
      band: "strong" | "adequate" | "weak" | "unavailable";
      rationale: string;
      subscores?: Record<string, number>;
      error_code?: string | null;
      v?: string;
    }
  | {
      type: "strategy_updated";
      run_id: string;
      conversation_id: string;
      from_version: number;
      to_version: number;
      reason: string;
      changed_fields: Array<{ field: string; before?: unknown; after?: unknown }>;
      updated_at?: string;
      v?: string;
    }
  | { type: "error"; message: string; run_id?: string | null; conversation_id?: string | null; v?: string };

export type EventHandler = (event: ServerEvent) => void;

export interface ChatTransport {
  connect(): void;
  onEvent(handler: EventHandler): () => void;
  send(content: string, conversationId?: string): void;
  cancel(runId: string): void;
  newConversation(): void;
}

type OutboundMessage =
  | { type: "send"; content: string; conversation_id?: string }
  | { type: "cancel"; run_id: string }
  | { type: "new_conversation" };

function getDefaultWsUrl(): string {
  if (typeof window === "undefined") {
    return "ws://localhost:8000/ws/chat";
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/chat`;
}

function isServerEvent(value: unknown): value is ServerEvent {
  if (!value || typeof value !== "object") {
    return false;
  }
  const kind = (value as { type?: unknown }).type;
  return typeof kind === "string";
}

export function createWsClient(): ChatTransport {
  const listeners = new Set<EventHandler>();
  const queue: OutboundMessage[] = [];
  let socket: WebSocket | null = null;
  let reconnectAttempts = 0;
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  let closedByClient = false;
  const wsUrl = getDefaultWsUrl();

  const flushQueue = (): void => {
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      return;
    }
    while (queue.length > 0) {
      socket.send(JSON.stringify(queue.shift()));
    }
  };

  const scheduleReconnect = (): void => {
    if (closedByClient || reconnectTimer) {
      return;
    }
    const backoffMs = Math.min(1000 * 2 ** reconnectAttempts, 5000);
    reconnectAttempts += 1;
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      connect();
    }, backoffMs);
  };

  const connect = (): void => {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
      return;
    }
    closedByClient = false;
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      reconnectAttempts = 0;
      flushQueue();
    };

    socket.onmessage = (event: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(event.data) as unknown;
        if (!isServerEvent(parsed)) {
          return;
        }
        for (const listener of listeners) {
          listener(parsed);
        }
      } catch {
        // Ignore malformed payloads from the transport channel.
      }
    };

    socket.onclose = () => {
      socket = null;
      scheduleReconnect();
    };

    socket.onerror = () => {
      // Reconnect is triggered by close; no-op here.
    };
  };

  const sendOrQueue = (payload: OutboundMessage): void => {
    queue.push(payload);
    connect();
    flushQueue();
  };

  return {
    connect,
    onEvent(handler) {
      listeners.add(handler);
      return () => {
        listeners.delete(handler);
      };
    },
    send(content, conversationId) {
      sendOrQueue({ type: "send", content, conversation_id: conversationId });
    },
    cancel(runId) {
      sendOrQueue({ type: "cancel", run_id: runId });
    },
    newConversation() {
      sendOrQueue({ type: "new_conversation" });
    }
  };
}
