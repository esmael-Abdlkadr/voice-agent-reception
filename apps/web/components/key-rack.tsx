import type { CSSProperties } from "react";
import { fobColor, roomCode, type RackRoom } from "@/lib/rooms";

const LEANS = [1, -0.7, 0.85, -1, 0.6];

export function KeyRack({ rooms, wide = false }: { rooms: RackRoom[]; wide?: boolean }) {
  const firstKey = rooms.map((_, i) =>
    rooms.slice(0, i).reduce((sum, room) => sum + room.total, 1),
  );

  return (
    <div
      className={
        wide ? "grid gap-x-10 gap-y-7 sm:grid-cols-2 xl:flex" : "flex flex-wrap gap-x-10 gap-y-7"
      }
    >
      {rooms.map((room, index) => (
        <section
          key={room.id}
          aria-label={`${room.name}: ${room.free} of ${room.total} free`}
          className="min-w-0"
          style={wide ? { flex: `${room.total} 1 0` } : undefined}
        >
          <ul aria-hidden className="relative flex">
            <span className="absolute inset-x-0 top-[7px] h-[3px] rounded-full bg-desk-line" />
            {Array.from({ length: room.total }, (_, i) => (
              <Hook
                key={i}
                number={firstKey[index] + i}
                code={roomCode(room.name)}
                color={fobColor(index)}
                taken={i >= room.free}
                lean={LEANS[(firstKey[index] + i) % LEANS.length]}
                wide={wide}
              />
            ))}
          </ul>
          <h3 className="mt-3 text-base font-semibold text-white">{room.name}</h3>
          <p className="text-sm text-desk-soft">
            {room.free === 0 ? "Full" : `${room.free} of ${room.total} free`}, ${room.nightly_rate}{" "}
            a night
          </p>
        </section>
      ))}
    </div>
  );
}

function Hook({
  number,
  code,
  color,
  taken,
  lean,
  wide,
}: {
  number: number;
  code: string;
  color: string;
  taken: boolean;
  lean: number;
  wide: boolean;
}) {
  const label = String(number).padStart(2, "0");
  return (
    <li
      className={`relative ${wide ? "min-w-0 max-w-[3.875rem] flex-1 sm:max-w-[5rem] wide:max-w-[7rem]" : "w-[3.625rem] sm:w-[4.125rem]"}`}
      style={{ "--lean": lean } as CSSProperties}
    >
      <svg viewBox="0 0 72 142" className="block w-full overflow-visible">
        <text
          x="36"
          y="76"
          textAnchor="middle"
          className="fill-[#8ea3e0] text-[17px] font-semibold tabular-nums"
        >
          {label}
        </text>
        <path
          d="M36 2v13a5 5 0 0 0 10 0"
          fill="none"
          stroke="#d9b36a"
          strokeWidth="4"
          strokeLinecap="round"
        />
      </svg>
      <div className="key absolute inset-x-0 top-0" data-taken={taken}>
        <div className="key-swing">
          <Fob label={label} code={code} color={color} />
        </div>
      </div>
    </li>
  );
}

export function Fob({ label, code, color }: { label: string; code: string; color: string }) {
  return (
    <svg viewBox="0 0 72 142" className="block w-full overflow-visible">
      <g transform="rotate(-15 38 20)" fill="#a9b8dd">
        <path d="M35 26h7v88l-3.5 5-3.5-5z" />
        <path d="M42 88h6v6h-6zM42 99h8v6h-8z" />
      </g>
      <path
        d="M36 40 61 82 36 128 11 82Z"
        fill="#0a1845"
        stroke="#0a1845"
        strokeWidth="12"
        strokeLinejoin="round"
        opacity="0.35"
        transform="translate(2.5 4)"
      />
      <path
        d="M36 38 61 80 36 126 11 80Z"
        fill={color}
        stroke={color}
        strokeWidth="12"
        strokeLinejoin="round"
      />
      <path
        d="M36 41 58.5 80 36 121 13.5 80Z"
        fill="none"
        stroke="#0f1b3a"
        strokeOpacity="0.22"
        strokeWidth="1.2"
        strokeLinejoin="round"
      />
      <circle cx="36" cy="45" r="4.5" fill="#16307f" />
      <circle cx="38" cy="27" r="13" fill="none" stroke="#b9c6e6" strokeWidth="3" />
      <text
        x="36"
        y="87"
        textAnchor="middle"
        className="fill-ink-100 text-[23px] font-bold tabular-nums"
        style={{ fontStretch: "108%" }}
      >
        {label}
      </text>
      <text x="36" y="102" textAnchor="middle" className="fill-ink-100 text-[11px] font-semibold">
        {code}
      </text>
    </svg>
  );
}

export function RoomTag({ name, index }: { name: string; index: number }) {
  return (
    <span
      aria-hidden
      className="grid h-7 w-9 shrink-0 place-items-center rounded-md text-xs font-bold text-ink-100"
      style={{ backgroundColor: index < 0 ? "#d3dcea" : fobColor(index) }}
    >
      {roomCode(name)}
    </span>
  );
}
