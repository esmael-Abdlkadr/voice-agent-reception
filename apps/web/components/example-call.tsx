"use client";

import { useEffect, useState } from "react";
import { RotateCcw } from "lucide-react";
import { BookingSlip } from "@/components/booking-slip";
import { KeyRack } from "@/components/key-rack";
import { SAMPLE_ROOMS } from "@/lib/rooms";

const LINES = [
  { who: "Guest", text: "A Deluxe King from January seventh, two nights. My name is Laura Bennett." },
  { who: "Maya", text: "A Deluxe King for Laura Bennett from Thursday, January seventh, for two nights, at 209 dollars a night?" },
  { who: "Guest", text: "Yes, that is correct." },
  { who: "Maya", text: "Your Deluxe King is booked." },
];
const STEP_MS = [0, 3000, 3600, 1600, 900];
const BOOKED = LINES.length + 1;
const DELUXE_KING = 1;

export function ExampleCall() {
  const [step, setStep] = useState(1);

  useEffect(() => {
    if (step >= BOOKED) return;
    const handle = window.setTimeout(() => setStep(step + 1), STEP_MS[step]);
    return () => window.clearTimeout(handle);
  }, [step]);

  const booked = step >= BOOKED;
  const line = LINES[Math.min(step, LINES.length) - 1];
  const rooms = SAMPLE_ROOMS.map((room, i) =>
    booked && i === DELUXE_KING ? { ...room, free: room.free - 1 } : room
  );

  return (
    <section aria-label="An example call" className="on-desk bg-desk text-white">
      <div className="site pb-14 pt-9 wide:pt-12">
        <KeyRack rooms={rooms} wide />
        <div className="mt-10 grid min-h-[12.5rem] items-start gap-x-14 gap-y-8 border-t border-desk-line pt-8 lg:grid-cols-[1fr_27.5rem]">
          <div>
            <p aria-hidden className="min-h-[7.5rem] max-w-3xl text-2xl font-semibold leading-snug tracking-tight sm:text-[2rem] wide:text-[2.5rem]">
              <span className="text-desk-soft">{line.who}: </span>
              {line.text}
            </p>
            <ol className="sr-only">
              {LINES.map((l) => (
                <li key={l.text}>
                  {l.who}: {l.text}
                </li>
              ))}
            </ol>
            <button
              type="button"
              onClick={() => setStep(1)}
              className={`mt-4 flex items-center gap-2 text-sm font-medium text-desk-soft transition hover:text-white ${
                booked ? "" : "invisible"
              }`}
            >
              <RotateCcw className="h-4 w-4" />
              Play the example again
            </button>
          </div>
          {booked && (
            <BookingSlip
              roomIndex={DELUXE_KING}
              keyLabel="08"
              slip={{
                guest: "Laura Bennett",
                room: "Deluxe King",
                checkIn: "2027-01-07",
                checkOut: "2027-01-09",
                guests: 2,
                rate: SAMPLE_ROOMS[DELUXE_KING].nightly_rate,
                status: "confirmed",
              }}
            />
          )}
        </div>
      </div>
    </section>
  );
}
