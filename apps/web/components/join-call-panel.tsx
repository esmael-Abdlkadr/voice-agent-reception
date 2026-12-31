"use client";

import { useState } from "react";
import { Headset, PhoneOff } from "lucide-react";
import { CallRoom } from "@/components/call-room";
import { api } from "@/lib/api";
import type { CallSummary, RoomToken } from "@/lib/types";

export function JoinCallPanel({ call }: { call: CallSummary }) {
  const [connection, setConnection] = useState<RoomToken | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function join() {
    setError(null);
    try {
      setConnection(await api.joinCall(call.workspace_id, call.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const waiting = Boolean(call.escalation_reason) && !connection;

  return (
    <div
      className={`overflow-hidden rounded-2xl border bg-white ${
        waiting ? "border-amber-500/60" : "border-ink-800"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <h3 className="text-base font-medium text-ink-100">
            {waiting ? "The caller asked for a person" : "This call is live"}
          </h3>
          <p className="mt-1 max-w-md text-sm text-ink-400">
            {waiting && call.escalation_reason
              ? call.escalation_reason
              : "When you join, the agent tells the caller and goes quiet."}
          </p>
        </div>
        <button
          type="button"
          onClick={() => (connection ? setConnection(null) : join())}
          className={`flex shrink-0 items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium text-white transition ${
            connection ? "bg-rose-700 hover:bg-rose-800" : "bg-accent-400 hover:bg-accent-300"
          }`}
        >
          {connection ? <PhoneOff className="h-4 w-4" /> : <Headset className="h-4 w-4" />}
          {connection ? "Leave call" : "Join call"}
        </button>
      </div>
      {error && <p className="px-5 pb-5 text-sm text-rose-700">{error}</p>}
      {connection && (
        <CallRoom connection={connection} asPerson onEnd={() => setConnection(null)} />
      )}
    </div>
  );
}
