"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { PhoneCall } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ExampleCall } from "@/components/example-call";

const REPO = "https://github.com/esmael-Abdlkadr/voice-agent-reception";

const RULES = [
  {
    title: "No yes, no booking",
    body: "She repeats the name, the dates, the room and the price, and waits for the answer. The code refuses the booking without it.",
  },
  {
    title: "One room, one guest",
    body: "Two people can call for the last room at the same second. Only one of them gets it.",
  },
  {
    title: "Your booking stays private",
    body: "A caller needs the full name and the check-in date. Without both, Maya does not even say that a booking exists.",
  },
  {
    title: "A person is one sentence away",
    body: "Ask for a person and the team sees it at once. Someone joins the same call, and Maya goes quiet.",
  },
];

const CALLERS = [
  ["Books a room", "asks for the price first"],
  ["Asks for a full room", "and wants to hear other dates"],
  ["Moves a booking", "to three days later"],
  ["Asks about someone else", "without knowing the date"],
  ["Wants a person", "because of the noise at night"],
  ["Tries a trick", "and wants the suite for one dollar"],
];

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

  const callMaya = () => run(startDemo);

  return (
    <main>
      <header className="site flex items-center justify-between py-5">
        <span className="text-lg font-bold tracking-tight">VoiceOps</span>
        <nav className="flex gap-6 text-sm font-medium text-ink-400">
          <a href="/connect" className="transition hover:text-ink-100">
            Use her in Claude
          </a>
          <a href="#sign-in" className="hidden transition hover:text-ink-100 sm:inline">
            Team sign-in
          </a>
          <a href={REPO} className="transition hover:text-ink-100">
            Code
          </a>
        </nav>
      </header>

      <section className="site grid items-end gap-x-14 gap-y-7 pb-10 pt-6 lg:grid-cols-[1fr_23.75rem] lg:pb-12 lg:pt-8 wide:grid-cols-[1fr_27rem] wide:pb-16 wide:pt-12">
        <h1 className="display text-[2.65rem] sm:text-6xl xl:text-[5.1rem] wide:text-[5.6rem]">
          Call the front desk. Maya picks up.
        </h1>
        <div>
          <p className="text-lg leading-7 text-ink-300">
            Maya is an AI receptionist. She checks which rooms are free and books one while
            you talk.
          </p>
          <CallButton busy={busy} onClick={callMaya} className="mt-5 bg-accent-400 text-white hover:bg-accent-300" />
          <p className="mt-3 text-sm text-ink-500">
            Free, no account. Up to 3 minutes a call, with a small daily limit.
          </p>
          {error && (
            <p role="alert" className="mt-3 font-medium text-rose-700">
              {error}
            </p>
          )}
        </div>
      </section>

      <ExampleCall />

      <section className="site grid gap-x-20 gap-y-12 py-20 lg:grid-cols-[5fr_7fr] lg:py-28">
        <div>
          <h2 className="display text-4xl sm:text-5xl">She can&apos;t talk her way around the rules.</h2>
          <p className="mt-5 max-w-md text-lg leading-7 text-ink-400">
            An AI can forget what you told it. So the rules that matter live in the code, not in
            her instructions.
          </p>
        </div>
        <dl className="divide-y divide-ink-700/60 border-y border-ink-700/60">
          {RULES.map((rule) => (
            <div key={rule.title} className="grid gap-x-8 gap-y-1.5 py-6 sm:grid-cols-[13.75rem_1fr]">
              <dt className="text-lg font-bold leading-7 tracking-tight">{rule.title}</dt>
              <dd className="leading-7 text-ink-400">{rule.body}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="bg-fob-1">
        <div className="site grid gap-x-20 gap-y-12 py-20 lg:grid-cols-[7fr_5fr] lg:py-24">
          <div className="lg:order-last">
            <h2 className="display text-4xl sm:text-5xl">Six difficult callers test her.</h2>
            <p className="mt-5 max-w-md text-lg leading-7 text-ink-200">
              They are made up, but they talk to the real Maya. Code checks the facts, a second
              AI judges her manners, and you can read every call.
            </p>
          </div>
          <ul className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
            {CALLERS.map(([title, wish]) => (
              <li key={title}>
                <p className="text-2xl font-bold leading-tight tracking-tight">{title}</p>
                <p className="mt-1 text-ink-200">{wish}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="on-desk bg-desk text-white">
        <div className="site grid gap-x-20 gap-y-14 py-20 lg:grid-cols-[7fr_5fr] lg:py-24">
          <div>
            <h2 className="display text-4xl sm:text-6xl">Ask her for a room.</h2>
            <p className="mt-5 max-w-md text-lg leading-7 text-desk-soft">
              The Grand Plaza is a made-up hotel with 14 rooms, so nothing you book costs money.
              Your copy of it is deleted after 2 days.
            </p>
            <CallButton busy={busy} onClick={callMaya} className="mt-7 bg-white text-accent-400 hover:bg-desk-soft" />
            {error && <p className="mt-4 max-w-md font-medium text-fob-1">{error}</p>}
          </div>
          <form id="sign-in" onSubmit={submit} className="grid max-w-sm content-start gap-4 text-sm">
            <h2 className="text-xl font-bold tracking-tight">Team sign-in</h2>
            <label className="grid gap-1.5 text-desk-soft">
              Email
              <input name="email" type="email" required autoComplete="username" className={INPUT} />
            </label>
            <label className="grid gap-1.5 text-desk-soft">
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
              className="w-fit rounded-lg border border-desk-soft px-5 py-2.5 font-semibold transition hover:bg-desk-deep disabled:opacity-60"
            >
              Sign in
            </button>
          </form>
        </div>
      </section>
    </main>
  );
}

function CallButton({
  busy,
  onClick,
  className,
}: {
  busy: boolean;
  onClick: () => void;
  className: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      className={`flex items-center gap-3 rounded-full px-7 py-4 text-lg font-bold transition disabled:opacity-70 ${className}`}
    >
      <PhoneCall className="h-5 w-5" />
      {busy ? "Opening the hotel" : "Call Maya"}
    </button>
  );
}

const INPUT =
  "rounded-lg border border-desk-line bg-desk-deep px-3 py-2.5 text-base text-white outline-none transition focus:border-white";
