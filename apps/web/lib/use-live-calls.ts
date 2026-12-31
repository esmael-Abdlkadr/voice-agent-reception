"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { CallSummary } from "@/lib/types";
import { useEventStream } from "@/lib/use-event-stream";

export function useLiveCalls(workspaceId: number | null): CallSummary[] {
  const [calls, setCalls] = useState<CallSummary[]>([]);

  useEffect(() => {
    setCalls([]);
    if (workspaceId === null) return;
    let cancelled = false;
    api
      .listCalls(workspaceId)
      .then((list) => !cancelled && setCalls(list))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [workspaceId]);

  useEventStream(workspaceId !== null, (event) => {
    if (event.type !== "call" || event.workspace_id !== workspaceId) return;
    const incoming = event.data;
    setCalls((prev) =>
      [incoming, ...prev.filter((call) => call.id !== incoming.id)].sort(
        (a, b) => Date.parse(b.started_at) - Date.parse(a.started_at)
      )
    );
  });

  return calls;
}
