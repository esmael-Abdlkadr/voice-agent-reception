export function formatRelative(iso: string): string {
  const date = new Date(iso);
  const diff = Date.now() - date.getTime();
  const minutes = Math.round(diff / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return date.toLocaleDateString();
}

const MADE_UP = "Made-up caller";

type CallerFields = { caller_name: string | null; caller_identity: string };

export function callerLabel(call: CallerFields): string {
  if (isMadeUpCaller(call)) return call.caller_identity.replace(/^Made-up caller:\s*/, "");
  const isRoomCode = /^(caller-|sip_)/.test(call.caller_identity);
  return call.caller_name ?? (isRoomCode ? "Unknown caller" : call.caller_identity);
}

export function callSummary(call: CallerFields & { summary: string | null }): string {
  return call.summary ?? (isMadeUpCaller(call) ? "A made-up caller from the Quality page." : "No summary.");
}

export const isMadeUpCaller = (call: { caller_identity: string }) =>
  call.caller_identity.startsWith(MADE_UP);
