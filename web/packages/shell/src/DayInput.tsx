import { useState } from "react";

/** A date field that waits for a whole date inside the bar: while typing, a year passes through 0002. */
export function DayInput({ label, day, min, max, onPick }: { label: string; day: string; min: string; max: string; onPick: (day: string) => void }) {
  const [typed, setTyped] = useState<string | null>(null);
  return (
    <label>
      {label}
      <input
        className="input"
        type="date"
        min={min}
        max={max}
        value={typed ?? day}
        onChange={(e) => {
          const next = e.target.value;
          setTyped(next);
          if (next >= min && next <= max) onPick(next);
        }}
        onBlur={() => setTyped(null)}
      />
    </label>
  );
}
