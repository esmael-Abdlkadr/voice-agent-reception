"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Check, Copy } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { api, API_BASE_URL } from "@/lib/api";
import type { ConnectorRequestInfo } from "@/lib/types";

const ADDRESS = `${API_BASE_URL}/mcp`;

const ASK = [
  "Which rooms are free this weekend for two people?",
  "Book the cheapest one for Laura Rossi.",
  "Move my booking one day later.",
];

export default function ConnectPage() {
  const [request, setRequest] = useState<string | null>(null);

  useEffect(() => {
    setRequest(new URLSearchParams(window.location.search).get("request") ?? "");
  }, []);

  return (
    <main className="min-h-screen">
      <header className="site py-5">
        <Link href="/login" className="text-lg font-bold tracking-tight">
          VoiceOps
        </Link>
      </header>
      <div className="site pb-20 pt-6 lg:pt-12">
        {request === "" && <HowTo />}
        {request && <Consent request={request} />}
      </div>
    </main>
  );
}

function HowTo() {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(ADDRESS);
    setCopied(true);
  }

  return (
    <div className="max-w-3xl">
      <h1 className="display text-4xl sm:text-6xl">Book a room without leaving your chat.</h1>
      <p className="mt-5 max-w-xl text-lg leading-7 text-ink-300">
        Add the hotel to Claude as a custom connector. Claude can then see the free rooms and book
        one, with the same rules that Maya follows on a call.
      </p>
      <div className="mt-8 flex flex-wrap items-center gap-3 rounded-2xl bg-white p-3 sm:pl-5">
        <code className="w-full min-w-0 break-all p-2 font-mono text-[0.95rem] sm:w-auto sm:flex-1 sm:p-0">{ADDRESS}</code>
        <button
          type="button"
          onClick={copy}
          className="flex items-center gap-2 rounded-full bg-accent-400 px-5 py-3 font-semibold text-white transition hover:bg-accent-300"
        >
          {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
          {copied ? "Copied" : "Copy address"}
        </button>
      </div>
      <p className="mt-4 max-w-xl leading-7 text-ink-400">
        In Claude, open the connector settings, add a custom connector and paste the address. Then
        click Connect. You need no account here.
      </p>
      <h2 className="mt-12 text-2xl font-bold tracking-tight">Then ask</h2>
      <ul className="mt-3 divide-y divide-ink-700/60 border-y border-ink-700/60 text-lg">
        {ASK.map((line) => (
          <li key={line} className="py-4">
            {line}
          </li>
        ))}
      </ul>
      <p className="mt-6 max-w-xl leading-7 text-ink-400">
        The hotel is made up, so nothing you book costs money. Your copy of it is deleted after 2
        days.
      </p>
    </div>
  );
}

function Consent({ request }: { request: string }) {
  const { status, user, workspaces, currentWorkspaceId, startDemo } = useAuth();
  const [info, setInfo] = useState<ConnectorRequestInfo | null>(null);
  const [allowed, setAllowed] = useState(false);
  const [error, setError] = useState("");

  const fail = (err: unknown) => {
    setAllowed(false);
    setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
  };

  useEffect(() => {
    api.describeConnection(request).then(setInfo).catch(fail);
  }, [request]);

  useEffect(() => {
    if (!allowed || status !== "authenticated" || currentWorkspaceId === null) return;
    api
      .allowConnection(request, currentWorkspaceId)
      .then((answer) => window.location.assign(answer.redirect_url))
      .catch(fail);
  }, [allowed, status, currentWorkspaceId, request]);

  function allow() {
    setError("");
    setAllowed(true);
    if (status === "anonymous") startDemo().catch(fail);
  }

  if (!info) {
    return (
      <p role={error ? "alert" : "status"} className="max-w-xl text-lg text-ink-300">
        {error || "Opening the request..."}
      </p>
    );
  }

  const hotel = workspaces.find((w) => w.id === currentWorkspaceId)?.name;
  const isTeam = status === "authenticated" && user !== null && !user.is_guest;

  return (
    <div className="max-w-xl">
      <h1 className="display text-4xl sm:text-5xl">
        Let {info.client_name} work at the front desk?
      </h1>
      <p className="mt-5 text-lg leading-7 text-ink-300">
        It can see the free rooms of {isTeam && hotel ? hotel : "your demo hotel"}, answer from the
        hotel&apos;s documents, and book, move or cancel a stay when you ask for it.
      </p>
      <p className="mt-3 leading-7 text-ink-400">
        {isTeam
          ? "Bookings are saved in your workspace. Only continue if you started this yourself."
          : "The hotel is made up and nothing costs money. Your copy is deleted after 2 days."}
      </p>
      <div className="mt-8 flex flex-wrap gap-3">
        <button
          type="button"
          onClick={allow}
          disabled={allowed || status === "checking"}
          className="rounded-full bg-accent-400 px-7 py-4 text-lg font-bold text-white transition hover:bg-accent-300 disabled:opacity-70"
        >
          {allowed ? "Opening the hotel" : "Allow"}
        </button>
        <a
          href={info.refuse_url}
          className="rounded-full border border-ink-700 px-7 py-4 text-lg font-semibold transition hover:bg-ink-900"
        >
          Do not allow
        </a>
      </div>
      <p className="mt-5 text-ink-500">You go back to {info.returns_to}.</p>
      {error && (
        <p role="alert" className="mt-4 font-medium text-rose-700">
          {error}
        </p>
      )}
    </div>
  );
}
