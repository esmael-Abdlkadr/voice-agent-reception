import type { CallStatus } from "@/lib/types";

const STATUS: Record<CallStatus, { label: string; style: string }> = {
  active: { label: "On the line", style: "bg-accent-400 text-white" },
  completed: { label: "Finished", style: "bg-fob-4/35 text-ink-100" },
  escalated: { label: "Asked for a person", style: "bg-fob-1/50 text-ink-100" },
  failed: { label: "Dropped", style: "bg-fob-3/40 text-ink-100" },
};

export function StatusTag({ status }: { status: CallStatus }) {
  const { label, style } = STATUS[status];
  return (
    <span className={`w-fit shrink-0 rounded-md px-2 py-0.5 text-[0.8125rem] font-semibold ${style}`}>
      {label}
    </span>
  );
}
