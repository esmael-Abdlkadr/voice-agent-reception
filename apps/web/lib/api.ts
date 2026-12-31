import type {
  Agent,
  AgentCreate,
  AgentUpdate,
  CallDetail,
  ConnectorRequestInfo,
  CallSummary,
  Caller,
  CurrentUserContext,
  QualityRun,
  Reservation,
  KnowledgeDoc,
  KnowledgeSearchResponse,
  RoomBoard,
  RoomToken,
  RoomType,
  RoomTypeInput,
  Scenario,
  LoginResponse,
  PhoneNumber,
  PhoneNumberCreate,
  PhoneNumberUpdate,
  Tool,
  ToolCreate,
  ToolTestResponse,
  ToolUpdate,
  WorkspaceDetail,
  WorkspaceMember,
  WorkspaceSummary,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
export const AUTH_TOKEN_KEY = "voiceops_token";

export function getStoredToken(): string {
  if (typeof window === "undefined") return "";
  return window.localStorage.getItem(AUTH_TOKEN_KEY) ?? "";
}

export function eventStreamUrl(): string | null {
  const token = getStoredToken();
  return token ? `${API_BASE_URL}/events?token=${encodeURIComponent(token)}` : null;
}

export function storeToken(token: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(AUTH_TOKEN_KEY, token);
}

export function clearStoredToken(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(AUTH_TOKEN_KEY);
}

async function toError(response: Response): Promise<Error> {
  if (response.status === 401) clearStoredToken();
  const body = await response.json().catch(() => null);
  const detail = body?.detail;
  if (typeof detail === "string") return new Error(detail);
  if (Array.isArray(detail) && detail[0]?.msg) return new Error(detail[0].msg);
  return new Error("The server did not answer as expected. Please try again.");
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
    cache: "no-store",
  });

  if (!response.ok) throw await toError(response);

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string) =>
    request<LoginResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  startDemo: () => request<LoginResponse>("/auth/demo", { method: "POST" }),
  me: () => request<CurrentUserContext>("/auth/me"),

  describeConnection: (connection: string) =>
    request<ConnectorRequestInfo>("/connector/request", {
      method: "POST",
      body: JSON.stringify({ request: connection }),
    }),
  allowConnection: (connection: string, workspaceId: number) =>
    request<{ redirect_url: string }>("/connector/allow", {
      method: "POST",
      body: JSON.stringify({ request: connection, workspace_id: workspaceId }),
    }),

  listWorkspaces: () => request<WorkspaceSummary[]>("/workspaces"),
  createWorkspace: (payload: { name: string; slug?: string }) =>
    request<WorkspaceDetail>("/workspaces", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getWorkspace: (id: number) => request<WorkspaceDetail>(`/workspaces/${id}`),
  updateWorkspace: (id: number, payload: { name?: string; slug?: string }) =>
    request<WorkspaceDetail>(`/workspaces/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteWorkspace: (id: number) =>
    request<void>(`/workspaces/${id}`, { method: "DELETE" }),
  listMembers: (workspaceId: number) =>
    request<WorkspaceMember[]>(`/workspaces/${workspaceId}/members`),

  listAgents: (workspaceId: number) =>
    request<Agent[]>(`/workspaces/${workspaceId}/agents`),
  createAgent: (workspaceId: number, payload: AgentCreate) =>
    request<Agent>(`/workspaces/${workspaceId}/agents`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAgent: (workspaceId: number, agentId: number, payload: AgentUpdate) =>
    request<Agent>(`/workspaces/${workspaceId}/agents/${agentId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteAgent: (workspaceId: number, agentId: number) =>
    request<void>(`/workspaces/${workspaceId}/agents/${agentId}`, {
      method: "DELETE",
    }),

  listKnowledge: (workspaceId: number) =>
    request<KnowledgeDoc[]>(`/workspaces/${workspaceId}/knowledge`),
  uploadKnowledge: async (workspaceId: number, file: File) => {
    const token = getStoredToken();
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(
      `${API_BASE_URL}/workspaces/${workspaceId}/knowledge`,
      {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
        body: form,
        cache: "no-store",
      }
    );
    if (!response.ok) throw await toError(response);
    return (await response.json()) as KnowledgeDoc;
  },
  getKnowledge: (workspaceId: number, docId: number) =>
    request<KnowledgeDoc>(`/workspaces/${workspaceId}/knowledge/${docId}`),
  deleteKnowledge: (workspaceId: number, docId: number) =>
    request<void>(`/workspaces/${workspaceId}/knowledge/${docId}`, {
      method: "DELETE",
    }),
  searchKnowledge: (workspaceId: number, query: string, limit = 5) =>
    request<KnowledgeSearchResponse>(
      `/workspaces/${workspaceId}/knowledge/search`,
      {
        method: "POST",
        body: JSON.stringify({ query, limit }),
      }
    ),

  listCalls: (workspaceId: number) =>
    request<CallSummary[]>(`/workspaces/${workspaceId}/calls`),
  getCall: (workspaceId: number, callId: number) =>
    request<CallDetail>(`/workspaces/${workspaceId}/calls/${callId}`),

  joinCall: (workspaceId: number, callId: number) =>
    request<RoomToken>(`/workspaces/${workspaceId}/calls/${callId}/join`, {
      method: "POST",
    }),

  listCallers: (workspaceId: number) =>
    request<Caller[]>(`/workspaces/${workspaceId}/callers`),
  forgetCaller: (workspaceId: number, callerId: number) =>
    request<void>(`/workspaces/${workspaceId}/callers/${callerId}`, { method: "DELETE" }),

  getQuality: (workspaceId: number) =>
    request<{ scenarios: Scenario[] }>(`/workspaces/${workspaceId}/quality`),
  startQualityRun: (workspaceId: number, scenario: string) =>
    request<QualityRun>(`/workspaces/${workspaceId}/quality`, {
      method: "POST",
      body: JSON.stringify({ scenario }),
    }),

  listTools: (workspaceId: number) =>
    request<Tool[]>(`/workspaces/${workspaceId}/tools`),
  createTool: (workspaceId: number, payload: ToolCreate) =>
    request<Tool>(`/workspaces/${workspaceId}/tools`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTool: (workspaceId: number, toolId: number, payload: ToolUpdate) =>
    request<Tool>(`/workspaces/${workspaceId}/tools/${toolId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteTool: (workspaceId: number, toolId: number) =>
    request<void>(`/workspaces/${workspaceId}/tools/${toolId}`, {
      method: "DELETE",
    }),
  testTool: (workspaceId: number, toolId: number, query: string) =>
    request<ToolTestResponse>(
      `/workspaces/${workspaceId}/tools/${toolId}/test`,
      {
        method: "POST",
        body: JSON.stringify({ query }),
      }
    ),

  listPhoneNumbers: (workspaceId: number) =>
    request<PhoneNumber[]>(`/workspaces/${workspaceId}/phone-numbers`),
  createPhoneNumber: (workspaceId: number, payload: PhoneNumberCreate) =>
    request<PhoneNumber>(`/workspaces/${workspaceId}/phone-numbers`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePhoneNumber: (
    workspaceId: number,
    numberId: number,
    payload: PhoneNumberUpdate
  ) =>
    request<PhoneNumber>(`/workspaces/${workspaceId}/phone-numbers/${numberId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deletePhoneNumber: (workspaceId: number, numberId: number) =>
    request<void>(`/workspaces/${workspaceId}/phone-numbers/${numberId}`, {
      method: "DELETE",
    }),

  listReservations: (workspaceId: number, upcomingOnly = false) =>
    request<Reservation[]>(
      `/workspaces/${workspaceId}/reservations?upcoming_only=${upcomingOnly}`
    ),
  updateReservation: (
    workspaceId: number,
    reservationId: number,
    payload: { status?: "requested" | "confirmed" | "cancelled" }
  ) =>
    request<Reservation>(
      `/workspaces/${workspaceId}/reservations/${reservationId}`,
      { method: "PATCH", body: JSON.stringify(payload) }
    ),

  getRoomBoard: (workspaceId: number) =>
    request<RoomBoard>(`/workspaces/${workspaceId}/rooms/board`),
  saveRooms: (workspaceId: number, rooms: RoomTypeInput[]) =>
    request<RoomType[]>(`/workspaces/${workspaceId}/rooms`, {
      method: "PUT",
      body: JSON.stringify(rooms),
    }),

  startCall: (params: { workspace_id: number; agent_id?: number }) =>
    request<RoomToken>("/livekit/token", {
      method: "POST",
      body: JSON.stringify(params),
    }),
};
