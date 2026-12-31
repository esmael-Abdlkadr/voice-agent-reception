"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { RoomBoard } from "@/lib/types";
import { useEventStream, type LiveEvent } from "@/lib/use-event-stream";

const HIGHLIGHT_MS = 6000;

export const cellKey = (roomId: number, day: string) => `${roomId}:${day}`;

function changedCells(before: RoomBoard | null, after: RoomBoard): Set<string> {
  if (!before) return new Set();
  const old = new Map(
    before.rooms.flatMap((room) =>
      room.free.map((free, i) => [cellKey(room.id, before.days[i]), free] as const)
    )
  );
  return new Set(
    after.rooms.flatMap((room) =>
      room.free.flatMap((free, i) => {
        const key = cellKey(room.id, after.days[i]);
        return old.has(key) && old.get(key) !== free ? [key] : [];
      })
    )
  );
}

export function useRoomBoard(workspaceId: number | null, onEvent?: (event: LiveEvent) => void) {
  const [board, setBoard] = useState<RoomBoard | null>(null);
  const [changed, setChanged] = useState<Set<string>>(new Set());
  const latest = useRef<RoomBoard | null>(null);
  const timer = useRef<number | undefined>(undefined);

  const reload = useCallback(async () => {
    if (workspaceId === null) return;
    const next = await api.getRoomBoard(workspaceId).catch(() => null);
    if (!next) return;
    const cells = changedCells(latest.current, next);
    latest.current = next;
    setBoard(next);
    if (cells.size === 0) return;
    setChanged(cells);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setChanged(new Set()), HIGHLIGHT_MS);
  }, [workspaceId]);

  useEffect(() => {
    latest.current = null;
    setBoard(null);
    reload();
    return () => window.clearTimeout(timer.current);
  }, [reload]);

  useEventStream(workspaceId !== null, (event) => {
    if (event.workspace_id !== workspaceId) return;
    if (event.type === "reservation") reload();
    onEvent?.(event);
  });

  return { board, changed, reload };
}
