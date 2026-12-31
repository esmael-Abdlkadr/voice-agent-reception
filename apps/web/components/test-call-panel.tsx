"use client";

import { useState } from "react";
import { PhoneCall, PhoneOff } from "lucide-react";
import { CallRoom } from "@/components/call-room";
import { api } from "@/lib/api";
import type { RoomToken } from "@/lib/types";

const THINGS_TO_SAY = [
  "How much is parking?",
  "Which rooms are free on Friday for two nights?",
  "I want to move my booking.",
  "Can I talk to a person?",
];

export function TestCallPanel({
  workspaceId,
  agentId,
  agentName,
}: {
  workspaceId: number;
  agentId: number;
  agentName: string;
}) {
  const [connection, setConnection] = useState<RoomToken | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startCall() {
    setLoading(true);
    setError(null);
    try {
      setConnection(await api.startCall({ workspace_id: workspaceId, agent_id: agentId }));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-ink-800 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div>
          <h3 className="text-base font-medium text-ink-100">{agentName}</h3>
          <p className="mt-1 max-w-md text-sm text-ink-400">
            You talk through your microphone. The transcript is saved under Calls.
          </p>
        </div>
        {connection ? (
          <button
            type="button"
            onClick={() => setConnection(null)}
            className="flex shrink-0 items-center gap-2 rounded-lg bg-rose-700 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-rose-800"
          >
            <PhoneOff className="h-4 w-4" />
            End call
          </button>
        ) : (
          <button
            type="button"
            onClick={startCall}
            disabled={loading}
            className="flex shrink-0 items-center gap-2 rounded-lg bg-accent-400 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-accent-300 disabled:opacity-60"
          >
            <PhoneCall className="h-4 w-4" />
            {loading ? "Connecting" : "Start call"}
          </button>
        )}
      </div>

      <div className="border-t border-ink-800 px-5 py-4">
        <p className="text-xs text-ink-500">Try saying</p>
        <ul className="mt-2 flex flex-wrap gap-2">
          {THINGS_TO_SAY.map((line) => (
            <li
              key={line}
              className="rounded-full border border-ink-800 px-3 py-1 text-xs text-ink-300"
            >
              {line}
            </li>
          ))}
        </ul>
      </div>

      {error && (
        <p className="mx-5 mb-5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
          {error}
        </p>
      )}

      {connection && <CallRoom connection={connection} onEnd={() => setConnection(null)} />}
    </div>
  );
}
