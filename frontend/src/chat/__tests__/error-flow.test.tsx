import React from "react";
import { act, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ChatApp } from "../ChatApp";
import { getErrorMessage } from "../errorMessages";
import type { ChatTransport, ServerEvent } from "../../protocol/wsClient";

class MockTransport implements ChatTransport {
  private handlers: Array<(event: ServerEvent) => void> = [];

  connect(): void {}

  onEvent(handler: (event: ServerEvent) => void): () => void {
    this.handlers.push(handler);
    return () => {
      this.handlers = this.handlers.filter((entry) => entry !== handler);
    };
  }

  send(): void {}

  cancel(): void {}

  newConversation(): void {}

  emit(event: ServerEvent): void {
    for (const handler of this.handlers) {
      handler(event);
    }
  }
}

describe("chat error mapping flow", () => {
  it("maps known normalized codes to actionable copy", () => {
    expect(getErrorMessage({ code: "rate_limited", retryAfterSec: 12 })).toContain("12");
    expect(getErrorMessage({ code: "validation_failed" }).toLowerCase()).toContain("check");
  });

  it("falls back to safe generic copy for unknown errors", () => {
    expect(getErrorMessage({ code: "unknown_code", retryAfterSec: 5 })).toBe(
      "Something went wrong. Please try again."
    );
  });

  it("renders mapped user-safe error copy and redacts backend details", () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({
        type: "error",
        message: "Internal stack trace details",
        run_id: "run-1",
        conversation_id: "conv-1",
        code: "rate_limited",
        retry_after_sec: 45,
        details: { stack: "traceback line 1" }
      } as ServerEvent);
    });

    const alert = screen.getByRole("alert");
    expect(alert.textContent).toContain("45");
    expect(alert.textContent).not.toContain("stack trace");
    expect(alert.textContent).not.toContain("traceback line 1");
  });

  it("renders generic fallback for unknown error code without raw backend message", () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({
        type: "error",
        message: "database exploded at db.py:31",
        run_id: "run-2",
        conversation_id: "conv-2",
        code: "totally_unknown",
        details: { trace_id: "trace-2" }
      } as ServerEvent);
    });

    const alert = screen.getByRole("alert");
    expect(alert.textContent).toBe("Something went wrong. Please try again.");
    expect(alert.textContent).not.toContain("database exploded");
    expect(alert.textContent).not.toContain("trace-2");
  });
});
