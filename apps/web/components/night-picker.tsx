export function NightPicker({
  days,
  value,
  onChange,
}: {
  days: string[];
  value: string;
  onChange: (day: string) => void;
}) {
  return (
    <div role="group" aria-label="Night" className="-mx-1 flex gap-1 overflow-x-auto p-1">
      {days.map((day) => {
        const date = new Date(`${day}T00:00:00`);
        const selected = day === value;
        return (
          <button
            key={day}
            type="button"
            aria-pressed={selected}
            aria-label={date.toLocaleDateString("en-US", {
              weekday: "long",
              month: "long",
              day: "numeric",
            })}
            onClick={() => onChange(day)}
            className={`w-12 shrink-0 rounded-lg py-1.5 text-center transition ${
              selected ? "bg-white text-ink-100" : "text-desk-soft hover:bg-desk-deep hover:text-white"
            }`}
          >
            <span className="block text-xs">
              {date.toLocaleDateString("en-US", { weekday: "short" })}
            </span>
            <span className="block text-lg font-bold leading-6 tabular-nums">{date.getDate()}</span>
          </button>
        );
      })}
    </div>
  );
}
