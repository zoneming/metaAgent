import React from "react";
import { useRef } from "react";

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onAttach: (file: File) => void;
  onExport: () => void;
  canExport: boolean;
};

export function Composer({ value, onChange, onSubmit, onAttach, onExport, canExport }: ComposerProps): React.JSX.Element {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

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
      <button
        type="button"
        onClick={() => {
          fileInputRef.current?.click();
        }}
      >
        Attach PDF
      </button>
      <button type="button" onClick={onExport} disabled={!canExport}>
        Export PDF
      </button>
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,application/pdf"
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (!file) {
            return;
          }
          onAttach(file);
          event.currentTarget.value = "";
        }}
      />
      <button type="submit" disabled={!value.trim()}>
        Send
      </button>
    </form>
  );
}
