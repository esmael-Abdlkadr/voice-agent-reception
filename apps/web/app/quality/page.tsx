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
    <div className="mx-auto max-w-4xl px-4 pb-16 pt-8 sm:px-8">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink-100">Quality</h1>
          <p className="mt-1 max-w-xl text-sm text-ink-400">
            Made-up callers talk to the receptionist in text, and every call gets a score. They
            book in a separate practice hotel, so your real bookings never change.
          </p>
        </div>
        {checks.length > 0 && (
          <p className="text-sm text-ink-400">
            <span className="text-2xl font-semibold tabular-nums text-ink-100">
              {passed} of {checks.length}
            </span>{" "}
            checks passed
          </p>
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
        <ul className="divide-y divide-ink-800 rounded-2xl border border-ink-800 bg-white">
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
    <li className="p-5">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h2 className="text-base font-medium text-ink-100">{scenario.title}</h2>
          <p className="mt-0.5 text-sm text-ink-400">{scenario.about}</p>
        </div>
        <button
          type="button"
          onClick={onStart}
          disabled={disabled}
          aria-label={`Start the caller: ${scenario.title}`}
          className="flex shrink-0 items-center gap-1.5 rounded-lg border border-ink-800 px-3 py-2 text-sm text-ink-300 transition hover:bg-ink-900 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {isRunning ? "On the line" : "Start"}
        </button>
      </div>

      {isRunning && workspaceId !== null && (
        <RunningCall workspaceId={workspaceId} title={scenario.title} />
      )}
      {run?.status === "failed" && (
        <p className="mt-4 text-sm text-amber-800">
          The last call did not finish, so it has no score. Start it again.
        </p>
      )}
      {run?.status === "done" && (
        <>
          <ul className="mt-4 space-y-2">
            {run.checks.map((check) => (
              <CheckRow key={check.name} check={check} />
            ))}
          </ul>
          <p className="mt-3 text-xs text-ink-500">
            {formatRelative(run.created_at)}
            {run.call_id !== null && (
              <>
                {" · "}
                <Link
                  href={`/calls?call=${run.call_id}`}
                  className="font-medium text-accent-400 underline-offset-2 hover:underline"
                >
                  Read the call
                </Link>
              </>
            )}
          </p>
        </>
      )}
    </li>
  );
}

function CheckRow({ check }: { check: QualityCheck }) {
  const Icon = check.passed ? Check : X;
  return (
    <li className="flex gap-2.5 text-sm">
      <Icon
        aria-label={check.passed ? "Passed" : "Not passed"}
        className={`mt-0.5 h-4 w-4 shrink-0 ${check.passed ? "text-accent-400" : "text-rose-700"}`}
      />
      <span className="min-w-0">
        <span className="text-ink-200">{check.name}</span>
        {check.reason && (
          <span className="block text-xs leading-5 text-ink-500">AI judge: {check.reason}</span>
        )}
      </span>
    </li>
  );
}

function RunningCall({ workspaceId, title }: { workspaceId: number; title: string }) {
  const calls = useLiveCalls(workspaceId);
  const call = calls.find((c) => c.status === "active" && c.caller_identity.endsWith(title));
  return (
    <p className="mt-4 text-sm text-ink-400" aria-live="polite">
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
