// Calls to the AGRIFLOW-AI backend. The backend URL is set by the Vite proxy in dev.

export type Farm = {
  id: string;
  name: string;
  region: string | null;
};

export type Field = {
  id: string;
  farm_id: string;
  name: string;
  area_ha: number;
  soil_type: string | null;
};

export type Turn = {
  role: "user" | "assistant";
  content: string;
};

export type Level = "low" | "medium" | "high";

export type FieldRecommendation = {
  summary: string;
  urgency: Level;
  actions: string[];
  confidence: Level;
  data_gaps: string[];
};

export type AgentAnswer = {
  text: string;
  tools_used: string[];
  stop_reason: string;
};

export type DiagnosisAssessment = {
  summary: string;
  likely_issues: string[];
  confidence: Level;
  recommended_steps: string[];
  photo_limitations: string[];
  seek_expert: boolean;
};

export type Citation = {
  quote: string;
  document: string | null;
  page: number;
};

export type SoilReportAnswer = {
  answer: string;
  citations: Citation[];
  stop_reason: string;
};

// Reads an error message from the backend when it sends one, otherwise a generic message.
async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // Keep the generic message when the body is not JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

function json(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export function listFarms(): Promise<Farm[]> {
  return request<Farm[]>("/farms");
}

export function listFields(farmId: string): Promise<Field[]> {
  return request<Field[]>(`/farms/${farmId}/fields`);
}

export function createField(
  farmId: string,
  field: { name: string; area_ha: number; soil_type: string | null },
): Promise<Field> {
  return request<Field>(`/farms/${farmId}/fields`, json(field));
}

export function getRecommendation(fieldId: string): Promise<FieldRecommendation> {
  return request<FieldRecommendation>(`/fields/${fieldId}/recommendation`, { method: "POST" });
}

export function askAgent(question: string, farmId: string | null): Promise<AgentAnswer> {
  return request<AgentAnswer>("/agent/ask", json({ question, farm_id: farmId }));
}

export function diagnosePhoto(image: File, fieldId: string | null): Promise<DiagnosisAssessment> {
  const form = new FormData();
  form.append("image", image);
  if (fieldId) form.append("field_id", fieldId);
  return request<DiagnosisAssessment>("/diagnoses", { method: "POST", body: form });
}

export function askSoilReport(pdf: File, question: string): Promise<SoilReportAnswer> {
  const form = new FormData();
  form.append("pdf", pdf);
  form.append("question", question);
  return request<SoilReportAnswer>("/soil-reports/ask", { method: "POST", body: form });
}

// Reads the reply as it streams in, passing each piece of text to onChunk.
export async function streamChat(
  farmId: string | null,
  messages: Turn[],
  onChunk: (text: string) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch("/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ farm_id: farmId, messages }),
    signal,
  });
  if (!response.ok || !response.body) {
    throw new Error(`The assistant could not answer (${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    onChunk(decoder.decode(value, { stream: true }));
  }
  const tail = decoder.decode();
  if (tail) onChunk(tail);
}
