"use client";

import { useEffect, useRef, useState } from "react";
import {
  LiveKitRoom,
  RoomAudioRenderer,
  useLocalParticipant,
  useTrackVolume,
  useTranscriptions,
  useVoiceAssistant,
} from "@livekit/components-react";
import { Mic, MicOff, PhoneOff } from "lucide-react";
import type { RoomToken } from "@/lib/types";

const STATE_LABELS: Record<string, string> = {
  connecting: "Connecting",
  initializing: "Connecting",
  "pre-connect-buffering": "Connecting",
  listening: "Listening",
  thinking: "Thinking",
  speaking: "Speaking",
};

const VOICE_BARS = [0.45, 0.8, 1, 0.7, 0.4];

type StageProps = {
  connection: RoomToken;
  asPerson?: boolean;
  onEnd: () => void;
  onVolume?: (volume: number) => void;
};

export function CallRoom(props: StageProps) {
  const { connection, onEnd } = props;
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
      <CallStage {...props} micError={micError} />
      <RoomAudioRenderer />
    </LiveKitRoom>
  );
}

function CallStage({
  asPerson = false,
  connection,
  onEnd,
  onVolume,
  micError,
}: StageProps & { micError: boolean }) {
  const { state, audioTrack } = useVoiceAssistant();
  const { localParticipant, isMicrophoneEnabled } = useLocalParticipant();
  const transcriptions = useTranscriptions();
  const lines = joinLines(transcriptions, asPerson);
  const list = useRef<HTMLOListElement>(null);
  const secondsLeft = useSecondsLeft(connection.max_seconds);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [transcriptions]);

  return (
    <div className="flex h-full flex-col">
      {micError && (
        <p role="alert" className="mb-4 rounded-lg bg-white px-4 py-3 text-sm font-medium text-rose-700">
          The microphone is blocked. Allow it in your browser&apos;s address bar, then start
          the call again.
        </p>
      )}

      <ol
        ref={list}
        aria-label="Conversation"
        className="h-64 space-y-3 overflow-y-auto pr-2 [mask-image:linear-gradient(to_bottom,transparent,black_2.5rem)] sm:h-72 wide:h-96"
      >
        <li aria-hidden className="h-8" />
        {lines.length === 0 && (
          <li className="text-2xl font-semibold leading-snug tracking-tight text-desk-soft sm:text-3xl">
            {asPerson ? "Say hello to the caller." : "Ringing the front desk."}
          </li>
        )}
        {lines.map((line, i) => (
          <li
            key={line.id}
            className={
              i === lines.length - 1
                ? "max-w-3xl text-2xl font-semibold leading-snug tracking-tight sm:text-3xl wide:max-w-4xl wide:text-4xl"
                : "max-w-2xl leading-6 text-desk-soft"
            }
          >
            <span className="font-semibold text-desk-soft">{line.speaker}: </span>
            {line.text}
          </li>
        ))}
      </ol>

      <div className="sticky bottom-0 z-10 -mx-5 mt-5 flex items-center gap-3 border-t border-desk-line bg-desk px-5 py-4 sm:mx-0 sm:px-0">
        {audioTrack && <Voice track={audioTrack} onVolume={onVolume} />}
        <div className="min-w-0 sm:flex sm:items-baseline sm:gap-3">
          <p className="text-lg font-bold leading-6" aria-live="polite">
            {asPerson ? "You are on the call" : (STATE_LABELS[state] ?? "Connected")}
          </p>
          {secondsLeft !== null && (
            <p className="text-sm tabular-nums text-desk-soft">
              {Math.floor(secondsLeft / 60)}:{String(secondsLeft % 60).padStart(2, "0")} left
            </p>
          )}
        </div>
        <button
          type="button"
          aria-label={isMicrophoneEnabled ? "Turn microphone off" : "Turn microphone on"}
          onClick={() => localParticipant.setMicrophoneEnabled(!isMicrophoneEnabled)}
          className={`ml-auto grid h-12 w-12 shrink-0 place-items-center rounded-full transition ${
            isMicrophoneEnabled
              ? "border border-desk-soft text-white hover:bg-desk-deep"
              : "bg-fob-1 text-ink-100"
          }`}
        >
          {isMicrophoneEnabled ? <Mic className="h-5 w-5" /> : <MicOff className="h-5 w-5" />}
        </button>
        <button
          type="button"
          onClick={onEnd}
          className="flex h-12 shrink-0 items-center gap-2 rounded-full bg-rose-600 px-5 font-bold text-white transition hover:bg-rose-700"
        >
          <PhoneOff className="h-5 w-5" />
          {asPerson ? "Leave call" : "End call"}
        </button>
      </div>
    </div>
  );
}

function speaker(identity: string, asPerson: boolean): string {
  if (identity.startsWith("agent-")) return "Maya";
  return asPerson ? "Caller" : "You";
}

type Line = { id: string; speaker: string; text: string };

function joinLines(parts: ReturnType<typeof useTranscriptions>, asPerson: boolean): Line[] {
  const lines: Line[] = [];
  for (const part of parts) {
    const who = speaker(part.participantInfo.identity, asPerson);
    const last = lines.at(-1);
    if (last?.speaker === who && who !== "Maya") last.text = `${last.text} ${part.text}`;
    else lines.push({ id: part.streamInfo.id, speaker: who, text: part.text });
  }
  return lines;
}

type AgentTrack = NonNullable<ReturnType<typeof useVoiceAssistant>["audioTrack"]>;

function Voice({ track, onVolume }: { track: AgentTrack; onVolume?: (volume: number) => void }) {
  const volume = useTrackVolume(track);

  useEffect(() => {
    onVolume?.(volume);
    return () => onVolume?.(0);
  }, [onVolume, volume]);

  return (
    <span aria-hidden className="flex h-8 items-center gap-1">
      {VOICE_BARS.map((share, i) => (
        <span
          key={i}
          className="h-full w-1 rounded-full bg-fob-1 transition-transform duration-100"
          style={{ transform: `scaleY(${Math.min(0.14 + volume * share * 1.8, 1)})` }}
        />
      ))}
    </span>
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
