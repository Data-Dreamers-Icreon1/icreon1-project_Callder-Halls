import { type ReactNode, useId } from "react";

/** What a control inside a Field takes, so its label, help and error are tied to it. */
export interface FieldControl {
  id: string;
  "aria-describedby"?: string;
  "aria-invalid"?: true;
}

/** A labelled control: its label (Python's), a help line and an error sentence tied to it by aria-describedby. The
    control is drawn by the page, given these props: <Field label="Passcode">{(c) => <input className="input" {...c} />}</Field>.
    An error: brick edge, the sentence under the control (aria-invalid). */
export function Field({ label, help, error, extra, children, className }: { label: ReactNode; help?: ReactNode; error?: ReactNode; extra?: ReactNode; children: (control: FieldControl) => ReactNode; className?: string }) {
  const id = useId();
  const described = [help && `${id}-help`, error && `${id}-error`, extra && `${id}-extra`].filter(Boolean).join(" ") || undefined;
  return (
    <div className={className ? `field ${className}` : "field"}>
      <label className="label" htmlFor={`${id}-control`}>
        {label}
      </label>
      {children({ id: `${id}-control`, "aria-describedby": described, "aria-invalid": error ? true : undefined })}
      {help && (
        <p className="field-help" id={`${id}-help`}>
          {help}
        </p>
      )}
      {extra && (
        <p className="field-help" id={`${id}-extra`}>
          {extra}
        </p>
      )}
      {error && (
        <p className="field-error" id={`${id}-error`}>
          {error}
        </p>
      )}
    </div>
  );
}

/** A tick box with its words (the keys card's switch, "Read it this way"). */
export function Check({ label, checked, onChange, disabled }: { label: ReactNode; checked: boolean; onChange: (checked: boolean) => void; disabled?: boolean }) {
  return (
    <label className="check">
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(event) => onChange(event.target.checked)} />
      {label}
    </label>
  );
}

export interface Person {
  id: string;
  name: string;
  role: string;
}

/** Who signs in. One person offered: their name and role as one chosen row (nothing to choose). Several: a select
    with its label (the browser walk chooses through it). */
export function PersonChoice({ people, label, chosen, onChoose }: { people: Person[]; label: string; chosen: string; onChoose: (id: string) => void }) {
  const id = useId();
  if (people.length === 1) {
    const only = people[0];
    return (
      <div className="field">
        <span className="label" id={`${id}-label`}>
          {label}
        </span>
        <div className="person-rows" aria-labelledby={`${id}-label`} role="group">
          <p className="person-row">
            <span className="person-dot" aria-hidden="true" />
            <b>{only.name}</b>
            <span className="quiet">{only.role}</span>
          </p>
        </div>
      </div>
    );
  }
  return (
    <div className="field">
      <label className="label" htmlFor={id}>
        {label}
      </label>
      <select className="select" id={id} value={chosen} onChange={(event) => onChoose(event.target.value)}>
        {people.map((person) => (
          <option key={person.id} value={person.id}>
            {person.name} · {person.role}
          </option>
        ))}
      </select>
    </div>
  );
}
