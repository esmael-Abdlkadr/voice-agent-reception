"use client";

import { useState } from "react";
import { Headset } from "lucide-react";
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

  const waiting = Boolean(call.escalation_reason);

  if (connection) {
    return (
      <div className="on-desk rounded-2xl bg-desk px-5 pb-1 pt-5 text-white sm:px-8">
        {call.escalation_reason && <p className="text-desk-soft">Why: {call.escalation_reason}</p>}
        <CallRoom connection={connection} asPerson onEnd={() => setConnection(null)} />
      </div>
    );
  }

  return (
    <div
      className={`flex flex-wrap items-center justify-between gap-5 rounded-2xl p-6 ${
        waiting ? "bg-fob-1 text-ink-100" : "on-desk bg-desk text-white"
      }`}
    >
      <div>
        <h3 className="text-2xl font-bold tracking-tight">
          {waiting ? "The caller asked for a person" : "This call is live"}
        </h3>
        <p className={`mt-1 max-w-lg leading-6 ${waiting ? "text-ink-200" : "text-desk-soft"}`}>
          {call.escalation_reason ??
            "When you join, the agent tells the caller and goes quiet."}
        </p>
        {error && (
          <p role="alert" className="mt-3 rounded-lg bg-white px-3 py-2 text-sm font-medium text-rose-700">
            {error}
          </p>
        )}
      </div>
      <button
        type="button"
        onClick={join}
        className={`flex shrink-0 items-center gap-2.5 rounded-full px-6 py-3.5 font-bold transition ${
          waiting
            ? "bg-ink-100 text-white hover:bg-ink-200"
            : "bg-white text-accent-400 hover:bg-desk-soft"
        }`}
      >
        <Headset className="h-5 w-5" />
        Join call
      </button>
    </div>
  );
}
