import React from "react";

import type { RunPlan } from "../useChatSession";

type PlanTimelineProps = {
  plan: RunPlan | null;
};

export function PlanTimeline({ plan }: PlanTimelineProps): React.JSX.Element | null {
  if (!plan || plan.steps.length === 0) {
    return null;
  }

  return (
    <section aria-label="plan timeline">
      <h2>Execution Plan</h2>
      <ol>
        {plan.steps.map((step) => (
          <li key={step.stepId}>
            <p>{step.goal}</p>
            <p>
              Agent label: <strong>{step.agentRole}</strong>
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}
