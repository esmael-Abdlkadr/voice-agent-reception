import { Fob } from "@/components/key-rack";
import { fobColor, formatDay, nightsBetween, roomCode } from "@/lib/rooms";

export type Slip = {
  guest: string;
  room: string;
  checkIn: string;
  checkOut: string;
  guests: number;
  rate: number | null;
  status: string;
};

const HEADINGS: Record<string, string> = {
  confirmed: "Booked",
  requested: "Request saved",
  cancelled: "Cancelled",
};

export function BookingSlip({
  slip,
  roomIndex,
  keyLabel,
}: {
  slip: Slip;
  roomIndex: number;
  keyLabel?: string;
}) {
  const nights = nightsBetween(slip.checkIn, slip.checkOut);
  const cancelled = slip.status === "cancelled";

  return (
    <div className="slip-in flex gap-4 rounded-xl bg-white p-5 text-ink-100 shadow-[0_18px_40px_-18px_rgba(10,24,69,0.55)]">
      <div className={`w-12 shrink-0 ${cancelled ? "opacity-30" : ""}`}>
        <Fob
          label={keyLabel ?? ""}
          code={roomCode(slip.room)}
          color={fobColor(Math.max(roomIndex, 0))}
        />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-lg font-bold leading-6 tracking-tight">
          {HEADINGS[slip.status] ?? slip.status}: {slip.room}
        </p>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
          <dt className="text-ink-500">Guest</dt>
          <dd className="font-medium">
            {slip.guest}, {slip.guests === 1 ? "1 person" : `${slip.guests} people`}
          </dd>
          <dt className="text-ink-500">Stay</dt>
          <dd className="font-medium">
            {formatDay(slip.checkIn)} to {formatDay(slip.checkOut)}
          </dd>
          {slip.rate !== null && !cancelled && (
            <>
              <dt className="text-ink-500">Price</dt>
              <dd className="font-medium tabular-nums">
                {nights} × ${slip.rate} = ${nights * slip.rate} before tax
              </dd>
            </>
          )}
        </dl>
      </div>
    </div>
  );
}
