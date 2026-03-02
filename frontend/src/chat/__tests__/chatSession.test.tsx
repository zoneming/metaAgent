import { act, renderHook, waitFor } from "@testing-library/react";

import { useChatSession } from "../useChatSession";
import type { ChatTransport, ServerEvent } from "../../protocol/wsClient";

class MockTransport implements ChatTransport {
  private handlers: Array<(event: ServerEvent) => void> = [];
  public sends: Array<{ content: string; conversationId?: string }> = [];
  public cancels: string[] = [];
  public newConversationCount = 0;

  connect(): void {}

  onEvent(handler: (event: ServerEvent) => void): () => void {
    this.handlers.push(handler);
    return () => {
      this.handlers = this.handlers.filter((entry) => entry !== handler);
    };
  }

  send(content: string, conversationId?: string): void {
    this.sends.push({ content, conversationId });
  }

  cancel(runId: string): void {
    this.cancels.push(runId);
  }

  newConversation(): void {
    this.newConversationCount += 1;
  }

  emit(event: ServerEvent): void {
    for (const handler of this.handlers) {
      handler(event);
    }
  }
}

describe("useChatSession", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("appends user text immediately and accumulates assistant tokens", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-1" });
      result.current.send("hello world");
    });

    expect(result.current.messages[0]).toMatchObject({ role: "user", content: "hello world" });
    expect(transport.sends).toHaveLength(1);
    expect(transport.sends[0]).toMatchObject({ content: "hello world" });
    expect(transport.sends[0].conversationId).toMatch(/^conv-/);

    act(() => {
      transport.emit({ type: "ack", run_id: "run-1", conversation_id: "conv-1" });
      transport.emit({ type: "token", run_id: "run-1", conversation_id: "conv-1", token: "Echo:" });
      transport.emit({ type: "token", run_id: "run-1", conversation_id: "conv-1", token: "hello" });
      transport.emit({ type: "done", run_id: "run-1", conversation_id: "conv-1" });
    });

    await waitFor(() => {
      expect(result.current.messages[result.current.messages.length - 1]).toMatchObject({
        role: "assistant",
        content: "Echo: hello"
      });
      expect(result.current.isStreaming).toBe(false);
      expect(result.current.activeRunId).toBeNull();
    });
  });

  it("transitions to idle when a run is cancelled", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-1" });
      result.current.send("cancel me");
      transport.emit({ type: "ack", run_id: "run-cancel", conversation_id: "conv-1" });
    });

    expect(result.current.isStreaming).toBe(true);
    expect(result.current.activeRunId).toBe("run-cancel");

    act(() => {
      transport.emit({ type: "cancelled", run_id: "run-cancel", conversation_id: "conv-1" });
    });

    await waitFor(() => {
      expect(result.current.isStreaming).toBe(false);
      expect(result.current.activeRunId).toBeNull();
    });
  });

  it("hydrates and resets persisted conversation state", async () => {
    const storageConversationId = "conv-persisted";
    window.localStorage.setItem("metaAgent.chat.activeConversationId", storageConversationId);
    window.localStorage.setItem(
      `metaAgent.chat.conversation:${storageConversationId}`,
      JSON.stringify({
        messages: [{ id: "msg-persisted", role: "assistant", content: "persisted reply" }]
      })
    );
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    await waitFor(() => {
      expect(result.current.conversationId).toBe(storageConversationId);
      expect(result.current.messages).toHaveLength(1);
      expect(result.current.messages[0]).toMatchObject({ content: "persisted reply" });
    });

    act(() => {
      result.current.newConversation();
    });

    await waitFor(() => {
      expect(result.current.conversationId).not.toBe(storageConversationId);
      expect(result.current.messages).toHaveLength(0);
      expect(result.current.isStreaming).toBe(false);
      expect(result.current.activeRunId).toBeNull();
    });

    expect(window.localStorage.getItem(`metaAgent.chat.conversation:${storageConversationId}`)).toBeNull();
    expect(transport.newConversationCount).toBe(1);
    expect(transport.cancels).toEqual([]);
  });

  it("sends cancel to transport when stop is triggered for active run", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-stop" });
      result.current.send("please stop");
      transport.emit({ type: "ack", run_id: "run-stop", conversation_id: "conv-stop" });
      result.current.stop();
    });

    await waitFor(() => {
      expect(result.current.isStreaming).toBe(false);
      expect(result.current.activeRunId).toBeNull();
      expect(transport.cancels).toEqual(["run-stop"]);
    });
  });

  it("does not send cancel when stop is triggered without active run", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      result.current.stop();
    });

    await waitFor(() => {
      expect(result.current.isStreaming).toBe(false);
      expect(result.current.activeRunId).toBeNull();
      expect(transport.cancels).toHaveLength(0);
    });
  });
});
