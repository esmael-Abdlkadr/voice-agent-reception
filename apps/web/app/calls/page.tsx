"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2, PhoneCall, Plus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { CallTimeline, timelineOf } from "@/components/call-timeline";
import { EmptyPage } from "@/components/empty-page";
import { useAuth } from "@/components/auth-provider";
import { JoinCallPanel } from "@/components/join-call-panel";
import { StatusTag } from "@/components/status-tag";
import { api } from "@/lib/api";
import { useCallStream, type StreamedTool, type StreamedTurn } from "@/lib/use-call-stream";
import { callerLabel, callSummary, formatRelative, isMadeUpCaller } from "@/lib/format";
import type { CallDetail, CallStatus, CallSummary } from "@/lib/types";

type StatusFilter = "all" | CallStatus;

const STATUS_FILTERS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "completed", label: "Finished" },
  { value: "active", label: "On the line" },
  { value: "escalated", label: "Asked for a person" },
  { value: "failed", label: "Dropped" },
];

export default function CallsPage() {
  return (
    <AppShell>
      <Suspense fallback={null}>
        <CallsView />
      </Suspense>
    </AppShell>
  );
}

function CallsView() {
  const { currentWorkspaceId, workspaces, openNewWorkspaceModal } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const callIdParam = searchParams.get("call");
  const initialCallId = callIdParam ? Number(callIdParam) : null;

  const [calls, setCalls] = useState<CallSummary[] | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(initialCallId);
  const [detail, setDetail] = useState<CallDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fromUrl = callIdParam ? Number(callIdParam) : null;
    if (fromUrl !== selectedId) {
      setSelectedId(fromUrl);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [callIdParam]);

  function selectCall(id: number) {
    setSelectedId(id);
    const sp = new URLSearchParams(Array.from(searchParams.entries()));
    sp.set("call", String(id));
    router.replace(`/calls?${sp.toString()}`, { scroll: false });
  }

  const reload = useCallback(async () => {
    if (currentWorkspaceId === null) {
      setCalls(null);
      return;
    }
    try {
      const list = await api.listCalls(currentWorkspaceId);
      setCalls(list);
      setSelectedId((prev) => {
        if (prev !== null && list.some((c) => c.id === prev)) return prev;
        return list[0]?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [currentWorkspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  useEffect(() => {
    if (currentWorkspaceId === null) return;
    const handle = window.setInterval(() => !document.hidden && reload(), 10_000);
    return () => window.clearInterval(handle);
  }, [reload, currentWorkspaceId]);

  const refetchDetail = useCallback(() => {
    if (selectedId === null || currentWorkspaceId === null) return;
    api
      .getCall(currentWorkspaceId, selectedId)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, [selectedId, currentWorkspaceId]);

  useEffect(() => {
    if (selectedId === null || currentWorkspaceId === null) {
      setDetail(null);
      return;
    }
    setDetailLoading(true);
    api
      .getCall(currentWorkspaceId, selectedId)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : String(err)))
      .finally(() => setDetailLoading(false));
  }, [selectedId, currentWorkspaceId]);

  const isLive = detail?.status === "active";

  useEffect(() => {
    if (!isLive) return;
    const handle = window.setInterval(refetchDetail, 5000);
    return () => window.clearInterval(handle);
  }, [isLive, refetchDetail]);

  const live = useCallStream(currentWorkspaceId, selectedId, isLive);

  const filtered = useMemo(() => {
    if (!calls) return [];
    if (statusFilter === "all") return calls;
    return calls.filter((c) => c.status === statusFilter);
  }, [calls, statusFilter]);

  if (currentWorkspaceId === null) {
    return (
      <EmptyPage
        title={workspaces.length === 0 ? "No workspaces yet" : "No workspace selected"}
        body={
          workspaces.length === 0
            ? "Create your first workspace before reviewing calls."
            : "Pick a workspace from the sidebar to see its calls."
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

  return (
    <div className="flex flex-col lg:h-screen">
      <header className="border-b border-ink-800 px-5 pb-6 pt-8 sm:px-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="page-title">
              Calls
            </h1>
            <p className="mt-3 max-w-2xl leading-7 text-ink-400">
              What was said, and what Maya did about it.
            </p>
          </div>
          <div role="group" aria-label="Show" className="flex max-w-full gap-1 overflow-x-auto">
            {STATUS_FILTERS.map((f) => {
              const active = statusFilter === f.value;
              return (
                <button
                  key={f.value}
                  type="button"
                  onClick={() => setStatusFilter(f.value)}
                  aria-pressed={active}
                  className={`h-9 shrink-0 rounded-lg px-3 text-sm font-medium transition ${
                    active ? "bg-ink-100 text-white" : "text-ink-400 hover:bg-ink-900 hover:text-ink-100"
                  }`}
                >
                  {f.label}
                </button>
              );
            })}
          </div>
        </div>
        {error && (
          <p className="mt-3 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
            {error}
          </p>
        )}
      </header>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <aside className="max-h-80 w-full shrink-0 overflow-y-auto border-b border-ink-800 bg-white lg:max-h-none lg:w-[21.25rem] wide:w-[26rem] lg:border-b-0 lg:border-r">
          {calls === null ? (
            <p className="px-5 py-4 text-sm text-ink-500">Loading...</p>
          ) : filtered.length === 0 ? (
            <div className="grid place-items-center px-6 py-20 text-center">
              <PhoneCall className="mb-2 h-5 w-5 text-ink-600" />
              <p className="text-sm font-medium text-ink-200">
                {calls.length === 0 ? "No calls yet" : "No calls match this filter"}
              </p>
              <p className="mt-1 max-w-[16.25rem] text-[0.8125rem] text-ink-500">
                {calls.length === 0
                  ? "Calls show up here once a caller talks to the agent. Try one yourself on the Call Maya page."
                  : "Try All to see everything in this workspace."}
              </p>
            </div>
          ) : (
            <ul className="divide-y divide-ink-800/60">
              {filtered.map((c) => (
                <li key={c.id}>
                  <button
                    type="button"
                    onClick={() => selectCall(c.id)}
                    aria-current={selectedId === c.id ? "true" : undefined}
                    className={`w-full px-5 py-4 text-left transition ${
                      selectedId === c.id ? "bg-ink-900" : "hover:bg-ink-950"
                    }`}
                  >
                    <span className="flex items-baseline justify-between gap-3">
                      <span className="truncate font-semibold">{callerLabel(c)}</span>
                      <span className="shrink-0 text-[0.8125rem] tabular-nums text-ink-500">
                        {formatRelative(c.started_at)}
                      </span>
                    </span>
                    <span className="mt-1 line-clamp-2 text-sm leading-5 text-ink-400">
                      {callSummary(c)}
                    </span>
                    {c.status !== "completed" && (
                      <span className="mt-2 block">
                        <StatusTag status={c.status} />
                      </span>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section className="min-w-0 flex-1 overflow-y-auto">
          {selectedId === null ? (
            <EmptyState
              icon={<PhoneCall className="h-5 w-5" />}
              title="Pick a call"
              body="Select a call on the left to read its transcript."
            />
          ) : detailLoading || detail === null ? (
            <div className="grid place-items-center py-16 text-sm text-ink-500">
              <Loader2 className="mb-2 h-5 w-5 animate-spin" />
              Loading call...
            </div>
          ) : (
            <CallDetailPanel
              call={detail}
              liveTurns={live.turns}
              liveTools={live.tools}
            />
          )}
        </section>
      </div>
    </div>
  );
}

function CallDetailPanel({
  call,
  liveTurns,
  liveTools,
}: {
  call: CallDetail;
  liveTurns: StreamedTurn[];
  liveTools: StreamedTool[];
}) {
  const isLive = call.status === "active";
  const moments = timelineOf(call, liveTurns, liveTools);

  return (
    <article
      className={`mx-auto max-w-[84rem] px-5 py-8 sm:px-10 ${
        isLive ? "" : "wide:grid wide:grid-cols-[minmax(0,1fr)_24rem] wide:grid-rows-[auto_1fr] wide:gap-x-16"
      }`}
    >
      <header>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h2 className="text-3xl font-bold tracking-tight">{callerLabel(call)}</h2>
          <StatusTag status={call.status} />
        </div>
        <p className="mt-1.5 text-ink-500">
          {new Date(call.started_at).toLocaleString("en-US", {
            dateStyle: "medium",
            timeStyle: "short",
          })}
          {call.duration_ms !== null && `, ${formatDuration(call.duration_ms)}`}
          {call.outcome === "person_joined" && ", a person joined the call"}
        </p>
      </header>

      {isLive && !isMadeUpCaller(call) && (
        <div className="mt-6">
          <JoinCallPanel call={call} />
        </div>
      )}

      {!isLive && (
        <div className="mt-6 max-w-2xl wide:col-start-2 wide:row-span-2 wide:row-start-1 wide:mt-0 wide:self-start wide:rounded-2xl wide:bg-white wide:p-7">
          <p className="text-xl font-medium leading-8 text-ink-200">{callSummary(call)}</p>
          {call.escalation_reason && (
            <p className="mt-3 leading-7 text-ink-400">
              Why a person was called: {call.escalation_reason}
            </p>
          )}
        </div>
      )}

      <div>
        <section className="mt-9 border-t border-ink-800 pt-7">
          <h3 className="mb-5 text-lg font-bold">Transcript</h3>
          {moments.length === 0 ? (
            <p className="text-ink-500">
              {isLive
                ? "Waiting for the first words."
                : "Nothing was said. The caller may have hung up first."}
            </p>
          ) : (
            <CallTimeline moments={moments} guest={call.caller_name?.split(" ")[0] ?? "Guest"} />
          )}
        </section>

        <details className="mt-10 border-t border-ink-800 pt-5 text-sm text-ink-400">
          <summary className="w-fit cursor-pointer font-medium transition hover:text-ink-100">
            Technical details
          </summary>
          <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5">
            <dt>Caller</dt>
            <dd className="break-all font-mono text-[0.8125rem]">{call.caller_identity}</dd>
            <dt>Voice room</dt>
            <dd className="break-all font-mono text-[0.8125rem]">{call.livekit_room_id}</dd>
            <dt>Outcome</dt>
            <dd>{call.outcome ?? "None"}</dd>
          </dl>
        </details>
      </div>
    </article>
  );
}

function EmptyState({
  icon,
  title,
  body,
}: {
  icon: React.ReactNode;
  title: string;
  body: string;
}) {
  return (
    <div className="grid place-items-center py-20 text-center">
      <div className="mb-3 grid h-12 w-12 place-items-center rounded-full border border-ink-800 bg-white text-ink-500">
        {icon}
      </div>
      <h2 className="text-base font-medium text-ink-100">{title}</h2>
      <p className="mt-1 max-w-sm text-sm text-ink-500">{body}</p>
    </div>
  );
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
