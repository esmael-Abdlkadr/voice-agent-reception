"use client";

import { useEffect, useRef, useState } from "react";
import {
  LiveKitRoom,
  RoomAudioRenderer,
  useLocalParticipant,
  useTranscriptions,
  useVoiceAssistant,
} from "@livekit/components-react";
import { Mic, MicOff } from "lucide-react";
import type { RoomToken } from "@/lib/types";

const STATE_LABELS: Record<string, string> = {
  connecting: "Connecting",
  initializing: "Connecting",
  "pre-connect-buffering": "Connecting",
  listening: "Listening",
  thinking: "Thinking",
  speaking: "Speaking",
};

export function CallRoom({
  connection,
  asPerson = false,
  onEnd,
}: {
  connection: RoomToken;
  asPerson?: boolean;
  onEnd: () => void;
}) {
  const [micError, setMicError] = useState(false);

  return (
    <LiveKitRoom
      key={connection.identity}
      token={connection.token}
      serverUrl={connection.url}
      connect
      audio={{ echoCancellation: true, noiseSuppression: true, autoGainControl: true }}
      video={false}
      onDisconnected={onEnd}
      onMediaDeviceFailure={() => setMicError(true)}
    >
      <CallStage asPerson={asPerson} connection={connection} micError={micError} />
      <RoomAudioRenderer />
    </LiveKitRoom>
  );
}

function CallStage({
  asPerson,
  connection,
  micError,
}: {
  asPerson: boolean;
  connection: RoomToken;
  micError: boolean;
}) {
  const { state } = useVoiceAssistant();
  const { localParticipant, isMicrophoneEnabled } = useLocalParticipant();
  const lines = useTranscriptions();
  const list = useRef<HTMLOListElement>(null);
  const secondsLeft = useSecondsLeft(connection.max_seconds);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [lines]);

  return (
    <div className="border-t border-ink-800 px-5 py-5">
      <div className="mb-4 flex flex-wrap items-center gap-4 text-sm">
        <span className="font-medium text-ink-100" aria-live="polite">
          {asPerson ? "You are on the call" : (STATE_LABELS[state] ?? "Connected")}
        </span>
        <button
          type="button"
          onClick={() => localParticipant.setMicrophoneEnabled(!isMicrophoneEnabled)}
          className="flex items-center gap-1.5 rounded-lg border border-ink-800 px-2.5 py-1.5 text-xs text-ink-300 transition hover:bg-ink-900"
        >
          {isMicrophoneEnabled ? (
            <Mic className="h-3.5 w-3.5 text-accent-400" />
          ) : (
            <MicOff className="h-3.5 w-3.5 text-rose-700" />
          )}
          {isMicrophoneEnabled ? "Microphone on" : "Microphone off"}
        </button>
        {secondsLeft !== null && (
          <span className="ml-auto text-xs tabular-nums text-ink-500">
            {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, "0")} left
          </span>
        )}
      </div>

      {micError && (
        <p className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-700">
          The microphone is blocked. Allow it in your browser&apos;s address bar, then start
          the call again.
        </p>
      )}

      {lines.length > 0 ? (
        <ol ref={list} className="max-h-72 space-y-2.5 overflow-y-auto">
          {lines.map((line) => {
            const fromAgent = line.participantInfo.identity.startsWith("agent-");
            return (
              <li
                key={line.streamInfo.id}
                className={`w-fit max-w-[85%] rounded-xl px-3.5 py-2 text-sm leading-6 text-ink-100 ${
                  fromAgent ? "bg-ink-900" : "ml-auto bg-accent-400/10"
                }`}
              >
                {line.text}
              </li>
            );
          })}
        </ol>
      ) : (
        <p className="text-sm text-ink-500">What you both say appears here.</p>
      )}
    </div>
  );
}

function useSecondsLeft(maxSeconds: number | null): number | null {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (maxSeconds === null) return;
    const started = Date.now();
    const handle = window.setInterval(
      () => setElapsed(Math.floor((Date.now() - started) / 1000)),
      1000
    );
    return () => window.clearInterval(handle);
  }, [maxSeconds]);

  return maxSeconds === null ? null : Math.max(maxSeconds - elapsed, 0);
}
