# VoiceOps

A voice receptionist that answers from a company's own documents, takes booking requests, and brings a person into the call when the caller asks for one.

**Try it: [voice-agent-reception.vercel.app](https://voice-agent-reception.vercel.app)**

Click "Try it without an account", then "Start call", and talk through your microphone. The hotel, its guests and its prices are made up.

![A call with the receptionist](docs/call.png)

## What it does

- **Answers from documents.** Upload a PDF, text or Markdown file. The agent searches it before it answers, and says so when the answer is not there.
- **Takes booking requests.** It repeats the details and waits for a yes. The code refuses to save a booking if the guest never gave a name or the agent never repeated it.
- **Hands the call to a person.** When the caller asks for a person, an alert appears on the Live page. Someone clicks "Join call", the agent says who is on the line, and then it stays quiet.
- **Keeps a record.** Every call is saved with its transcript, the tools the agent used, and the reason for a handover.
- **Connects to other systems.** An admin can add webhooks that the agent calls during a conversation.

![The Live page when a caller asks for a person](docs/live.png)

## How it works

```mermaid
flowchart LR
  Caller[Caller in the browser] <-->|audio| LiveKit
  Person[Person from the team] <-->|audio, after Join call| LiveKit
  LiveKit <--> Worker[Voice worker]
  Worker --> STT[Deepgram: speech to text]
  Worker --> LLM[Groq: language model]
  Worker --> TTS[Cartesia: voice]
  Worker -->|search, bookings, transcript| API[FastAPI]
  Web[Next.js dashboard] <-->|live events| API
  API --> DB[(Postgres and pgvector)]
```

| Part | Folder | Built with |
| --- | --- | --- |
| Dashboard | `apps/web` | Next.js 14, Tailwind |
| API | `apps/api` | FastAPI, SQLAlchemy, Alembic |
| Voice worker | `apps/voice-agent` | LiveKit Agents 1.9 |
| Database | | Postgres with pgvector, or Qdrant for the document search |

Deepgram also provides a backup voice, and Gemini a backup language model, for when a free limit is reached. Gemini also turns documents into search vectors.

## Limits of the public demo

The demo runs on free plans, so each visitor gets 5 calls of up to 3 minutes and 3 uploads a day, and all visitors together get 25 calls a day. Each visitor works in a private copy of the hotel, which is deleted after 2 days. Webhooks and phone numbers are switched off for visitors.

## Run it on your computer

You need Docker, Node 20 or newer, Python 3.12, and free keys from LiveKit, Deepgram, Cartesia, Groq and Gemini.

```bash
cp .env.example .env
docker compose up -d
```

Fill in the keys and `SEED_ADMIN_PASSWORD` in `.env`. Then start the API:

```bash
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
export PYTHONPATH=.
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed --demo
.venv/bin/uvicorn app.main:app --port 8000
```

The voice worker, in a second terminal:

```bash
cd apps/voice-agent
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m app.agent dev
```

And the dashboard, in a third:

```bash
npm install
npm run dev
```

Open http://localhost:3000. Run the tests with `npm test`.

## What is not finished

- **Real phone numbers.** The code for phone calls through LiveKit SIP is there, but it was not tested with a real number.
- **Recordings.** Only the transcript is saved, not the sound.
- **English only.**

## License

You may read this code. It has no open source license yet.
