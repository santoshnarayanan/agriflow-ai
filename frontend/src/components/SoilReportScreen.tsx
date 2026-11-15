import { type FormEvent, useState } from "react";
import { type SoilReportAnswer, askSoilReport } from "../api";
import { ErrorNote } from "./shared";

const MAX_BYTES = 10 * 1024 * 1024;

export function SoilReportScreen() {
  const [file, setFile] = useState<File | null>(null);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<SoilReportAnswer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function pick(selected: File | undefined) {
    setResult(null);
    setError(null);
    if (!selected) return;
    if (selected.size > MAX_BYTES) {
      setFile(null);
      setError("That PDF is larger than 10 MB. Choose a smaller one.");
      return;
    }
    setFile(selected);
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await askSoilReport(file, question.trim()));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The report could not be read.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="screen">
      <div className="screen-header">
        <h2>Soil report questions</h2>
      </div>
      <p className="muted">
        Upload a soil report (PDF, up to 10 MB) and ask a question. Each answer shows the page it came
        from. If the report does not say, the assistant will tell you.
      </p>

      <form className="card" onSubmit={ask}>
        <label>
          Soil report (PDF)
          <input
            type="file"
            accept="application/pdf"
            onChange={(e) => pick(e.target.files?.[0])}
            disabled={busy}
          />
        </label>
        <label>
          Your question
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            rows={2}
            maxLength={1000}
            required
          />
        </label>
        <div className="actions">
          <button type="submit" disabled={busy || !file || !question.trim()}>
            {busy ? "Reading report…" : "Ask the report"}
          </button>
        </div>
      </form>

      <ErrorNote message={error} />

      {result && (
        <article className="card result">
          <p className="summary">{result.answer}</p>
          {result.citations.length > 0 && (
            <div className="result-block">
              <h3>Sources in the report</h3>
              <ul className="citations">
                {result.citations.map((citation, index) => (
                  <li key={index}>
                    <blockquote>{citation.quote}</blockquote>
                    <span className="muted">
                      {citation.document ?? "Report"}, page {citation.page}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {result.citations.length === 0 && (
            <p className="muted">No passage in the report was cited for this answer.</p>
          )}
        </article>
      )}
    </section>
  );
}
