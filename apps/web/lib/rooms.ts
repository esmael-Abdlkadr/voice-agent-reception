export type RackRoom = {
  id: number;
  name: string;
  total: number;
  free: number;
  nightly_rate: number;
};

export const MAX_RACK_KEYS = 24;

export const FOB_COLORS = ["#ffc533", "#7cc7ff", "#ff7d5c", "#55d6a5"];

export const fobColor = (index: number) => FOB_COLORS[index % FOB_COLORS.length];

export const roomCode = (name: string) =>
  name
    .split(/\s+/)
    .map((word) => word[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

export const SAMPLE_ROOMS: RackRoom[] = [
  { id: 1, name: "Standard Queen", total: 5, free: 4, nightly_rate: 149 },
  { id: 2, name: "Deluxe King", total: 4, free: 3, nightly_rate: 209 },
  { id: 3, name: "Twin Double", total: 3, free: 3, nightly_rate: 229 },
  { id: 4, name: "Executive Suite", total: 2, free: 1, nightly_rate: 379 },
];

export function nightsBetween(checkIn: string, checkOut: string): number {
  return Math.max(1, Math.round((Date.parse(checkOut) - Date.parse(checkIn)) / 86_400_000));
}

export function formatDay(day: string, weekday: "short" | "long" = "short"): string {
  return new Date(`${day}T00:00:00`).toLocaleDateString("en-US", {
    weekday,
    month: weekday === "long" ? "long" : "short",
    day: "numeric",
  });
}
