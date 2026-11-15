import { type FormEvent, useEffect, useState } from "react";
import { type DiagnosisAssessment, type Farm, type Field, diagnosePhoto, listFarms, listFields } from "../api";
import { Confidence, ErrorNote, FarmSelect, ListBlock } from "./shared";

const MAX_BYTES = 5 * 1024 * 1024;

export function PhotoScreen() {
  const [farms, setFarms] = useState<Farm[]>([]);
  const [farmId, setFarmId] = useState("");
  const [fields, setFields] = useState<Field[]>([]);
  const [fieldId, setFieldId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<DiagnosisAssessment | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listFarms()
      .then(setFarms)
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    setFields([]);
    setFieldId("");
    if (!farmId) return;
    listFields(farmId)
      .then(setFields)
      .catch((err: Error) => setError(err.message));
  }, [farmId]);

  // Show the chosen photo, and free the preview when it changes.
  useEffect(() => {
    if (!file) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function pick(selected: File | undefined) {
    setResult(null);
    setError(null);
    if (!selected) return;
    if (selected.size > MAX_BYTES) {
      setFile(null);
      setError("That photo is larger than 5 MB. Choose a smaller one.");
      return;
    }
    setFile(selected);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await diagnosePhoto(file, fieldId || null));
    } catch (err) {
      setError(err instanceof Error ? err.message : "The photo could not be checked.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="screen">
      <div className="screen-header">
        <h2>Crop photo check</h2>
      </div>
      <p className="muted">
        Upload a clear photo of the affected leaves or plant. The result is a starting point for an
        agronomist, not a certain diagnosis.
      </p>

      <form className="card" onSubmit={submit}>
        <div className="form-row">
          <FarmSelect farms={farms} value={farmId} onChange={setFarmId} disabled={busy} />
          {farmId && (
            <label className="farm-picker">
              <span>Field</span>
              <select value={fieldId} onChange={(e) => setFieldId(e.target.value)} disabled={busy}>
                <option value="">No field</option>
                {fields.map((field) => (
                  <option key={field.id} value={field.id}>
                    {field.name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        <label>
          Photo (JPEG, PNG or WebP, up to 5 MB)
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={(e) => pick(e.target.files?.[0])}
            disabled={busy}
          />
        </label>
        {preview && <img className="preview" src={preview} alt="Selected crop photo" />}
        <div className="actions">
          <button type="submit" disabled={busy || !file}>
            {busy ? "Checking…" : "Check photo"}
          </button>
        </div>
      </form>

      <ErrorNote message={error} />

      {result && (
        <article className="card result">
          <p className="summary">{result.summary}</p>
          <div className="badges">
            <Confidence level={result.confidence} />
          </div>
          {result.seek_expert && (
            <p className="notice" role="note">
              Please have a local agronomist look at this crop before acting on it.
            </p>
          )}
          <ListBlock title="Likely issues" items={result.likely_issues} />
          <ListBlock title="Next steps" items={result.recommended_steps} />
          <ListBlock title="What the photo cannot show" items={result.photo_limitations} />
        </article>
      )}
    </section>
  );
}
