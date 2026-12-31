"use client";

import Link from "next/link";
import { ArrowUpRight, PhoneCall, Plus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { JoinCallPanel } from "@/components/join-call-panel";
import { useLiveCalls } from "@/lib/use-live-calls";
import { callerLabel, callSummary, formatRelative, isMadeUpCaller } from "@/lib/format";
import type { CallSummary } from "@/lib/types";

export default function HomePage() {
  return (
    <AppShell requires="admin">
      <LiveOperationsView />
    </AppShell>
  );
}

function LiveOperationsView() {
  const { currentWorkspaceId, workspaces, openNewWorkspaceModal } = useAuth();
  const calls = useLiveCalls(currentWorkspaceId);

  const active = calls.filter((c) => c.status === "active" && !isMadeUpCaller(c));
  const today = todayCalls(calls);
  const recent = calls.filter((c) => c.status !== "active").slice(0, 5);

  return (
    <div>
      <div className="relative page">
        <header className="mb-10">
          <h1 className="page-title">
            {workspaces.length === 0
              ? "Welcome to VoiceOps."
              : active.length === 0
                ? "Nothing on the line right now."
                : `${active.length} call${active.length === 1 ? "" : "s"} on the line`}
          </h1>
          <p className="mt-3 max-w-2xl leading-7 text-ink-400">
            {workspaces.length === 0
              ? "Create your first workspace to start configuring an agent and receiving calls."
              : "Running calls show up here as they happen. To try it alone, start a call in one tab and keep this page open in another."}
          </p>
          {workspaces.length === 0 && (
            <button
              type="button"
              onClick={openNewWorkspaceModal}
              className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-accent-400 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-accent-300"
            >
              <Plus className="h-4 w-4" />
              Create your first workspace
            </button>
          )}
        </header>

        <div className="wide:grid wide:grid-cols-[minmax(0,1fr)_auto] wide:gap-x-16">
          <section className="mb-12">
            {active.length === 0 ? (
              <EmptyActive />
            ) : (
              <div className="space-y-3">
                {active.map((c) => (
                  <JoinCallPanel key={c.id} call={c} />
                ))}
              </div>
            )}
          </section>

          <dl className="mb-12 flex flex-wrap gap-x-8 gap-y-5 sm:gap-x-14 wide:pt-8">
            <Stat label="calls today" value={today.count.toString()} />
            <Stat label="finished" value={today.completedCount.toString()} />
            <Stat label="average length" value={today.avgDurationLabel} />
          </dl>
        </div>

        <section>
          <SectionHeader
            title="Recent"
            trailing={
              recent.length > 0 ? (
                <Link
                  href="/calls"
                  className="group inline-flex items-center gap-1 text-[0.8125rem] text-ink-400 transition hover:text-accent-400"
                >
                  All calls
                  <ArrowUpRight className="h-3 w-3 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </Link>
              ) : null
            }
          />
          {recent.length === 0 ? (
            <p className="rounded-xl bg-ink-900 px-4 py-8 text-center text-sm text-ink-500">
              No completed calls yet. Start one on the Call Maya page.
            </p>
          ) : (
            <ul className="divide-y divide-ink-800 overflow-hidden rounded-2xl bg-white">
              {recent.map((c) => (
                <li key={c.id}>
                  <Link
                    href={`/calls?call=${c.id}`}
                    className="grid gap-x-6 gap-y-1 px-5 py-4 transition hover:bg-ink-950 sm:grid-cols-[13.125rem_1fr_auto] sm:items-baseline"
                  >
                    <span className="truncate font-semibold">{callerLabel(c)}</span>
                    <span className="line-clamp-2 text-sm leading-5 text-ink-400 sm:line-clamp-1">
                      {callSummary(c)}
                    </span>
                    <span className="text-sm tabular-nums text-ink-500">
                      {formatDuration(c.duration_ms)}, {formatRelative(c.started_at)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

function EmptyActive() {
  return (
    <div className="on-desk flex flex-wrap items-center justify-between gap-6 rounded-2xl bg-desk p-7 text-white sm:p-9">
      <div>
        <p className="text-2xl font-bold tracking-tight">Waiting for the next call.</p>
        <p className="mt-1 text-desk-soft">It shows up here the moment Maya picks up.</p>
      </div>
      <Link
        href="/call"
        className="flex items-center gap-2.5 rounded-full bg-white px-6 py-3.5 font-bold text-accent-400 transition hover:bg-desk-soft"
      >
        <PhoneCall className="h-5 w-5" />
        Call Maya
      </Link>
    </div>
  );
}

function SectionHeader({
  title,
  trailing,
}: {
  title: string;
  trailing?: React.ReactNode;
}) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-xl font-bold tracking-tight">
        {title}
      </h2>
      {trailing}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col-reverse">
      <dt className="text-ink-400">{label}</dt>
      <dd className="text-4xl font-bold tabular-nums tracking-tight">{value}</dd>
    </div>
  );
}

function todayCalls(all: CallSummary[]) {
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  const today = all.filter((c) => new Date(c.started_at) >= start);
  const completed = today.filter((c) => c.status === "completed");
  const totalMs = completed.reduce((acc, c) => acc + (c.duration_ms ?? 0), 0);
  const avgMs = completed.length > 0 ? Math.round(totalMs / completed.length) : 0;
  return {
    count: today.length,
    completedCount: completed.length,
    avgDurationLabel: completed.length === 0 ? "—" : formatDuration(avgMs),
  };
}

function formatDuration(ms: number | null | undefined): string {
  if (ms == null) return "—";
  if (ms < 1000) return `${ms}ms`;
  const totalSeconds = Math.round(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  if (minutes === 0) return `${seconds}s`;
  return `${minutes}m ${String(seconds).padStart(2, "0")}s`;
}
