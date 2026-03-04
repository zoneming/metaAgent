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

class MockUploadApi {
  public uploads: Array<{ conversationId: string; filename: string }> = [];
  public detaches: Array<{ conversationId: string; documentId: string }> = [];
  public shouldFailUpload = false;

  async uploadPdf(
    conversationId: string,
    file: File
  ): Promise<{ conversation_id: string; document_id: string; filename: string; status: string }> {
    this.uploads.push({ conversationId, filename: file.name });
    if (this.shouldFailUpload) {
      throw new Error("Upload failed. Please try again.");
    }
    return {
      conversation_id: conversationId,
      document_id: `doc-${this.uploads.length}`,
      filename: file.name,
      status: "ready"
    };
  }

  async detachDocument(conversationId: string, documentId: string): Promise<{ detached: boolean }> {
    this.detaches.push({ conversationId, documentId });
    return { detached: true };
  }
}

class MockFeedbackApi {
  public submissions: Array<{
    conversation_id: string;
    run_id?: string;
    feedback_type: string;
    note?: string;
    source_url?: string;
  }> = [];
  public shouldFail = false;

  async submitFeedback(payload: {
    conversation_id: string;
    run_id?: string;
    feedback_type: string;
    note?: string;
    source_url?: string;
  }): Promise<{ feedback_id: number; created_at?: string }> {
    this.submissions.push(payload);
    if (this.shouldFail) {
      throw new Error("feedback rejected");
    }
    return { feedback_id: this.submissions.length, created_at: "2026-03-03T00:00:00Z" };
  }
}

class MockExportApi {
  public exports: string[] = [];
  public shouldFail = false;

  async exportConversation(conversationId: string): Promise<Blob> {
    this.exports.push(conversationId);
    if (this.shouldFail) {
      throw new Error("Export failed. Please try again.");
    }
    return new Blob(["%PDF-1.4\nstub"], { type: "application/pdf" });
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

  it("creates upload entry on attach and tracks lifecycle transitions from events", async () => {
    const transport = new MockTransport();
    const uploadApi = new MockUploadApi();
    const { result } = renderHook(() => useChatSession(transport, uploadApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-upload" });
      transport.emit({
        type: "upload_status",
        conversation_id: "conv-upload",
        document_id: "doc-1",
        filename: "evidence.pdf",
        status: "uploading"
      });
      transport.emit({
        type: "upload_status",
        conversation_id: "conv-upload",
        document_id: "doc-1",
        filename: "evidence.pdf",
        status: "processing"
      });
      transport.emit({
        type: "upload_status",
        conversation_id: "conv-upload",
        document_id: "doc-1",
        filename: "evidence.pdf",
        status: "ready"
      });
    });

    await waitFor(() => {
      expect(result.current.uploads).toHaveLength(1);
      expect(result.current.uploads[0]).toMatchObject({
        documentId: "doc-1",
        filename: "evidence.pdf",
        status: "ready",
        active: true
      });
      expect(
        result.current.messages.some((message) =>
          message.content.includes("Document \"evidence.pdf\" is ready for Q&A. Grounding is active.")
        )
      ).toBe(true);
    });
  });

  it("calls upload api when attach is triggered", async () => {
    const transport = new MockTransport();
    const uploadApi = new MockUploadApi();
    const { result } = renderHook(() => useChatSession(transport, uploadApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-attach" });
    });

    const file = new File(["pdf"], "report.pdf", { type: "application/pdf" });
    await act(async () => {
      await result.current.attachFile(file);
    });

    await waitFor(() => {
      expect(uploadApi.uploads).toEqual([{ conversationId: "conv-attach", filename: "report.pdf" }]);
      expect(result.current.uploads[0]).toMatchObject({
        filename: "report.pdf",
        status: "ready"
      });
    });
  });

  it("stores failed upload state for retry/re-upload UI", async () => {
    const transport = new MockTransport();
    const uploadApi = new MockUploadApi();
    uploadApi.shouldFailUpload = true;
    const { result } = renderHook(() => useChatSession(transport, uploadApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-fail" });
    });

    const file = new File(["bad"], "broken.pdf", { type: "application/pdf" });
    await act(async () => {
      await result.current.attachFile(file);
    });

    await waitFor(() => {
      expect(result.current.uploads).toHaveLength(1);
      expect(result.current.uploads[0]).toMatchObject({
        filename: "broken.pdf",
        status: "failed",
        active: false,
        message: "Upload failed. Please try again."
      });
    });
  });

  it("updates upload entry as detached from API action and detached event", async () => {
    const transport = new MockTransport();
    const uploadApi = new MockUploadApi();
    const { result } = renderHook(() => useChatSession(transport, uploadApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-detach" });
      transport.emit({
        type: "upload_status",
        conversation_id: "conv-detach",
        document_id: "doc-detach",
        filename: "detach.pdf",
        status: "ready"
      });
    });

    await act(async () => {
      await result.current.detachDocument("doc-detach");
    });

    act(() => {
      transport.emit({
        type: "document_detached",
        conversation_id: "conv-detach",
        document_id: "doc-detach",
        filename: "detach.pdf"
      });
    });

    await waitFor(() => {
      expect(uploadApi.detaches).toEqual([{ conversationId: "conv-detach", documentId: "doc-detach" }]);
      expect(result.current.uploads[0]).toMatchObject({
        documentId: "doc-detach",
        status: "detached",
        active: false
      });
    });
  });

  describe("plan status", () => {
    it("stores plan metadata and step status transitions for active run", async () => {
      const transport = new MockTransport();
      const { result } = renderHook(() => useChatSession(transport));

      act(() => {
        transport.emit({ type: "conversation", conversation_id: "conv-plan" });
        transport.emit({ type: "ack", run_id: "run-plan", conversation_id: "conv-plan" });
        transport.emit({
          type: "plan_ready",
          run_id: "run-plan",
          conversation_id: "conv-plan",
          steps: [
            { step_id: "step-1", goal: "Classify", agent_role: "classifier", tool_hints: [] },
            { step_id: "step-2", goal: "Plan", agent_role: "planner", tool_hints: ["search"] }
          ]
        });
        transport.emit({
          type: "plan_step_status",
          run_id: "run-plan",
          conversation_id: "conv-plan",
          step_id: "step-1",
          agent_role: "classifier",
          status: "queued"
        });
        transport.emit({
          type: "plan_step_status",
          run_id: "run-plan",
          conversation_id: "conv-plan",
          step_id: "step-1",
          agent_role: "classifier",
          status: "running"
        });
        transport.emit({
          type: "plan_step_status",
          run_id: "run-plan",
          conversation_id: "conv-plan",
          step_id: "step-1",
          agent_role: "classifier",
          status: "completed"
        });
        transport.emit({
          type: "plan_step_status",
          run_id: "run-plan",
          conversation_id: "conv-plan",
          step_id: "step-2",
          agent_role: "planner",
          status: "failed"
        });
      });

      await waitFor(() => {
        expect(result.current.activePlan?.runId).toBe("run-plan");
        expect(result.current.activePlan?.steps).toHaveLength(2);
        expect(result.current.stepStatusById["step-1"]?.status).toBe("completed");
        expect(result.current.stepStatusById["step-2"]?.status).toBe("failed");
      });
    });

    it("ignores stale run plan updates once a newer run becomes active", async () => {
      const transport = new MockTransport();
      const { result } = renderHook(() => useChatSession(transport));

      act(() => {
        transport.emit({ type: "conversation", conversation_id: "conv-stale" });
        transport.emit({ type: "ack", run_id: "run-old", conversation_id: "conv-stale" });
        transport.emit({
          type: "plan_ready",
          run_id: "run-old",
          conversation_id: "conv-stale",
          steps: [{ step_id: "old-step", goal: "Old", agent_role: "planner", tool_hints: [] }]
        });
        transport.emit({ type: "ack", run_id: "run-new", conversation_id: "conv-stale" });
        transport.emit({
          type: "plan_ready",
          run_id: "run-new",
          conversation_id: "conv-stale",
          steps: [{ step_id: "new-step", goal: "New", agent_role: "executor", tool_hints: [] }]
        });
        transport.emit({
          type: "plan_step_status",
          run_id: "run-new",
          conversation_id: "conv-stale",
          step_id: "new-step",
          agent_role: "executor",
          status: "running"
        });
        transport.emit({
          type: "plan_step_status",
          run_id: "run-old",
          conversation_id: "conv-stale",
          step_id: "old-step",
          agent_role: "planner",
          status: "failed"
        });
      });

      await waitFor(() => {
        expect(result.current.activePlan?.runId).toBe("run-new");
        expect(result.current.activePlan?.steps).toHaveLength(1);
        expect(result.current.activePlan?.steps[0]?.stepId).toBe("new-step");
        expect(result.current.stepStatusById["new-step"]?.status).toBe("running");
        expect(result.current.stepStatusById["old-step"]).toBeUndefined();
      });
    });
  });

  it("stores evaluation_completed by run id for scored and unavailable outcomes", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-eval" });
      transport.emit({ type: "ack", run_id: "run-a", conversation_id: "conv-eval" });
      transport.emit({ type: "ack", run_id: "run-b", conversation_id: "conv-eval" });
      transport.emit({
        type: "evaluation_completed",
        run_id: "run-a",
        conversation_id: "conv-eval",
        available: true,
        score: 0.82,
        confidence: 0.91,
        band: "strong",
        rationale: "Strong answer",
        subscores: { accuracy: 0.85 }
      });
      transport.emit({
        type: "evaluation_completed",
        run_id: "run-b",
        conversation_id: "conv-eval",
        available: false,
        score: null,
        confidence: null,
        band: "unavailable",
        rationale: "Evaluation unavailable",
        subscores: {},
        error_code: "evaluation_unavailable"
      });
    });

    await waitFor(() => {
      expect(result.current.evaluationByRunId["run-a"]).toMatchObject({
        available: true,
        score: 0.82,
        confidence: 0.91,
        band: "strong"
      });
      expect(result.current.evaluationByRunId["run-b"]).toMatchObject({
        available: false,
        score: null,
        confidence: null,
        band: "unavailable",
        errorCode: "evaluation_unavailable"
      });
    });
  });

  it("stores strategy_updated metadata by run id for transparency UI", async () => {
    const transport = new MockTransport();
    const { result } = renderHook(() => useChatSession(transport));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-strategy" });
      transport.emit({
        type: "strategy_updated",
        run_id: "run-strategy",
        conversation_id: "conv-strategy",
        from_version: 2,
        to_version: 3,
        reason: "model upgrade",
        changed_fields: [{ field: "planner_model", before: "gpt-4o-mini", after: "gpt-4.1" }],
        updated_at: "2026-03-03T00:00:00Z"
      });
    });

    await waitFor(() => {
      expect(result.current.strategyUpdateByRunId["run-strategy"]).toMatchObject({
        fromVersion: 2,
        toVersion: 3,
        reason: "model upgrade"
      });
    });
  });

  it("tracks feedback submission state and errors deterministically", async () => {
    const transport = new MockTransport();
    const feedbackApi = new MockFeedbackApi();
    const { result } = renderHook(() => useChatSession(transport, undefined, feedbackApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-feedback" });
    });

    await act(async () => {
      await result.current.submitFeedback({
        feedbackType: "answer_incorrect",
        runId: "run-feedback",
        conversationId: "conv-feedback",
        sourceUrl: "https://example.com/source"
      });
    });

    await waitFor(() => {
      expect(result.current.feedbackByRunId["run-feedback"]).toMatchObject({
        status: "submitted"
      });
      expect(feedbackApi.submissions).toEqual([
        {
          conversation_id: "conv-feedback",
          run_id: "run-feedback",
          feedback_type: "answer_incorrect",
          note: undefined,
          source_url: "https://example.com/source"
        }
      ]);
    });
  });

  it("stores feedback error state when submission fails", async () => {
    const transport = new MockTransport();
    const feedbackApi = new MockFeedbackApi();
    feedbackApi.shouldFail = true;
    const { result } = renderHook(() => useChatSession(transport, undefined, feedbackApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-feedback-error" });
    });

    await act(async () => {
      await result.current.submitFeedback({
        feedbackType: "missed_user_constraint",
        runId: "run-feedback-error",
        conversationId: "conv-feedback-error"
      });
    });

    await waitFor(() => {
      expect(result.current.feedbackByRunId["run-feedback-error"]).toMatchObject({
        status: "error",
        error: "feedback rejected"
      });
    });
  });

  it("exports active conversation pdf without mutating message history", async () => {
    const transport = new MockTransport();
    const exportApi = new MockExportApi();
    const hadCreateObjectUrl = "createObjectURL" in URL;
    const hadRevokeObjectUrl = "revokeObjectURL" in URL;
    if (!hadCreateObjectUrl) {
      Object.defineProperty(URL, "createObjectURL", {
        writable: true,
        value: (_blob: Blob) => "blob:placeholder"
      });
    }
    if (!hadRevokeObjectUrl) {
      Object.defineProperty(URL, "revokeObjectURL", {
        writable: true,
        value: (_url: string) => {}
      });
    }
    const createObjectUrl = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:export");
    const revokeObjectUrl = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    const click = vi.fn();
    const originalCreateElement = document.createElement.bind(document);
    const createElementSpy = vi.spyOn(document, "createElement").mockImplementation((tagName: string) => {
      if (tagName === "a") {
        return {
          href: "",
          download: "",
          click
        } as unknown as HTMLAnchorElement;
      }
      return originalCreateElement(tagName);
    });
    const { result } = renderHook(() => useChatSession(transport, undefined, undefined, exportApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-export" });
      result.current.send("export this");
      transport.emit({ type: "ack", run_id: "run-export", conversation_id: "conv-export" });
      transport.emit({ type: "token", run_id: "run-export", conversation_id: "conv-export", token: "ready" });
      transport.emit({ type: "done", run_id: "run-export", conversation_id: "conv-export" });
    });

    const before = JSON.stringify(result.current.messages);
    await act(async () => {
      await result.current.exportConversation();
    });

    await waitFor(() => {
      expect(exportApi.exports).toEqual(["conv-export"]);
      expect(createObjectUrl).toHaveBeenCalledTimes(1);
      expect(click).toHaveBeenCalledTimes(1);
      expect(revokeObjectUrl).toHaveBeenCalledWith("blob:export");
      expect(JSON.stringify(result.current.messages)).toBe(before);
    });

    createObjectUrl.mockRestore();
    revokeObjectUrl.mockRestore();
    if (!hadCreateObjectUrl) {
      Object.defineProperty(URL, "createObjectURL", { value: undefined });
    }
    if (!hadRevokeObjectUrl) {
      Object.defineProperty(URL, "revokeObjectURL", { value: undefined });
    }
    createElementSpy.mockRestore();
  });

  it("propagates export failures and preserves chat state", async () => {
    const transport = new MockTransport();
    const exportApi = new MockExportApi();
    exportApi.shouldFail = true;
    const { result } = renderHook(() => useChatSession(transport, undefined, undefined, exportApi));

    act(() => {
      transport.emit({ type: "conversation", conversation_id: "conv-export-fail" });
      result.current.send("keep history");
    });

    const before = JSON.stringify(result.current.messages);
    await expect(result.current.exportConversation()).rejects.toThrow("Export failed. Please try again.");
    expect(JSON.stringify(result.current.messages)).toBe(before);
    expect(exportApi.exports).toEqual(["conv-export-fail"]);
  });
});
