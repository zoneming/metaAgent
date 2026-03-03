import React from "react";

import type { RunEvaluation } from "../useChatSession";

type ScoreBadgeProps = {
  evaluation: RunEvaluation;
};

export function ScoreBadge({ evaluation }: ScoreBadgeProps): React.JSX.Element {
  if (!evaluation.available) {
    return (
      <p data-testid="score-badge-unavailable">
        Quality score unavailable
      </p>
    );
  }

  const scoreText = evaluation.score !== null ? `${Math.round(evaluation.score * 100)}%` : "N/A";
  const confidenceText = evaluation.confidence !== null ? `${Math.round(evaluation.confidence * 100)}%` : "N/A";
  return (
    <p data-testid="score-badge">
      Score: {scoreText} | Confidence: {confidenceText}
    </p>
  );
}

