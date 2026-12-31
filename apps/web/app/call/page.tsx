"use client";

import { useCallback, useEffect, useState } from "react";
import { Mic, Plus } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { EmptyPage } from "@/components/empty-page";
import { useAuth } from "@/components/auth-provider";
import { CallDesk } from "@/components/call-desk";
import { api } from "@/lib/api";
import type { Agent } from "@/lib/types";

export default function CallPage() {
  return (
    <AppShell requires="viewer">
      <CallConsole />
    </AppShell>
  );
}

function CallConsole() {
  const { currentWorkspaceId, workspaces, openNewWorkspaceModal } = useAuth();
  const [agents, setAgents] = useState<Agent[] | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (currentWorkspaceId === null) {
      setAgents(null);
      return;
    }
    setError(null);
    try {
      const list = await api.listAgents(currentWorkspaceId);
      const active = list.filter((a) => a.is_active);
      setAgents(active);
      setSelectedId((prev) => {
        if (prev !== null && active.some((a) => a.id === prev)) return prev;
        const asked = Number(new URLSearchParams(window.location.search).get("agent"));
        return (active.find((a) => a.id === asked) ?? active[0])?.id ?? null;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [currentWorkspaceId]);

  useEffect(() => {
    reload();
  }, [reload]);

  if (currentWorkspaceId === null) {
    return (
      <EmptyPage
        title={workspaces.length === 0 ? "No workspaces yet" : "No workspace selected"}
        body={
          workspaces.length === 0
            ? "Ask an administrator to add you to a workspace, then you can place a call."
            : "Pick a workspace from the sidebar to place a call."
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

  if (agents === null && !error) {
    return <EmptyPage title="Loading agents..." body="" />;
  }

  const selected = agents?.find((a) => a.id === selectedId) ?? null;

  if (error) return <EmptyPage title="The call page did not load" body={error} />;

  if (!agents || !selected) {
    return (
      <EmptyPage
        title="No active agent"
        body="An administrator needs to set one up on the Agent page before you can call."
      />
    );
  }

  return (
    <div className="flex flex-1 flex-col">
      {agents.length > 1 && (
        <label className="flex items-center gap-3 px-5 py-3 text-sm font-medium sm:px-10">
          Agent
          <select
            value={selected.id}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="rounded-lg border border-ink-700 bg-white px-3 py-2"
          >
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <CallDesk
        key={`${currentWorkspaceId}-${selected.id}`}
        workspaceId={currentWorkspaceId}
        agentId={selected.id}
        agentName={selected.name}
      />
    </div>
  );
}
