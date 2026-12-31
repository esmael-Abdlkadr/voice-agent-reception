"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { PhoneCall } from "lucide-react";
import { useAuth } from "@/components/auth-provider";

const STEPS = [
  {
    title: "It answers from documents",
    body: "Ask about prices, rules or opening hours. The agent looks them up first. If the answer is not there, it says so.",
  },
  {
    title: "It gets things done",
    body: "It takes a booking step by step, repeats it back and saves it. It can also find a booking by name.",
  },
  {
    title: "It brings in a person",
    body: "Ask for a person and the team sees it at once. Someone joins the same call and the agent steps back.",
  },
];

const REPO = "https://github.com/esmael-Abdlkadr/voice-agent-reception";

export default function LoginPage() {
  const router = useRouter();
  const { login, startDemo, status } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (status === "authenticated") router.replace("/call");
  }, [router, status]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(() => login(String(form.get("email")), String(form.get("password"))));
  }

  return (
    <main className="mx-auto max-w-5xl px-5 pb-20 sm:px-8">
      <header className="flex items-center justify-between py-6 text-sm">
        <span className="font-semibold tracking-tight">VoiceOps</span>
        <a href={REPO} className="text-ink-400 transition hover:text-ink-100">
          Code
        </a>
      </header>

      <section className="py-14 sm:py-24">
        <h1 className="max-w-3xl text-4xl font-semibold leading-[1.08] tracking-tight sm:text-6xl">
          An AI receptionist you can call right now.
        </h1>
        <p className="mt-6 max-w-xl text-lg leading-8 text-ink-400">
          Talk to Maya at The Grand Plaza, a made-up hotel. Ask about rooms, make a booking,
          or ask for a person.
        </p>
        <div className="mt-9 flex flex-wrap items-center gap-x-5 gap-y-3">
          <button
            type="button"
            onClick={() => run(startDemo)}
            disabled={busy}
            className="flex items-center gap-2.5 rounded-full bg-accent-400 px-6 py-3.5 text-base font-medium text-white transition hover:bg-accent-300 disabled:opacity-60"
          >
            <PhoneCall className="h-5 w-5" />
            {busy ? "Opening" : "Try it without an account"}
          </button>
          <p className="max-w-xs text-sm text-ink-500">
            Free. Calls last up to 3 minutes, with a small daily limit.
          </p>
        </div>
        {error && (
          <p role="alert" className="mt-5 text-sm text-rose-700">
            {error}
          </p>
        )}
      </section>

      <section className="grid gap-10 border-t border-ink-800 py-12 sm:grid-cols-3">
        {STEPS.map((step) => (
          <div key={step.title}>
            <h2 className="font-medium">{step.title}</h2>
            <p className="mt-2 text-sm leading-6 text-ink-400">{step.body}</p>
          </div>
        ))}
      </section>

      <details className="border-t border-ink-800 pt-6 text-sm">
        <summary className="cursor-pointer text-ink-400 hover:text-ink-100">Team sign-in</summary>
        <form onSubmit={submit} className="mt-5 grid max-w-sm gap-4">
          <label className="grid gap-1.5 text-ink-300">
            Email
            <input name="email" type="email" required autoComplete="username" className={INPUT} />
          </label>
          <label className="grid gap-1.5 text-ink-300">
            Password
            <input
              name="password"
              type="password"
              required
              autoComplete="current-password"
              className={INPUT}
            />
          </label>
          <button
            type="submit"
            disabled={busy}
            className="w-fit rounded-lg border border-ink-700 px-4 py-2.5 font-medium transition hover:bg-ink-900 disabled:opacity-60"
          >
            Sign in
          </button>
        </form>
      </details>
    </main>
  );
}

const INPUT =
  "rounded-lg border border-ink-800 bg-white px-3 py-2.5 text-ink-100 outline-none transition focus:border-accent-400/60 focus:shadow-glow";
