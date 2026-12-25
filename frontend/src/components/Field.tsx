import type { ReactNode } from 'react';

interface Props {
  id: string;
  label: string;
  error?: string;
  hint?: string;
  children: ReactNode;
}

export function Field({ id, label, error, hint, children }: Props) {
  return (
    <div>
      <label htmlFor={id} className="mb-1 block font-semibold">
        {label}
      </label>
      {children}
      <p
        id={`${id}-message`}
        role={error ? 'alert' : undefined}
        className={`text-sm ${error ? 'mt-1 font-semibold text-alarm' : hint ? 'mt-1 text-muted' : ''}`}
      >
        {error ?? hint}
      </p>
    </div>
  );
}
