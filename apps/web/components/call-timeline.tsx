import { Check, X } from "lucide-react";
import { toolLabel } from "@/lib/tool-labels";
import type { CallDetail } from "@/lib/types";
import type { StreamedTool, StreamedTurn } from "@/lib/use-call-stream";

type Details = { args: Record<string, unknown>; result: Record<string, unknown> };

type Moment =
  | { kind: "turn"; key: string; ts_ms: number; turn: StreamedTurn }
  | { kind: "action"; key: string; ts_ms: number; action: StreamedTool; details?: Details };

export function timelineOf(
  call: CallDetail,
  liveTurns: StreamedTurn[],
  liveTools: StreamedTool[]
): Moment[] {
  const moments = new Map<string, Moment>();
  for (const turn of [...liveTurns, ...call.turns]) {
    const key = `${turn.role}:${turn.ts_ms}`;
    moments.set(key, { kind: "turn", key, ts_ms: turn.ts_ms, turn });
  }
  for (const action of liveTools) {
    const key = `${action.tool_name}:${action.ts_ms}`;
    moments.set(key, { kind: "action", key, ts_ms: action.ts_ms, action });
  }
  for (const action of call.tool_calls) {
    const key = `${action.tool_name}:${action.ts_ms}`;
    const details = { args: action.args_json, result: action.result_json };
    moments.set(key, { kind: "action", key, ts_ms: action.ts_ms, action, details });
  }
  return Array.from(moments.values()).sort((a, b) => a.ts_ms - b.ts_ms);
}

export function CallTimeline({ moments, guest }: { moments: Moment[]; guest: string }) {
  return (
    <ol className="space-y-4">
      {moments.map((moment) => (
        <li key={moment.key} className="grid grid-cols-[2.75rem_1fr] gap-x-3">
          <span className="pt-0.5 text-sm tabular-nums text-ink-500">{clock(moment.ts_ms)}</span>
          {moment.kind === "turn" ? (
            <p className="max-w-2xl leading-7">
              <span
                className={`font-bold ${
                  moment.turn.role === "agent" ? "text-accent-400" : "text-ink-100"
                }`}
              >
                {moment.turn.role === "agent" ? "Maya" : guest}
              </span>{" "}
              <span className="whitespace-pre-wrap text-ink-200">{moment.turn.text}</span>
            </p>
          ) : (
            <Action action={moment.action} details={moment.details} />
          )}
        </li>
      ))}
    </ol>
  );
}

function Action({ action, details }: { action: StreamedTool; details?: Details }) {
  const ok = action.status === "success";
  const label = (
    <>
      {ok ? <Check className="h-4 w-4" /> : <X className="h-4 w-4" />}
      {toolLabel(action.tool_name, action.status)}
    </>
  );
  const style = `flex w-fit items-center gap-2 rounded-md px-2.5 py-1 text-sm font-semibold ${
    ok ? "bg-fob-2/35" : "bg-fob-3/35"
  }`;

  if (!details) return <p className={style}>{label}</p>;

  return (
    <details>
      <summary className={`${style} cursor-pointer list-none transition hover:brightness-95`}>
        {label}
      </summary>
      <pre className="mt-2 max-w-2xl overflow-x-auto whitespace-pre-wrap rounded-lg bg-ink-900 p-3 font-mono text-[0.8125rem] leading-5 text-ink-300">
        {`${action.tool_name}, ${action.duration_ms} ms\nsent ${JSON.stringify(details.args)}\ngot ${JSON.stringify(details.result)}`}
      </pre>
    </details>
  );
}

function clock(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
