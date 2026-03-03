import { act, render, screen, waitFor } from "@testing-library/react";

import { ChatApp } from "../ChatApp";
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

describe("chat transparency ui", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders plan timeline with agent label before execution starts", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-1" });
      transport.emit({ type: "ack", run_id: "run-1", conversation_id: "conv-1" });
      transport.emit({
        type: "plan_ready",
        run_id: "run-1",
        conversation_id: "conv-1",
        steps: [
          { step_id: "step-1", goal: "Classify request", agent_role: "classifier", tool_hints: [] },
          { step_id: "step-2", goal: "Build plan", agent_role: "planner", tool_hints: [] }
        ]
      });
    });

    await waitFor(() => {
      expect(screen.getByRole("region", { name: "plan timeline" })).toBeTruthy();
      expect(screen.getAllByText("Classify request").length).toBeGreaterThanOrEqual(1);
      expect(screen.getAllByText("Build plan").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText("classifier")).toBeTruthy();
      expect(screen.getByText("planner")).toBeTruthy();
      expect(screen.getAllByText(/Agent label:/i)).toHaveLength(2);
    });
  });

  it("updates run progress badges as step events stream", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-2" });
      transport.emit({ type: "ack", run_id: "run-2", conversation_id: "conv-2" });
      transport.emit({
        type: "plan_ready",
        run_id: "run-2",
        conversation_id: "conv-2",
        steps: [{ step_id: "step-a", goal: "Execute step", agent_role: "executor", tool_hints: [] }]
      });
      transport.emit({
        type: "plan_step_status",
        run_id: "run-2",
        conversation_id: "conv-2",
        step_id: "step-a",
        agent_role: "executor",
        status: "running"
      });
      transport.emit({
        type: "plan_step_status",
        run_id: "run-2",
        conversation_id: "conv-2",
        step_id: "step-a",
        agent_role: "executor",
        status: "completed"
      });
    });

    await waitFor(() => {
      expect(screen.getByRole("region", { name: "run progress" })).toBeTruthy();
      expect(screen.getByTestId("step-status-step-a").textContent).toBe("completed");
    });
  });

  it("keeps UI stable when no plan timeline events arrive", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-3" });
      transport.emit({ type: "ack", run_id: "run-3", conversation_id: "conv-3" });
    });

    await waitFor(() => {
      expect(screen.queryByRole("region", { name: "plan timeline" })).toBeNull();
      expect(screen.queryByRole("region", { name: "run progress" })).toBeNull();
    });
  });

  it("renders score badge on matching assistant message after evaluation completion", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-4" });
      transport.emit({ type: "ack", run_id: "run-4", conversation_id: "conv-4" });
      transport.emit({ type: "token", run_id: "run-4", conversation_id: "conv-4", token: "Answer" });
      transport.emit({
        type: "evaluation_completed",
        run_id: "run-4",
        conversation_id: "conv-4",
        available: true,
        score: 0.78,
        confidence: 0.67,
        band: "adequate",
        rationale: "Adequate",
        subscores: { grounding: 0.72 }
      });
      transport.emit({ type: "done", run_id: "run-4", conversation_id: "conv-4" });
    });

    await waitFor(() => {
      expect(screen.getByTestId("score-badge").textContent).toContain("Score: 78%");
      expect(screen.getByTestId("score-badge").textContent).toContain("Confidence: 67%");
    });
  });

  it("renders unavailable score badge state when evaluation is unavailable", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-5" });
      transport.emit({ type: "ack", run_id: "run-5", conversation_id: "conv-5" });
      transport.emit({ type: "token", run_id: "run-5", conversation_id: "conv-5", token: "Answer" });
      transport.emit({
        type: "evaluation_completed",
        run_id: "run-5",
        conversation_id: "conv-5",
        available: false,
        score: null,
        confidence: null,
        band: "unavailable",
        rationale: "Unavailable",
        subscores: {},
        error_code: "evaluation_unavailable"
      });
      transport.emit({ type: "done", run_id: "run-5", conversation_id: "conv-5" });
    });

    await waitFor(() => {
      expect(screen.getByTestId("score-badge-unavailable").textContent).toContain("unavailable");
    });
  });

  it("renders feedback actions for assistant messages and posts correction payload with run context", async () => {
    const transport = new MockTransport();
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ feedback_id: 1 })
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-feedback" });
      transport.emit({ type: "ack", run_id: "run-feedback", conversation_id: "conv-feedback" });
      transport.emit({ type: "token", run_id: "run-feedback", conversation_id: "conv-feedback", token: "Answer" });
      transport.emit({ type: "done", run_id: "run-feedback", conversation_id: "conv-feedback" });
    });

    await waitFor(() => {
      expect(screen.getByTestId("feedback-action-answer_incorrect")).toBeTruthy();
    });

    act(() => {
      screen.getByTestId("feedback-action-answer_incorrect").dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/feedback",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            conversation_id: "conv-feedback",
            run_id: "run-feedback",
            feedback_type: "answer_incorrect"
          })
        })
      );
    });
  });

  it("shows evolution badge only after strategy_updated event arrives", async () => {
    const transport = new MockTransport();
    render(<ChatApp transport={transport} />);

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-evolve" });
      transport.emit({ type: "ack", run_id: "run-evolve", conversation_id: "conv-evolve" });
      transport.emit({ type: "token", run_id: "run-evolve", conversation_id: "conv-evolve", token: "Answer" });
      transport.emit({ type: "done", run_id: "run-evolve", conversation_id: "conv-evolve" });
    });

    await waitFor(() => {
      expect(screen.queryByTestId("evolution-badge")).toBeNull();
    });

    act(() => {
      transport.emit({
        type: "strategy_updated",
        run_id: "run-evolve",
        conversation_id: "conv-evolve",
        from_version: 1,
        to_version: 2,
        reason: "quality regression",
        changed_fields: [{ field: "planner_model", before: "gpt-4o-mini", after: "gpt-4.1" }],
        updated_at: "2026-03-03T00:00:00Z"
      });
    });

    await waitFor(() => {
      expect(screen.getByTestId("evolution-badge").textContent).toContain("v1 -> v2");
      expect(screen.getByTestId("evolution-badge").textContent).toContain("planner_model");
    });
  });
});
