"use client";

import { useEffect, useRef } from "react";
import { eventStreamUrl } from "@/lib/api";
import type { CallSummary } from "@/lib/types";
import type { StreamedTool, StreamedTurn } from "@/lib/use-call-stream";

export type LiveEvent = { workspace_id: number; call_id: number } & (
  | { type: "call"; data: CallSummary }
  | { type: "call_turn"; data: StreamedTurn }
  | { type: "call_tool"; data: StreamedTool }
);

export function useEventStream(enabled: boolean, onEvent: (event: LiveEvent) => void) {
  const handler = useRef(onEvent);
  handler.current = onEvent;

  useEffect(() => {
    if (!enabled) return;
    let source: EventSource | null = null;

    function sync() {
      if (document.hidden) {
        source?.close();
        source = null;
        return;
      }
      const url = eventStreamUrl();
      if (source || !url) return;
      source = new EventSource(url);
      source.onmessage = (message) => handler.current(JSON.parse(message.data));
    }

    sync();
    document.addEventListener("visibilitychange", sync);
    return () => {
      document.removeEventListener("visibilitychange", sync);
      source?.close();
    };
  }, [enabled]);
}
