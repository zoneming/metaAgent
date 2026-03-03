import React from "react";

import type { RunPlan, RunStepStatus } from "../useChatSession";

type RunProgressProps = {
  plan: RunPlan | null;
  stepStatusById: Record<string, RunStepStatus>;
};

export function RunProgress({ plan, stepStatusById }: RunProgressProps): React.JSX.Element | null {
  if (!plan || plan.steps.length === 0) {
    return null;
  }

  return (
    <section aria-label="run progress">
      <h2>Run Progress</h2>
      <ul>
        {plan.steps.map((step) => {
          const currentStatus = stepStatusById[step.stepId]?.status ?? "queued";
          return (
            <li key={step.stepId}>
              <span>{step.goal}</span>{" "}
              <span data-testid={`step-status-${step.stepId}`}>{currentStatus}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
