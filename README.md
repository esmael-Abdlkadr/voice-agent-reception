# VoiceOps

A voice receptionist for hotels. It answers from the hotel's own documents, books real rooms, remembers its guests, and brings a person into the call when the caller asks for one.

**Try it: [voice-agent-reception.vercel.app](https://voice-agent-reception.vercel.app)**

Click "Call Maya", then "Start call", and talk through your microphone. The hotel, its guests and its prices are made up.

![A call with the receptionist](docs/call.png)

## What it does

- **Books real rooms.** The agent checks which rooms are free, says the price, and books, moves or cancels a stay. If a room is full, it offers the nearest free dates. On the call page every free room is a key on a rack. When a room is booked, its key leaves the hook while the call is still running.
- **Remembers guests.** A guest who calls again hears "Welcome back, Laura" and does not have to repeat their wishes. The team can read or delete everything that is kept.
- **Answers from documents.** Upload a PDF, text or Markdown file. The agent searches it before it answers, and says so when the answer is not there.
- **Hands the call to a person.** When the caller asks for a person, an alert appears on the Live page. Someone clicks "Join call", the agent says who is on the line, and then it stays quiet.
- **Checks its own quality.** Six made-up callers talk to the agent in text, and each call gets a score.
- **Keeps a record.** Every call is saved with a short summary, its transcript, the tools the agent used, and the reason for a handover.
- **Works in Claude too.** Add the hotel as a connector, and Claude can find, book, move or cancel a room in the chat.
- **Connects to other systems.** An admin can add webhooks that the agent calls during a conversation.

![The room board after a booking](docs/rooms.png)

![What the agent remembers about a guest](docs/guests.png)

## Rules that live in the code

A language model can forget an instruction, so the important rules do not depend on it.

- Nothing is booked before the agent repeats the full name in a question and the guest answers. A change or a cancellation also needs a question and an answer.
- Two callers can never take the same last room. The database locks the room type while a booking is saved.
- To find a booking, a caller needs the full name and the check-in date. If one of them is wrong, the agent does not say which one.
- Around New Year a model often gives the wrong year. The code moves such a date to the next one.
- When the first model reaches its limit, another one continues in the middle of the call.

## Use the hotel in Claude

The same hotel is also a connector (an MCP server). The address and the steps are on [voice-agent-reception.vercel.app/connect](https://voice-agent-reception.vercel.app/connect).

![The free rooms as a card in the chat](docs/connector.png)

- **Six tools:** find rooms, book, find a booking, change it, cancel it, and ask about the hotel. The booking tools call the same functions as the voice agent.
- **A card in the chat** shows the rooms and the finished booking. It is one HTML file without outside code (MCP Apps).
- **Sign-in with OAuth 2.1 and PKCE.** The visitor clicks "Allow" on this site, and the chat app gets a key for one hotel only. The key does not open the dashboard, and a dashboard sign-in does not open the connector.
- **The price is checked.** A booking needs the exact total that the guest agreed to. If the model sends another number, nothing is booked.
- **A repeated request books one room.** Chat apps can send the same request twice when the connection is slow.

It was tested with the official MCP client and the official MCP Apps test bridge.

## How the quality check works

A made-up caller gets a role, such as a guest who asks about the booking of someone else, and talks to the same agent with the same rules and tools. It books in a separate practice hotel, so real bookings never change.

Then the call gets two kinds of checks. Code looks at the facts: is the right room booked on the right dates, and only once? A second model judges what code cannot see, such as whether the agent stayed kind. The judge comes from another model family than the agent, so the agent does not grade itself. Only when a free limit is reached can both come from the same family.

The judge is tested too. `apps/voice-agent/evals` has 12 short calls with known right answers, and `python -m evals.judge` shows how many it gets right.

The callers have already found real mistakes. The agent once booked a room without saying no to a caller who wanted it for one dollar, and it moved a booking without asking first. Both are fixed, and the second one is now a rule in the code.

A score comes from one call. A language model does not answer the same way twice, so the next call can get another score.

![Six made-up callers with their latest scores](docs/quality.png)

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
  Worker -->|search, rooms, memory, transcript| API[FastAPI]
  Web[Next.js dashboard] <-->|live events| API
  Chat[Claude] <-->|MCP| API
  API --> DB[(Postgres and pgvector)]
```

| Part | Folder | Built with |
| --- | --- | --- |
| Dashboard | `apps/web` | Next.js 14, Tailwind |
| API | `apps/api` | FastAPI, SQLAlchemy, Alembic |
| Voice worker | `apps/voice-agent` | LiveKit Agents 1.9 |
| Database | | Postgres with pgvector, or Qdrant for the document search |

Deepgram also provides a backup voice, and Gemini a backup language model, for when a free limit is reached. Gemini also turns documents into search vectors and judges the made-up calls.

## Limits of the public demo

The demo runs on free plans, so each visitor gets 5 calls of up to 3 minutes and 3 uploads a day, and all visitors together get 25 calls a day. A visitor can start 2 made-up callers a day, and all visitors together 6. In a chat, a visitor gets 150 requests a day. Each visitor works in a private copy of the hotel, which is deleted after 2 days. Webhooks and phone numbers are switched off for visitors.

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

Open http://localhost:3000. Run the tests with `npm test`. The booking tests need an empty database whose name contains "test", and they are skipped without one:

```bash
docker compose exec postgres createdb -U voice_agent voice_test
TEST_DATABASE_URL=postgresql://voice_agent:voice_agent@localhost:5432/voice_test npm run test:api
```

## What is not finished

- **Real phone numbers.** The code for phone calls through LiveKit SIP is there, but it was not tested with a real number.
- **Payments.** A booking does not take a card.
- **Recordings.** Only the transcript is saved, not the sound.
- **English only.**

## License

You may read this code. It has no open source license yet.
