"use client";

import Link from "next/link";
import { useCallback, useRef, useState } from "react";
import { PhoneCall } from "lucide-react";
import { BookingSlip } from "@/components/booking-slip";
import { CallRoom } from "@/components/call-room";
import { RoomRack } from "@/components/room-rack";
import { api } from "@/lib/api";
import { toolLabel } from "@/lib/tool-labels";
import type { Reservation, RoomBoard, RoomToken } from "@/lib/types";
import type { StreamedTool } from "@/lib/use-call-stream";
import type { LiveEvent } from "@/lib/use-event-stream";
import { useRoomBoard } from "@/lib/use-room-board";

const THINGS_TO_SAY = [
  "Which rooms are free on Friday for two nights?",
  "How much is parking?",
  "I want to move my booking.",
  "Can I talk to a person?",
];

const SAVING_TOOLS = new Set(["book_room", "change_booking", "cancel_booking"]);

const MAX_SWING_DEGREES = 2.4;

export function CallDesk({
  workspaceId,
  agentId,
  agentName,
}: {
  workspaceId: number;
  agentId: number;
  agentName: string;
}) {
  const name = agentName.split(",")[0];
  const desk = useRef<HTMLElement>(null);
  const callId = useRef<number | null>(null);
  const lastSaved = useRef<Reservation | null>(null);
  const [connection, setConnection] = useState<RoomToken | null>(null);
  const [ended, setEnded] = useState<{ callId: number | null } | null>(null);
  const [actions, setActions] = useState<StreamedTool[]>([]);
  const [booking, setBooking] = useState<Reservation | null>(null);
  const [day, setDay] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { board, changed } = useRoomBoard(workspaceId, (event: LiveEvent) => {
    if (!connection) return;
    if (event.type === "call" && event.data.livekit_room_id === connection.room) {
      callId.current = event.call_id;
    } else if (event.type === "reservation") {
      lastSaved.current = event.data;
    } else if (event.type === "call_tool" && event.call_id === callId.current) {
      setActions((prev) => [...prev, event.data]);
      const saved = lastSaved.current;
      if (saved && event.data.status === "success" && SAVING_TOOLS.has(event.data.tool_name)) {
        setBooking(saved);
        setDay(saved.check_in);
      }
    }
  });

  const swing = useCallback((volume: number) => {
    desk.current?.style.setProperty("--swing", String(Math.min(volume * 7, MAX_SWING_DEGREES)));
  }, []);

  async function startCall() {
    setLoading(true);
    setError(null);
    try {
      const next = await api.startCall({ workspace_id: workspaceId, agent_id: agentId });
      callId.current = null;
      lastSaved.current = null;
      setActions([]);
      setBooking(null);
      setEnded(null);
      setConnection(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  const endCall = useCallback(() => {
    setConnection(null);
    setEnded({ callId: callId.current });
  }, []);

  const slip = booking && <Slip booking={booking} board={board} />;

  const startButton = (
    <button
      type="button"
      onClick={startCall}
      disabled={loading}
      className="flex w-fit items-center gap-3 rounded-full bg-white px-7 py-4 text-lg font-bold text-accent-400 transition hover:bg-desk-soft disabled:opacity-70"
    >
      <PhoneCall className="h-5 w-5" />
      {loading ? "Connecting" : ended ? "Call again" : "Start call"}
    </button>
  );

  return (
    <section ref={desk} className="on-desk flex-1 bg-desk text-white">
      <div className="mx-auto grid max-w-[77.5rem] wide:max-w-[100rem] gap-x-14 gap-y-10 px-5 pb-10 pt-8 sm:px-10 sm:pt-10 lg:grid-cols-[1fr_22.5rem] wide:grid-cols-[1fr_30rem]">
        {connection ? (
          <>
            <h1 className="sr-only">On the phone with {name}</h1>
            <CallRoom connection={connection} onEnd={endCall} onVolume={swing} />
            <Actions title={`What ${name} does`} actions={actions} slip={slip}>
              {actions.length === 0 && (
                <p className="mt-3 text-desk-soft">
                  When {name} checks rooms, reads the hotel rules or books, you see it here.
                </p>
              )}
            </Actions>
          </>
        ) : ended ? (
          <>
            <div>
              <h1 className="display text-4xl sm:text-5xl">
                {booking ? "All done." : "Thanks for calling."}
              </h1>
              <p className="mt-4 max-w-md text-lg leading-7 text-desk-soft">
                {booking
                  ? "The booking is on the slip. You can call again and change it or cancel it."
                  : "Nothing was booked on this call."}
              </p>
              <div className="mt-7 flex flex-wrap items-center gap-6">
                {startButton}
                {ended.callId !== null && (
                  <Link
                    href={`/calls?call=${ended.callId}`}
                    className="font-semibold underline decoration-desk-soft underline-offset-4 transition hover:decoration-white"
                  >
                    Read the call
                  </Link>
                )}
              </div>
            </div>
            <Actions title={`What ${name} did`} actions={actions} slip={slip}>
              {actions.length === 0 && (
                <p className="mt-3 text-desk-soft">{name} only talked this time.</p>
              )}
            </Actions>
          </>
        ) : (
          <>
            <div>
              <h1 className="display text-4xl sm:text-6xl">Talk to {name}.</h1>
              <p className="mt-4 max-w-md text-lg leading-7 text-desk-soft">
                She hears you through your microphone. The call is written down under Calls.
              </p>
              <div className="mt-7">{startButton}</div>
            </div>
            <div>
              <h2 className="text-base font-bold">You could say</h2>
              <ul className="mt-2 divide-y divide-desk-line">
                {THINGS_TO_SAY.map((line) => (
                  <li key={line} className="py-2.5 leading-6 text-desk-soft">
                    {line}
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
        {error && (
          <p role="alert" className="rounded-lg bg-white px-4 py-3 text-sm font-medium text-rose-700 lg:col-span-2">
            {error}
          </p>
        )}
      </div>

      {board && board.rooms.length > 0 && (
        <div className="border-t border-desk-line">
          <div className="mx-auto max-w-[77.5rem] px-5 py-9 sm:px-10 wide:max-w-[100rem] wide:py-12">
            <RoomRack board={board} changed={changed} day={day} onDay={setDay} />
          </div>
        </div>
      )}
    </section>
  );
}

function Actions({
  title,
  actions,
  slip,
  children,
}: {
  title: string;
  actions: StreamedTool[];
  slip: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div>
      <h2 className="text-base font-bold">{title}</h2>
      {children}
      <ol aria-live="polite" className="mt-2 divide-y divide-desk-line">
        {actions.map((action) => (
          <li
            key={`${action.ts_ms}-${action.tool_name}`}
            className="slip-in flex justify-between gap-4 py-2.5 leading-6"
          >
            {toolLabel(action.tool_name, action.status)}
            <span className="shrink-0 text-sm tabular-nums text-desk-soft">
              {callClock(action.ts_ms)}
            </span>
          </li>
        ))}
      </ol>
      {slip && <div className="mt-4">{slip}</div>}
    </div>
  );
}

function Slip({ booking, board }: { booking: Reservation; board: RoomBoard | null }) {
  const rooms = board?.rooms ?? [];
  const index = rooms.findIndex((room) => room.name === booking.room_type);
  const free = rooms[index]?.free[board?.days.indexOf(booking.check_in) ?? -1];
  const before = rooms.slice(0, Math.max(index, 0)).reduce((sum, room) => sum + room.total, 0);
  const keyNumber = free === undefined ? null : before + free + 1;

  return (
    <BookingSlip
      key={`${booking.id}-${booking.status}`}
      roomIndex={index}
      keyLabel={
        keyNumber !== null && booking.status !== "cancelled"
          ? String(keyNumber).padStart(2, "0")
          : undefined
      }
      slip={{
        guest: booking.guest_name,
        room: booking.room_type,
        checkIn: booking.check_in,
        checkOut: booking.check_out,
        guests: booking.num_guests,
        rate: rooms[index]?.nightly_rate ?? null,
        status: booking.status,
      }}
    />
  );
}

function callClock(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}
