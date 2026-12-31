"use client";

import { cellKey } from "@/lib/use-room-board";
import type { RoomBoard as Board } from "@/lib/types";

function tone(free: number, total: number): string {
  if (free === 0) return "bg-rose-500/10 text-rose-700";
  if (free <= total / 3) return "bg-amber-500/10 text-amber-800";
  return "bg-accent-400/10 text-accent-400";
}

function parts(day: string) {
  const date = new Date(`${day}T00:00:00`);
  return {
    weekday: date.toLocaleDateString("en-US", { weekday: "short" }),
    number: date.getDate(),
    full: date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" }),
  };
}

export function RoomBoard({ board, changed }: { board: Board; changed: Set<string> }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-ink-800 bg-white">
      <table className="w-full border-separate border-spacing-1 p-3 text-sm">
        <caption className="sr-only">Free rooms for each night of the next two weeks</caption>
        <thead>
          <tr>
            <th scope="col" className="sticky left-0 bg-white pr-3 text-left text-xs font-normal text-ink-500">
              Free rooms
            </th>
            {board.days.map((day) => {
              const { weekday, number, full } = parts(day);
              return (
                <th key={day} scope="col" aria-label={full} className="min-w-9 pb-1 font-normal">
                  <span className="block text-[11px] text-ink-500">{weekday}</span>
                  <span className="block text-xs font-medium tabular-nums text-ink-200">
                    {number}
                  </span>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {board.rooms.map((room) => (
            <tr key={room.id}>
              <th scope="row" className="sticky left-0 whitespace-nowrap bg-white pr-3 text-left font-medium text-ink-100">
                {room.name}
                <span className="block text-xs font-normal text-ink-500">
                  ${room.nightly_rate} a night
                </span>
              </th>
              {room.free.map((free, i) => (
                <td
                  key={board.days[i]}
                  className={`h-10 rounded-md text-center text-sm font-medium tabular-nums transition-shadow duration-500 ${tone(
                    free,
                    room.total
                  )} ${
                    changed.has(cellKey(room.id, board.days[i]))
                      ? "ring-2 ring-accent-400 ring-offset-1"
                      : ""
                  }`}
                >
                  {free === 0 ? <span className="text-[11px]">Full</span> : free}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
