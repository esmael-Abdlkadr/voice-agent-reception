import { RoomTag } from "@/components/key-rack";
import { fobColor } from "@/lib/rooms";
import { cellKey } from "@/lib/use-room-board";
import type { RoomBoard as Board } from "@/lib/types";

function parts(day: string) {
  const date = new Date(`${day}T00:00:00`);
  return {
    weekday: date.toLocaleDateString("en-US", { weekday: "short" }),
    number: date.getDate(),
    full: date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" }),
  };
}

function tint(color: string, free: number, total: number): string {
  const alpha = Math.round((0.25 + 0.75 * (free / total)) * 255);
  return `${color}${alpha.toString(16).padStart(2, "0")}`;
}

export function RoomBoard({ board, changed }: { board: Board; changed: Set<string> }) {
  return (
    <div className="overflow-x-auto rounded-2xl bg-white p-4 text-ink-100 sm:p-5">
      <table className="w-full border-separate border-spacing-[3px] text-sm">
        <caption className="sr-only">Free rooms for each night of the next two weeks</caption>
        <thead>
          <tr>
            <th scope="col" className="sticky left-0 bg-white pr-4 text-left font-normal text-ink-500">
              Free rooms
            </th>
            {board.days.map((day) => {
              const { weekday, number, full } = parts(day);
              return (
                <th key={day} scope="col" aria-label={full} className="min-w-9 pb-1.5 font-normal">
                  <span className="block text-[0.8125rem] text-ink-500">{weekday}</span>
                  <span className="block text-base font-bold tabular-nums">{number}</span>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {board.rooms.map((room, index) => (
            <tr key={room.id}>
              <th scope="row" className="sticky left-0 bg-white pr-4 text-left font-normal">
                <span className="flex items-center gap-3 whitespace-nowrap">
                  <RoomTag name={room.name} index={index} />
                  <span>
                    <span className="block font-semibold">{room.name}</span>
                    <span className="block text-[0.8125rem] text-ink-500">${room.nightly_rate} a night</span>
                  </span>
                </span>
              </th>
              {room.free.map((free, i) => (
                <td
                  key={board.days[i]}
                  style={free > 0 ? { backgroundColor: tint(fobColor(index), free, room.total) } : undefined}
                  className={`h-12 rounded-md text-center text-base font-bold tabular-nums transition duration-500 ${
                    free === 0 ? "bg-ink-900 text-ink-500" : ""
                  } ${
                    changed.has(cellKey(room.id, board.days[i]))
                      ? "ring-[3px] ring-accent-400 ring-offset-2"
                      : ""
                  }`}
                >
                  {free === 0 ? <span className="text-[0.8125rem] font-medium">Full</span> : free}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
