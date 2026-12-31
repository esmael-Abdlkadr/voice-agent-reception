"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { RoomType, RoomTypeInput } from "@/lib/types";

type Row = RoomTypeInput & { key: string };

const FIELDS = [
  { name: "total", label: "Rooms", min: 0 },
  { name: "max_guests", label: "Guests", min: 1 },
  { name: "nightly_rate", label: "Price ($)", min: 0 },
] as const;

const INPUT =
  "w-full rounded-lg border border-ink-800 bg-white px-2.5 py-2 text-sm text-ink-100 outline-none transition focus:border-accent-400/60 focus:shadow-glow";

const toRow = ({ id, name, total, max_guests, nightly_rate }: RoomType): Row => ({
  key: String(id),
  id,
  name,
  total,
  max_guests,
  nightly_rate,
});

export function RoomsEditor({
  workspaceId,
  rooms,
  onClose,
  onSaved,
}: {
  workspaceId: number;
  rooms: RoomType[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const [rows, setRows] = useState<Row[]>(() => rooms.map(toRow));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function update(key: string, change: Partial<Row>) {
    setRows((prev) => prev.map((row) => (row.key === key ? { ...row, ...change } : row)));
  }

  function add() {
    const row = { key: crypto.randomUUID(), name: "", total: 1, max_guests: 2, nightly_rate: 100 };
    setRows((prev) => [...prev, row]);
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.saveRooms(
        workspaceId,
        rows.map(({ key: _key, ...room }) => room)
      );
      onSaved();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} className="rounded-2xl border border-ink-800 bg-white p-5">
      <ul className="space-y-4 sm:space-y-2">
        {rows.map((row) => (
          <li key={row.key} className="grid grid-cols-[1fr_1fr_1fr_auto] items-end gap-2 sm:grid-cols-[2fr_1fr_1fr_1fr_auto]">
            <label className="col-span-4 text-[0.8125rem] text-ink-500 sm:col-span-1">
              Room type
              <input
                required
                maxLength={128}
                value={row.name}
                onChange={(e) => update(row.key, { name: e.target.value })}
                className={`mt-1 ${INPUT}`}
              />
            </label>
            {FIELDS.map((field) => (
              <label key={field.name} className="text-[0.8125rem] text-ink-500">
                {field.label}
                <input
                  required
                  type="number"
                  min={field.min}
                  value={Number.isNaN(row[field.name]) ? "" : row[field.name]}
                  onChange={(e) => update(row.key, { [field.name]: e.target.valueAsNumber })}
                  className={`mt-1 tabular-nums ${INPUT}`}
                />
              </label>
            ))}
            <button
              type="button"
              onClick={() => setRows((prev) => prev.filter((r) => r.key !== row.key))}
              aria-label={`Remove ${row.name || "room type"}`}
              className="mb-0.5 rounded-lg p-2.5 text-ink-500 transition hover:bg-rose-500/10 hover:text-rose-700"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>

      {error && (
        <p role="alert" className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
          {error}
        </p>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={add}
          className="flex items-center gap-1.5 rounded-lg border border-ink-800 px-3 py-2 text-sm text-ink-300 transition hover:bg-ink-900"
        >
          <Plus className="h-4 w-4" />
          Add room type
        </button>
        <button
          type="button"
          onClick={onClose}
          className="ml-auto rounded-lg px-3 py-2 text-sm text-ink-400 transition hover:bg-ink-900"
        >
          Close
        </button>
        <button
          type="submit"
          disabled={saving}
          className="rounded-lg bg-accent-400 px-4 py-2 text-sm font-medium text-white transition hover:bg-accent-300 disabled:opacity-60"
        >
          {saving ? "Saving" : "Save rooms"}
        </button>
      </div>
    </form>
  );
}
