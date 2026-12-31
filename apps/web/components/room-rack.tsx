import { KeyRack } from "@/components/key-rack";
import { NightPicker } from "@/components/night-picker";
import { RoomBoard } from "@/components/room-board";
import { formatDay, MAX_RACK_KEYS } from "@/lib/rooms";
import type { RoomBoard as Board } from "@/lib/types";

export function RoomRack({
  board,
  changed,
  day,
  onDay,
}: {
  board: Board;
  changed: Set<string>;
  day: string;
  onDay: (day: string) => void;
}) {
  const index = Math.max(board.days.indexOf(day), 0);
  const night = board.days[index];
  const keys = board.rooms.reduce((sum, room) => sum + room.total, 0);

  if (keys > MAX_RACK_KEYS) return <RoomBoard board={board} changed={changed} />;

  return (
    <>
      <div className="mb-8 flex flex-wrap items-end justify-between gap-x-10 gap-y-4">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-white">
            Free rooms, {formatDay(night, "long")}
          </h2>
          <p className="mt-1 text-sm text-desk-soft">
            Every key is a free room. When one is booked, its key leaves the hook.
          </p>
        </div>
        <NightPicker days={board.days} value={night} onChange={onDay} />
      </div>
      <KeyRack
        wide
        rooms={board.rooms.map((room) => ({ ...room, free: room.free[index] }))}
      />
    </>
  );
}
