"use client";

import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { api } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import type { Caller } from "@/lib/types";
import { useEventStream } from "@/lib/use-event-stream";

export default function GuestsPage() {
  return (
    <AppShell requires="admin">
      <GuestsView />
    </AppShell>
  );
}

function GuestsView() {
  const { currentWorkspaceId } = useAuth();
  const [guests, setGuests] = useState<Caller[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (currentWorkspaceId === null) return;
    try {
      setGuests(await api.listCallers(currentWorkspaceId));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [currentWorkspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  useEventStream(currentWorkspaceId !== null, (event) => {
    if (event.type === "call" && event.data.summary) reload();
  });

  async function forget(guest: Caller) {
    if (currentWorkspaceId === null) return;
    if (!window.confirm(`Forget ${guest.name ?? "this guest"}? The calls stay under Calls.`)) return;
    try {
      await api.forgetCaller(currentWorkspaceId, guest.id);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <div className="page">
      <header className="mb-8">
        <h1 className="page-title">Guests</h1>
        <p className="mt-3 max-w-2xl leading-7 text-ink-400">
          What Maya remembers from earlier calls. She says welcome back, and nobody has to explain
          everything again.
        </p>
      </header>

      {error && (
        <p role="alert" className="mb-5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
          {error}
        </p>
      )}

      {guests === null ? (
        <p className="text-sm text-ink-500">Loading...</p>
      ) : guests.length === 0 ? (
        <div className="rounded-2xl bg-ink-900 px-6 py-14 text-center">
          <h2 className="text-base font-medium text-ink-200">Nobody has called yet</h2>
          <p className="mx-auto mt-1 max-w-sm text-sm text-ink-400">
            Make a test call and tell the receptionist your name and a wish. Then call a second
            time.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-ink-800 rounded-2xl bg-white">
          {guests.map((guest) => (
            <li
              key={guest.id}
              className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-3 p-5 lg:grid-cols-[13.75rem_1fr_auto] lg:p-6"
            >
              <div className="min-w-0">
                <h2 className="text-lg font-bold tracking-tight">
                  {guest.name ?? "Name not known"}
                </h2>
                <p className="text-sm leading-6 text-ink-500">
                  {guest.call_count === 1 ? "1 call" : `${guest.call_count} calls`}, last{" "}
                  {formatRelative(guest.last_call_at)}
                  {guest.phone && <span className="block">{guest.phone}</span>}
                </p>
              </div>
              <div className="col-span-2 row-start-2 lg:col-span-1 lg:col-start-2 lg:row-start-1">
                <p className="max-w-prose leading-7 text-ink-300">{guest.last_summary}</p>
                {guest.notes.length > 0 && (
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {guest.notes.map((note) => (
                      <li key={note} className="rounded-md bg-fob-1/45 px-2.5 py-1 text-sm font-medium">
                        {note}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <button
                type="button"
                onClick={() => forget(guest)}
                aria-label={`Forget ${guest.name ?? "this guest"}`}
                className="h-10 rounded-lg px-3 text-sm font-medium text-ink-400 transition hover:bg-rose-500/10 hover:text-rose-700"
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
