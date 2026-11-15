import { type FormEvent, useEffect, useState } from "react";
import { type AgentAnswer, type Farm, askAgent, listFarms } from "../api";
import { ErrorNote, FarmSelect } from "./shared";

const STOP_NOTES: Record<string, string> = {
  tool_limit: "The assistant stopped after its look-up limit. Try a narrower question.",
  refusal: "The assistant declined this request.",
  max_tokens: "The answer was cut short.",
};

export function AssistantScreen() {
  const [farms, setFarms] = useState<Farm[]>([]);
  const [farmId, setFarmId] = useState("");
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AgentAnswer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listFarms()
      .then(setFarms)
      .catch((err: Error) => setError(err.message));
  }, []);

  async function ask(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await askAgent(question.trim(), farmId || null));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The assistant could not answer.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="screen">
      <div className="screen-header">
        <h2>Farm assistant</h2>
        <FarmSelect farms={farms} value={farmId} onChange={setFarmId} disabled={busy} />
      </div>
      <p className="muted">
        The assistant looks up your farm data with tools before it answers. The tools used are shown
        below each answer.
      </p>

      <form className="card" onSubmit={ask}>
        <label>
          Your question
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            rows={3}
            maxLength={1000}
            required
          />
        </label>
        <div className="actions">
          <button type="submit" disabled={busy || !question.trim()}>
            {busy ? "Looking up…" : "Ask"}
          </button>
        </div>
      </form>

      <ErrorNote message={error} />

      {result && (
        <article className="card result">
          <p className="summary">{result.text}</p>
          {STOP_NOTES[result.stop_reason] && <p className="muted">{STOP_NOTES[result.stop_reason]}</p>}
          <p className="muted">
            Tools used:{" "}
            {result.tools_used.length > 0 ? result.tools_used.join(", ") : "none"}
          </p>
        </article>
      )}
    </section>
  );
}
