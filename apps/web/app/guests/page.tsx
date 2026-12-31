"use client";

import { useCallback, useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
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
    <div className="mx-auto max-w-4xl px-4 pb-16 pt-8 sm:px-8">
      <header className="mb-8">
        <h1 className="text-2xl font-semibold tracking-tight text-ink-100">Guests</h1>
        <p className="mt-1 max-w-xl text-sm text-ink-400">
          What the receptionist remembers from earlier calls. It says welcome back, and the guest
          does not have to explain everything again.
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
        <div className="rounded-2xl border border-dashed border-ink-800 px-6 py-14 text-center">
          <h2 className="text-base font-medium text-ink-200">Nobody has called yet</h2>
          <p className="mx-auto mt-1 max-w-sm text-sm text-ink-400">
            Make a test call and tell the receptionist your name and a wish. Then call a second
            time.
          </p>
        </div>
      ) : (
        <ul className="space-y-3">
          {guests.map((guest) => (
            <li key={guest.id} className="rounded-2xl border border-ink-800 bg-white p-5">
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <h2 className="text-base font-medium text-ink-100">
                    {guest.name ?? "Name not known"}
                  </h2>
                  <p className="mt-0.5 text-xs text-ink-500">
                    {guest.call_count === 1 ? "1 call" : `${guest.call_count} calls`}, last{" "}
                    {formatRelative(guest.last_call_at)}
                    {guest.phone && `, ${guest.phone}`}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => forget(guest)}
                  aria-label={`Forget ${guest.name ?? "this guest"}`}
                  className="shrink-0 rounded-lg p-2 text-ink-500 transition hover:bg-rose-500/10 hover:text-rose-700"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
              <p className="mt-3 max-w-prose text-sm leading-6 text-ink-300">
                {guest.last_summary}
              </p>
              {guest.notes.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-2">
                  {guest.notes.map((note) => (
                    <li
                      key={note}
                      className="rounded-lg bg-accent-400/10 px-2.5 py-1 text-xs text-accent-300"
                    >
                      {note}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
