"use client";

import { useEffect, useState } from "react";
import { useEventStream } from "@/lib/use-event-stream";

export type StreamedTurn = {
  role: "user" | "agent";
  text: string;
  ts_ms: number;
};

export type StreamedTool = {
  tool_name: string;
  status: string;
  ts_ms: number;
  duration_ms: number;
};

type StreamState = { turns: StreamedTurn[]; tools: StreamedTool[] };

const EMPTY: StreamState = { turns: [], tools: [] };

export function useCallStream(
  workspaceId: number | null,
  callId: number | null,
  enabled: boolean
): StreamState {
  const [state, setState] = useState<StreamState>(EMPTY);

  useEffect(() => setState(EMPTY), [workspaceId, callId, enabled]);

  useEventStream(enabled && callId !== null, (event) => {
    if (event.type !== "call_turn" && event.type !== "call_tool") return;
    if (event.workspace_id !== workspaceId || event.call_id !== callId) return;
    if (event.type === "call_turn") {
      const turn = event.data;
      setState((prev) =>
        prev.turns.some((t) => t.ts_ms === turn.ts_ms && t.role === turn.role)
          ? prev
          : { ...prev, turns: [...prev.turns, turn] }
      );
    } else if (event.type === "call_tool") {
      const tool = event.data;
      setState((prev) => ({ ...prev, tools: [...prev.tools, tool] }));
    }
  });

  return state;
}
