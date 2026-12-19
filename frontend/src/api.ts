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

// The newest saved nightly-batch answer for a field (Phase 9.5). stale is true when the field's
// details changed after the batch was sent.
export type BatchAnswer = {
  field_id: string;
  batch_id: string;
  saved_at: string;
  model: string;
  summary: string;
  urgency: Level;
  confidence: Level;
  actions: string[];
  data_gaps: string[];
  cost_usd: number | null;
  stale: boolean;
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

// Returns null when no batch answer has been saved for the field yet (the backend sends 404).
export async function getBatchAnswer(fieldId: string): Promise<BatchAnswer | null> {
  const response = await fetch(`/fields/${fieldId}/batch-answer`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.json() as Promise<BatchAnswer>;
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

// Phase 10 readings. Every series carries a `sources` list; "simulated" means no real sensor data.
export type DailyValue = { date: string; value: number };

export type SoilSummary = {
  field_id: string;
  depth_cm: number;
  days: number;
  count: number;
  note?: string;
  sources?: string[];
  latest?: { observed_at: string; moisture_pct: number };
  min_pct?: number;
  max_pct?: number;
  mean_pct?: number;
};

export type SoilDay = {
  day: string;
  mean_pct: number;
  min_pct: number;
  max_pct: number;
  readings: number;
};

export type SoilDaily = {
  field_id: string;
  depth_cm: number;
  days: number;
  count: number;
  note?: string;
  daily: SoilDay[];
};

export type SoilForecast = {
  field_id: string;
  depth_cm: number;
  hours: number;
  note?: string;
  model?: string;
  sources?: string[];
  last_observed_at?: string;
  forecast?: { at: string; moisture_pct: number }[];
  reliability_check_7_days?: {
    naive_mae_pct: number;
    model_mae_pct: number;
    model_beats_naive: boolean;
    note: string;
  };
};

export type Scorecard = {
  field_id: string;
  holdout_hours: number;
  naive_mae_pct: number;
  model_mae_pct: number;
  model_beats_naive: boolean;
  improvement_pct: number;
  note: string;
};

export type Irrigation = {
  field_id: string;
  days: number;
  count: number;
  note?: string;
  sources?: string[];
  total_applied_mm?: number;
  events?: { observed_at: string; applied_mm: number }[];
};

export type WeatherSummary = {
  farm_id: string;
  days: number;
  count: number;
  note?: string;
  sources?: string[];
  total_rain_mm?: number;
  min_temp_c?: number;
  max_temp_c?: number;
  daily_rain_mm?: DailyValue[];
};

export function getSoilSummary(fieldId: string, days: number): Promise<SoilSummary> {
  return request<SoilSummary>(`/fields/${fieldId}/soil-moisture?days=${days}`);
}

export function getSoilDaily(fieldId: string, days: number): Promise<SoilDaily> {
  return request<SoilDaily>(`/fields/${fieldId}/soil-moisture/daily?days=${days}`);
}

export function getSoilForecast(fieldId: string, hours: number): Promise<SoilForecast> {
  return request<SoilForecast>(`/fields/${fieldId}/soil-moisture/forecast?hours=${hours}`);
}

export function getScorecard(fieldId: string, holdoutHours: number): Promise<Scorecard> {
  return request<Scorecard>(`/fields/${fieldId}/soil-moisture/scorecard?holdout_hours=${holdoutHours}`);
}

export function getIrrigation(fieldId: string, days: number): Promise<Irrigation> {
  return request<Irrigation>(`/fields/${fieldId}/irrigation?days=${days}`);
}

export function getWeather(farmId: string, days: number): Promise<WeatherSummary> {
  return request<WeatherSummary>(`/farms/${farmId}/weather?days=${days}`);
}
