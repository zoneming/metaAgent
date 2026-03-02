import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChatApp } from "../../chat/ChatApp";
import { MessageBubble } from "../../chat/components/MessageBubble";
import { MessageMarkdown } from "../MessageMarkdown";
import type { ChatTransport, ServerEvent } from "../../protocol/wsClient";

class MockTransport implements ChatTransport {
  private handlers: Array<(event: ServerEvent) => void> = [];
  public cancels: string[] = [];
  public newConversationCount = 0;

  connect(): void {}

  onEvent(handler: (event: ServerEvent) => void): () => void {
    this.handlers.push(handler);
    return () => {
      this.handlers = this.handlers.filter((entry) => entry !== handler);
    };
  }

  send(): void {}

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

describe("markdown chat presentation", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders headings, lists, code blocks, and tables", () => {
    render(
      <MessageMarkdown
        content={`# Heading

- one
- two

\`\`\`ts
const value = 1;
\`\`\`

| colA | colB |
| --- | --- |
| a1 | b1 |`}
      />
    );

    expect(screen.getByRole("heading", { name: "Heading" })).toBeTruthy();
    expect(screen.getByText("one")).toBeTruthy();
    expect(screen.getByText("const value = 1;")).toBeTruthy();
    expect(screen.getByRole("table")).toBeTruthy();
    expect(screen.getByText("colA")).toBeTruthy();
  });

  it("renders sources links as clickable anchors and keeps inline markers visible", () => {
    render(
      <MessageMarkdown
        content={`Grounded claim [1].

Sources:
[1] (web) [Example](https://example.com/source)`}
      />
    );

    expect(screen.getByText("Grounded claim [1].")).toBeTruthy();
    const sourceLink = screen.getByRole("link", { name: "Example" });
    expect(sourceLink.getAttribute("href")).toBe("https://example.com/source");
  });

  it("copies assistant message content with success feedback", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });

    render(
      <MessageBubble
        message={{
          id: "assistant-1",
          role: "assistant",
          content: "assistant output"
        }}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Copy response" }));

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith("assistant output");
      expect(screen.getByRole("button", { name: "Copied" })).toBeTruthy();
    });
  });

  it("shows copy failure feedback when clipboard write fails", async () => {
    const writeText = vi.fn().mockRejectedValue(new Error("denied"));
    vi.stubGlobal("navigator", { clipboard: { writeText } });

    render(
      <MessageBubble
        message={{
          id: "assistant-2",
          role: "assistant",
          content: "assistant output"
        }}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Copy response" }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Copy failed" })).toBeTruthy();
    });
  });

  it("keeps stop and new-conversation controls wired to session actions", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    fireEvent.click(screen.getByRole("button", { name: "New Conversation" }));
    expect(transport.newConversationCount).toBe(1);

    expect(screen.getByRole("button", { name: "Stop" }).hasAttribute("disabled")).toBe(true);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-1" });
      transport.emit({ type: "ack", run_id: "run-1", conversation_id: "conv-1" });
    });

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Stop" }).hasAttribute("disabled")).toBe(false);
    });

    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    expect(transport.cancels).toEqual(["run-1"]);
  });
});
