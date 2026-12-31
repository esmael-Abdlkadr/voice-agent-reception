"use client";

import { useAuth } from "@/components/auth-provider";

export function GuestNote({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  if (!user?.is_guest) return null;
  return (
    <p className="mb-5 rounded-lg border border-ink-800 bg-ink-900 px-4 py-3 text-sm text-ink-300">
      {children}
    </p>
  );
}
