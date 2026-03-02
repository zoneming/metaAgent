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
  it("appends user text immediately and accumulates assistant tokens", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-1" });
      result.current.send("hello world");
    });

    expect(result.current.messages[0]).toMatchObject({ role: "user", content: "hello world" });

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
});
