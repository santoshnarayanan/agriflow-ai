import { type FormEvent, useEffect, useState } from "react";
import {
  type BatchAnswer,
  type Farm,
  type Field,
  type FieldRecommendation,
  createField,
  getBatchAnswer,
  getRecommendation,
  listFarms,
  listFields,
} from "../api";
import { Confidence, ErrorNote, FarmSelect, ListBlock } from "./shared";

export function FieldsScreen() {
  const [farms, setFarms] = useState<Farm[]>([]);
  const [farmId, setFarmId] = useState("");
  const [fields, setFields] = useState<Field[]>([]);
  const [recommendations, setRecommendations] = useState<Record<string, FieldRecommendation>>({});
  const [batchAnswers, setBatchAnswers] = useState<Record<string, BatchAnswer | null>>({});
  const [busyField, setBusyField] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [area, setArea] = useState("");
  const [soil, setSoil] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listFarms()
      .then(setFarms)
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    setFields([]);
    setRecommendations({});
    setBatchAnswers({});
    if (!farmId) return;
    listFields(farmId)
      .then(setFields)
      .catch((err: Error) => setError(err.message));
  }, [farmId]);

  // The saved batch answer for each field, shown beside the live button. Nothing is sent to Claude.
  useEffect(() => {
    let cancelled = false;
    Promise.all(fields.map(async (field) => [field.id, await getBatchAnswer(field.id)] as const))
      .then((pairs) => {
        if (!cancelled) setBatchAnswers(Object.fromEntries(pairs));
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [fields]);

  async function addField(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const created = await createField(farmId, {
        name: name.trim(),
        area_ha: Number(area),
        soil_type: soil.trim() || null,
      });
      setFields((current) => [...current, created]);
      setName("");
      setArea("");
      setSoil("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add the field.");
    }
  }

  async function recommend(fieldId: string) {
    setBusyField(fieldId);
    setError(null);
    try {
      const result = await getRecommendation(fieldId);
      setRecommendations((current) => ({ ...current, [fieldId]: result }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not get a recommendation.");
    } finally {
      setBusyField(null);
    }
  }

  return (
    <section className="screen">
      <div className="screen-header">
        <h2>Fields and recommendations</h2>
        <FarmSelect farms={farms} value={farmId} onChange={setFarmId} allowNone={false} />
      </div>

      {!farmId && <p className="empty">Choose a farm to see its fields.</p>}

      {farmId && (
        <>
          <form className="card form-row" onSubmit={addField}>
            <label>
              Field name
              <input value={name} onChange={(e) => setName(e.target.value)} maxLength={200} required />
            </label>
            <label>
              Area (ha)
              <input
                type="number"
                min="0.01"
                step="0.01"
                value={area}
                onChange={(e) => setArea(e.target.value)}
                required
              />
            </label>
            <label>
              Soil type
              <input value={soil} onChange={(e) => setSoil(e.target.value)} maxLength={100} />
            </label>
            <button type="submit" disabled={!name.trim() || !area}>
              Add field
            </button>
          </form>

          <ErrorNote message={error} />

          {fields.length === 0 && <p className="empty">No fields yet on this farm.</p>}

          {fields.map((field) => {
            const result = recommendations[field.id];
            const batch = batchAnswers[field.id];
            return (
              <article key={field.id} className="card">
                <div className="card-row">
                  <div>
                    <h3>{field.name}</h3>
                    <p className="muted">
                      {field.area_ha} ha{field.soil_type ? `, ${field.soil_type} soil` : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void recommend(field.id)}
                    disabled={busyField === field.id}
                  >
                    {busyField === field.id ? "Thinking…" : "Get recommendation"}
                  </button>
                </div>

                {batch && (
                  <div className="result">
                    <p className="muted">
                      Saved batch answer, {new Date(batch.saved_at).toLocaleDateString()}
                    </p>
                    {batch.stale && (
                      <p className="badges">
                        <span className="badge badge-medium">
                          Changed since this batch. Get a fresh answer for the field as it is now.
                        </span>
                      </p>
                    )}
                    <p className="summary">{batch.summary}</p>
                    <div className="badges">
                      <span className={`badge badge-${batch.urgency}`}>Urgency: {batch.urgency}</span>
                      <Confidence level={batch.confidence} />
                    </div>
                    <ListBlock title="Actions" items={batch.actions} />
                    <ListBlock title="Missing data" items={batch.data_gaps} />
                  </div>
                )}

                {result && (
                  <div className="result">
                    <p className="muted">Live answer, just now</p>
                    <p className="summary">{result.summary}</p>
                    <div className="badges">
                      <span className={`badge badge-${result.urgency}`}>Urgency: {result.urgency}</span>
                      <Confidence level={result.confidence} />
                    </div>
                    <ListBlock title="Actions" items={result.actions} />
                    <ListBlock title="Missing data" items={result.data_gaps} />
                  </div>
                )}
              </article>
            );
          })}
        </>
      )}
    </section>
  );
}
