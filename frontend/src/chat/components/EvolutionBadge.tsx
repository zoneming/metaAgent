import React from "react";

import type { RunStrategyUpdate } from "../useChatSession";

type EvolutionBadgeProps = {
  update: RunStrategyUpdate;
};

export function EvolutionBadge({ update }: EvolutionBadgeProps): React.JSX.Element {
  const details = update.changedFields
    .slice(0, 2)
    .map((entry) => `${entry.field}: ${String(entry.before)} -> ${String(entry.after)}`)
    .join(" | ");

  return (
    <aside data-testid="evolution-badge" aria-label="strategy evolution">
      <strong>Getting smarter</strong>
      <span>{` v${update.fromVersion} -> v${update.toVersion}`}</span>
      <p>{details}</p>
      <small>{`Effective ${update.updatedAt}`}</small>
    </aside>
  );
}
