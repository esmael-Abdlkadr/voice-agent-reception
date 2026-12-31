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

export function callerLabel(call: { caller_name: string | null; caller_identity: string }): string {
  const isRoomCode = /^(caller-|sip_)/.test(call.caller_identity);
  return call.caller_name ?? (isRoomCode ? "Unknown caller" : call.caller_identity);
}

export const isMadeUpCaller = (call: { caller_identity: string }) =>
  call.caller_identity.startsWith("Made-up caller");
