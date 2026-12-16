import "./review-date.css";

import { Field } from "../../ui";

// The review date of Overview and Marketing (look B, November 30, 2026): Python's label and every review date on the
// list by its words, in one field with B's select. A choice jumps straight to any date (management compares month 6
// with today), which the ‹ › stepper of Today cannot do in one press; the choice keeps the focus, and the page under
// it stays drawn until the new answer comes.
export function ReviewDate({ label, value, dates, onChoose }: { label: string; value: string; dates: { review: string; words: string }[]; onChoose: (review: string) => void }) {
  return (
    <Field className="field-inline review-date" label={label}>
      {(control) => (
        <select className="select" {...control} value={value} onChange={(event) => onChoose(event.target.value)}>
          {dates.map((item) => (
            <option key={item.review} value={item.review}>
              {item.words}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}
