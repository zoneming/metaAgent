import React from "react";

import type { FeedbackSubmissionState, FeedbackType } from "../useChatSession";

const FEEDBACK_OPTIONS: Array<{ type: FeedbackType; label: string }> = [
  { type: "source_unreliable", label: "Source unreliable" },
  { type: "answer_incorrect", label: "Answer incorrect" },
  { type: "missed_user_constraint", label: "Missed constraint" },
  { type: "good_result", label: "Good result" }
];

type FeedbackActionsProps = {
  state?: FeedbackSubmissionState;
  onSubmit: (feedbackType: FeedbackType) => void;
};

export function FeedbackActions({ state, onSubmit }: FeedbackActionsProps): React.JSX.Element {
  const isSubmitting = state?.status === "submitting";
  return (
    <section aria-label="feedback actions">
      {FEEDBACK_OPTIONS.map((option) => (
        <button
          key={option.type}
          type="button"
          data-testid={`feedback-action-${option.type}`}
          disabled={isSubmitting}
          onClick={() => onSubmit(option.type)}
        >
          {option.label}
        </button>
      ))}
      {state?.status === "submitted" ? <small>Thanks, feedback saved.</small> : null}
      {state?.status === "error" ? <small role="alert">{state.error ?? "Feedback failed."}</small> : null}
    </section>
  );
}
