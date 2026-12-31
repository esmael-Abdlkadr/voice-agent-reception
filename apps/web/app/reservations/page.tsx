"use client";

import { useCallback, useEffect, useState } from "react";
import { Pencil, Plus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { EmptyPage } from "@/components/empty-page";
import { useAuth } from "@/components/auth-provider";
import { ReadOnlyBanner } from "@/components/read-only-banner";
import { RoomTag } from "@/components/key-rack";
import { RoomBoard } from "@/components/room-board";
import { RoomsEditor } from "@/components/rooms-editor";
import { api } from "@/lib/api";
import { formatDay, nightsBetween } from "@/lib/rooms";
import type { Reservation } from "@/lib/types";
import { useRoomBoard } from "@/lib/use-room-board";

export default function ReservationsPage() {
  return (
    <AppShell>
      <ReservationsView />
    </AppShell>
  );
}

function ReservationsView() {
  const { currentWorkspaceId, workspaces, openNewWorkspaceModal, canEdit } = useAuth();
  const [items, setItems] = useState<Reservation[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editingRooms, setEditingRooms] = useState(false);

  const reload = useCallback(async () => {
    if (currentWorkspaceId === null) {
      setItems(null);
      return;
    }
    setError(null);
    try {
      setItems(await api.listReservations(currentWorkspaceId, false));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [currentWorkspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  const { board, changed, reload: reloadBoard } = useRoomBoard(
    currentWorkspaceId,
    (event) => event.type === "reservation" && reload()
  );

  if (currentWorkspaceId === null) {
    return (
      <EmptyPage
        title={workspaces.length === 0 ? "No workspaces yet" : "No workspace selected"}
        body={
          workspaces.length === 0
            ? "Create your first workspace to manage reservations."
            : "Pick a workspace from the sidebar."
        }
        cta={
          workspaces.length === 0 ? (
            <button
              type="button"
              onClick={openNewWorkspaceModal}
              className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-accent-400 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-accent-300"
            >
              <Plus className="h-4 w-4" />
              Create workspace
            </button>
          ) : null
        }
      />
    );
  }

  async function setStatus(r: Reservation, status: "confirmed" | "cancelled") {
    if (currentWorkspaceId === null) return;
    try {
      await api.updateReservation(currentWorkspaceId, r.id, { status });
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const now = Date.now();
  const requested = (items ?? []).filter((r) => r.status === "requested");
  const confirmed = (items ?? []).filter((r) => r.status === "confirmed");
  const other = (items ?? []).filter(
    (r) => r.status === "cancelled" || new Date(r.check_out).getTime() < now
  );
  const upcoming = confirmed.filter((r) => new Date(r.check_out).getTime() >= now);
  const roomNames = board?.rooms.map((room) => room.name) ?? [];

  return (
    <div className="page">
      <header className="mb-8">
        <h1 className="page-title">
          Reservations
        </h1>
        <p className="mt-3 max-w-2xl leading-7 text-ink-400">
          What Maya booked, and what is still free. This page changes by itself during a call.
        </p>
      </header>

      {error && (
        <p className="mb-5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
          {error}
        </p>
      )}

      <ReadOnlyBanner />

      <div className="wide:grid wide:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] wide:grid-rows-[auto_1fr] wide:gap-x-12">
        {board && (
          <section className="mb-10 wide:col-start-1">
            <div className="mb-3 flex items-center justify-between gap-4">
              <h2 className="text-xl font-bold tracking-tight">Free rooms, next two weeks</h2>
              {canEdit && !editingRooms && (
                <button
                  type="button"
                  onClick={() => setEditingRooms(true)}
                  className="flex h-10 shrink-0 items-center gap-2 rounded-lg px-3 text-sm font-semibold text-accent-400 transition hover:bg-ink-900"
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Edit rooms
                </button>
              )}
            </div>
            {editingRooms ? (
              <RoomsEditor
                workspaceId={currentWorkspaceId}
                rooms={board.rooms}
                onClose={() => setEditingRooms(false)}
                onSaved={reloadBoard}
              />
            ) : board.rooms.length > 0 ? (
              <RoomBoard board={board} changed={changed} />
            ) : (
              <p className="rounded-2xl bg-ink-900 px-6 py-8 text-center text-sm text-ink-400">
                Add your room types, and the receptionist can check free rooms and book them. Until
                then it only writes down requests.
              </p>
            )}
          </section>
        )}

        <div className="wide:col-start-2 wide:row-span-2 wide:row-start-1">
          {requested.length > 0 && (
            <section className="mb-10">
              <h2 className="mb-4 text-xl font-bold tracking-tight">
                Waiting for your yes ({requested.length})
              </h2>
              <ReservationTable
                items={requested}
                rooms={roomNames}
                onStatus={canEdit ? setStatus : undefined}
              />
            </section>
          )}

          <section className="mb-10">
            <h2 className="mb-4 text-xl font-bold tracking-tight wide:mb-3 wide:leading-10">Coming up ({upcoming.length})</h2>
            {items === null ? (
              <p className="text-ink-500">Loading...</p>
            ) : upcoming.length === 0 ? (
              <p className="rounded-2xl bg-ink-900 px-6 py-10 text-center text-ink-400">
                No bookings yet. A room Maya books on a call appears here.
              </p>
            ) : (
              <ReservationTable
                items={upcoming}
                rooms={roomNames}
                onStatus={canEdit ? setStatus : undefined}
              />
            )}
          </section>

        </div>

        {other.length > 0 && (
          <section className="wide:col-start-1">
            <h2 className="mb-4 text-xl font-bold tracking-tight">
              Past and cancelled ({other.length})
            </h2>
            <ReservationTable items={other.slice(0, 20)} rooms={roomNames} />
          </section>
        )}
      </div>
    </div>
  );
}

function ReservationTable({
  items,
  rooms,
  onStatus,
}: {
  items: Reservation[];
  rooms: string[];
  onStatus?: (reservation: Reservation, status: "confirmed" | "cancelled") => void;
}) {
  return (
    <ul className="divide-y divide-ink-800 rounded-2xl bg-white">
      {items.map((r) => {
        const nights = nightsBetween(r.check_in, r.check_out);
        return (
          <li
            key={r.id}
            className="grid items-center gap-x-6 gap-y-2 px-5 py-4 lg:grid-cols-[1.2fr_1.2fr_1.5fr_auto] wide:grid-cols-[0.8fr_1fr_1.2fr_auto] wide:gap-x-4"
          >
            <div className="min-w-0">
              <p className="truncate font-semibold">{r.guest_name}</p>
              <p className="text-sm text-ink-500">
                {r.num_guests === 1 ? "1 person" : `${r.num_guests} people`}
                {r.guest_phone && `, ${r.guest_phone}`}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <RoomTag name={r.room_type || "?"} index={rooms.indexOf(r.room_type)} />
              <span>{r.room_type || "Any room"}</span>
            </div>
            <div className="min-w-0">
              <p className="tabular-nums">
                {formatDay(r.check_in)} to {formatDay(r.check_out)}
              </p>
              <p className="text-sm text-ink-500">
                {nights === 1 ? "1 night" : `${nights} nights`}
                {r.notes && `, ${r.notes}`}
              </p>
            </div>
            <div className="-ml-3 flex items-center gap-2 lg:ml-0 lg:min-w-24 lg:justify-end wide:min-w-20">
              {r.status === "cancelled" && (
                <span className="ml-3 text-sm font-medium text-ink-500">Cancelled</span>
              )}
              {onStatus && r.status === "requested" && (
                <button
                  type="button"
                  onClick={() => onStatus(r, "confirmed")}
                  className="ml-3 h-10 rounded-lg bg-accent-400 px-4 text-sm font-semibold text-white transition hover:bg-accent-300"
                >
                  Confirm
                </button>
              )}
              {onStatus && r.status !== "cancelled" && (
                <button
                  type="button"
                  onClick={() => onStatus(r, "cancelled")}
                  className="h-10 rounded-lg px-3 text-sm font-medium text-ink-400 transition hover:bg-rose-500/10 hover:text-rose-700"
                >
                  Cancel
                </button>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
