import { useState } from "preact/hooks";

interface CopyButtonProps {
  value: string;
  label: string;
  /** For screen readers, if the label alone is not clear. */
  description?: string;
}

export function CopyButton({ value, label, description }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      aria-label={copied ? undefined : description}
      onClick={() => navigator.clipboard.writeText(value).then(() => setCopied(true))}
    >
      {copied ? "Copied" : label}
    </button>
  );
}
