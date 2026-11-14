// Calls to the AGRIFLOW-AI backend. The backend URL is set by the Vite proxy in dev.

export type Farm = {
  id: string;
  name: string;
  region: string | null;
};

export type Turn = {
  role: "user" | "assistant";
  content: string;
};

export async function listFarms(): Promise<Farm[]> {
  const response = await fetch("/farms");
  if (!response.ok) {
    throw new Error(`Could not load farms (${response.status})`);
  }
  return response.json() as Promise<Farm[]>;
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
