import React from "react";

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
};

export function Composer({ value, onChange, onSubmit }: ComposerProps): React.JSX.Element {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
    >
      <label htmlFor="chat-input">Message</label>
      <input
        id="chat-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        autoComplete="off"
      />
      <button type="submit" disabled={!value.trim()}>
        Send
      </button>
    </form>
  );
}
