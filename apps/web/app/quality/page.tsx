"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Check, Play, X } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { api } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import type { QualityCheck, Scenario } from "@/lib/types";
import { useEventStream } from "@/lib/use-event-stream";
import { useLiveCalls } from "@/lib/use-live-calls";

const POLL_MS = 5000;

export default function QualityPage() {
  return (
    <AppShell requires="admin">
      <QualityView />
    </AppShell>
  );
}

function QualityView() {
  const { currentWorkspaceId } = useAuth();
  const [scenarios, setScenarios] = useState<Scenario[] | null>(null);
  const [starting, setStarting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (currentWorkspaceId === null) return;
    try {
      setScenarios((await api.getQuality(currentWorkspaceId)).scenarios);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [currentWorkspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  useEventStream(currentWorkspaceId !== null, (event) => {
    if (event.type === "quality_run" && event.workspace_id === currentWorkspaceId) reload();
  });

  const running = scenarios?.some((s) => s.last_run?.status === "running") ?? false;

  useEffect(() => {
    if (!running) return;
    const handle = window.setInterval(reload, POLL_MS);
    return () => window.clearInterval(handle);
  }, [running, reload]);

  async function start(key: string) {
    if (currentWorkspaceId === null) return;
    setStarting(key);
    setError(null);
    try {
      await api.startQualityRun(currentWorkspaceId, key);
      await reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setStarting(null);
    }
  }

  const checks = scenarios?.flatMap((s) => s.last_run?.checks ?? []) ?? [];
  const passed = checks.filter((check) => check.passed).length;

  return (
    <div className="page">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="page-title">Quality</h1>
          <p className="mt-3 max-w-2xl leading-7 text-ink-400">
            Made-up callers talk to the receptionist in text, and every call gets a score. They
            book in a separate practice hotel, so your real bookings never change.
          </p>
        </div>
        {checks.length > 0 && (
          <div>
            <p className="text-ink-400">
              <span className="display mr-1 text-5xl tabular-nums text-ink-100">
                {passed} of {checks.length}
              </span>{" "}
              checks passed
            </p>
            <ul aria-hidden className="mt-3 flex flex-wrap gap-1">
              {checks.map((check, i) => (
                <li
                  key={i}
                  className={`h-3 w-3 rotate-45 rounded-[3px] ${check.passed ? "bg-fob-4" : "bg-fob-3"}`}
                />
              ))}
            </ul>
          </div>
        )}
      </header>

      {error && (
        <p role="alert" className="mb-5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
          {error}
        </p>
      )}

      {scenarios === null ? (
        <p className="text-sm text-ink-500">Loading...</p>
      ) : (
        <ul className="grid gap-px overflow-hidden rounded-2xl bg-ink-800 wide:grid-cols-2">
          {scenarios.map((scenario) => (
            <ScenarioRow
              key={scenario.key}
              scenario={scenario}
              workspaceId={currentWorkspaceId}
              disabled={running || starting !== null}
              onStart={() => start(scenario.key)}
            />
          ))}
        </ul>
      )}
    </div>
  );
}

function ScenarioRow({
  scenario,
  workspaceId,
  disabled,
  onStart,
}: {
  scenario: Scenario;
  workspaceId: number | null;
  disabled: boolean;
  onStart: () => void;
}) {
  const run = scenario.last_run;
  const isRunning = run?.status === "running";

  return (
    <li className="grid content-start gap-x-12 gap-y-5 bg-white p-5 sm:p-7 lg:grid-cols-[18.75rem_1fr]">
      <div>
        <h2 className="text-lg font-bold tracking-tight">{scenario.title}</h2>
        <p className="mt-1 leading-6 text-ink-400">{scenario.about}</p>
        <button
          type="button"
          onClick={onStart}
          disabled={disabled}
          aria-label={`Start the caller: ${scenario.title}`}
          className="mt-4 flex h-10 items-center gap-2 rounded-full bg-accent-400 px-4 text-sm font-semibold text-white transition hover:bg-accent-300 disabled:bg-ink-900 disabled:text-ink-500"
        >
          <Play className="h-3.5 w-3.5" />
          {isRunning ? "On the line" : "Start the caller"}
        </button>
      </div>

      <div>
        {!run && <p className="text-ink-500">This caller has not called yet.</p>}
        {isRunning && workspaceId !== null && (
          <RunningCall workspaceId={workspaceId} title={scenario.title} />
        )}
        {run?.status === "failed" && (
          <p className="text-amber-800">
            The last call did not finish, so it has no score. Start it again.
          </p>
        )}
        {run?.status === "done" && (
          <>
            <ul className="space-y-3">
              {run.checks.map((check) => (
                <CheckRow key={check.name} check={check} />
              ))}
            </ul>
            <p className="mt-4 flex gap-4 text-sm text-ink-500">
              {run.call_id !== null && (
                <Link
                  href={`/calls?call=${run.call_id}`}
                  className="font-semibold text-accent-400 underline-offset-4 hover:underline"
                >
                  Read the call
                </Link>
              )}
              {formatRelative(run.created_at)}
            </p>
          </>
        )}
      </div>
    </li>
  );
}

function CheckRow({ check }: { check: QualityCheck }) {
  const Icon = check.passed ? Check : X;
  return (
    <li className="flex gap-3 leading-6">
      <Icon
        aria-label={check.passed ? "Passed" : "Not passed"}
        className={`mt-1 h-4 w-4 shrink-0 ${check.passed ? "text-emerald-700" : "text-rose-700"}`}
      />
      <span className="min-w-0">
        <span className="text-ink-200">{check.name}</span>
        {check.reason && (
          <span className="block text-sm leading-5 text-ink-500">AI judge: {check.reason}</span>
        )}
      </span>
    </li>
  );
}

function RunningCall({ workspaceId, title }: { workspaceId: number; title: string }) {
  const calls = useLiveCalls(workspaceId);
  const call = calls.find((c) => c.status === "active" && c.caller_identity.endsWith(title));
  return (
    <p className="leading-6 text-ink-400" aria-live="polite">
      The caller is on the line. This takes about a minute.{" "}
      {call && (
        <Link
          href={`/calls?call=${call.id}`}
          className="font-medium text-accent-400 underline-offset-2 hover:underline"
        >
          Watch it live
        </Link>
      )}
    </p>
  );
}
