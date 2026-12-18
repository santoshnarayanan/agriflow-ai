import { useEffect, useState } from "react";
import {
  type Farm,
  type Field,
  type Irrigation,
  type Scorecard,
  type SoilDaily,
  type SoilForecast,
  type SoilSummary,
  type WeatherSummary,
  getIrrigation,
  getScorecard,
  getSoilDaily,
  getSoilForecast,
  getSoilSummary,
  getWeather,
  listFarms,
  listFields,
} from "../api";
import { ErrorNote, FarmSelect } from "./shared";

// Window sizes shown on the screen. The backend limits: daily and weather up to 30 days,
// forecast up to 72 hours, backtest holdout between 24 and 720 hours.
const DAYS = 30;
const FORECAST_HOURS = 24;
const HOLDOUT_HOURS = 168;

type Readings = {
  summary: SoilSummary;
  daily: SoilDaily;
  forecast: SoilForecast;
  scorecard: Scorecard | null;
  scorecardError: string | null;
  irrigation: Irrigation;
  weather: WeatherSummary | null;
};

// Loads each series on its own, so one failing request (for example a scorecard with too little
// history) does not hide the rest of the screen.
type Settled<T> = { value: T | null; error: string | null };

function settle<T>(result: PromiseSettledResult<T>): Settled<T> {
  if (result.status === "fulfilled") return { value: result.value, error: null };
  return { value: null, error: result.reason instanceof Error ? result.reason.message : "Request failed." };
}

function SourceBadge({ sources }: { sources?: string[] }) {
  if (!sources || sources.length === 0) return null;
  const simulated = sources.every((s) => s === "simulated");
  const label = simulated ? "Simulated data" : sources.includes("simulated") ? "Mixed sources" : "Measured";
  return <span className={simulated ? "badge badge-low" : "badge badge-high"}>{label}</span>;
}

type Point = { x: number; y: number };

const CHART_W = 680;
const CHART_H = 260;
const PAD = { left: 44, right: 12, top: 12, bottom: 28 };

function SoilChart({ daily, forecast, irrigationTimes }: {
  daily: SoilDaily;
  forecast: SoilForecast;
  irrigationTimes: { at: number; mm: number }[];
}) {
  const days = daily.daily.map((d) => ({
    x: Date.parse(`${d.day}T12:00:00Z`),
    mean: d.mean_pct,
    min: d.min_pct,
    max: d.max_pct,
  }));
  const future = (forecast.forecast ?? []).map((p) => ({ x: Date.parse(p.at), y: p.moisture_pct }));
  if (days.length === 0 && future.length === 0) return null;

  const xs = [...days.map((d) => d.x), ...future.map((p) => p.x), ...irrigationTimes.map((i) => i.at)];
  const tMin = Math.min(...xs);
  const tMax = Math.max(...xs) === tMin ? tMin + 86_400_000 : Math.max(...xs);
  const ys = [
    ...days.flatMap((d) => [d.min, d.max]),
    ...future.map((p) => p.y),
  ];
  const yLo = Math.max(0, Math.floor(Math.min(...ys)) - 2);
  const yHi = Math.min(100, Math.ceil(Math.max(...ys)) + 2);
  const yTop = yHi === yLo ? yLo + 1 : yHi;

  const innerW = CHART_W - PAD.left - PAD.right;
  const innerH = CHART_H - PAD.top - PAD.bottom;
  const sx = (t: number) => PAD.left + ((t - tMin) / (tMax - tMin)) * innerW;
  const sy = (v: number) => PAD.top + innerH - ((v - yLo) / (yTop - yLo)) * innerH;

  const line = (pts: Point[]) => pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const meanPts = days.map((d) => ({ x: sx(d.x), y: sy(d.mean) }));
  const bandTop = days.map((d) => ({ x: sx(d.x), y: sy(d.max) }));
  const bandBottom = [...days].reverse().map((d) => ({ x: sx(d.x), y: sy(d.min) }));
  const bandPath = days.length > 0 ? `${line(bandTop)} ${line(bandBottom).replace("M", "L")} Z` : "";
  const forecastPts = future.map((p) => ({ x: sx(p.x), y: sy(p.y) }));

  const yTicks = [0, 1, 2, 3].map((i) => yLo + ((yTop - yLo) * i) / 3);

  return (
    <svg
      viewBox={`0 0 ${CHART_W} ${CHART_H}`}
      className="chart"
      role="img"
      aria-label="Soil moisture: daily range, daily mean, forecast and irrigation events"
    >
      {yTicks.map((v) => (
        <g key={v}>
          <line x1={PAD.left} x2={CHART_W - PAD.right} y1={sy(v)} y2={sy(v)} className="chart-grid" />
          <text x={PAD.left - 6} y={sy(v) + 4} className="chart-label" textAnchor="end">
            {Math.round(v)}%
          </text>
        </g>
      ))}
      {bandPath && <path d={bandPath} className="chart-band" />}
      {meanPts.length > 0 && <path d={line(meanPts)} className="chart-mean" />}
      {forecastPts.length > 0 && <path d={line(forecastPts)} className="chart-forecast" />}
      {irrigationTimes.map((e, i) => (
        <line
          key={i}
          x1={sx(e.at)}
          x2={sx(e.at)}
          y1={PAD.top}
          y2={PAD.top + innerH}
          className="chart-irrigation"
        >
          <title>{`Irrigation ${e.mm} mm`}</title>
        </line>
      ))}
      <text x={PAD.left} y={CHART_H - 8} className="chart-label">
        {new Date(tMin).toLocaleDateString()}
      </text>
      <text x={CHART_W - PAD.right} y={CHART_H - 8} className="chart-label" textAnchor="end">
        {new Date(tMax).toLocaleDateString()}
      </text>
    </svg>
  );
}

function RainChart({ values }: { values: { date: string; value: number }[] }) {
  if (values.length === 0) return null;
  const top = Math.max(1, ...values.map((v) => v.value));
  const innerW = CHART_W - PAD.left - PAD.right;
  const innerH = CHART_H - PAD.top - PAD.bottom;
  const slot = innerW / values.length;
  const barW = Math.max(2, slot * 0.7);
  return (
    <svg viewBox={`0 0 ${CHART_W} ${CHART_H}`} className="chart" role="img" aria-label="Daily rain in millimetres">
      <text x={PAD.left - 6} y={PAD.top + 8} className="chart-label" textAnchor="end">
        {Math.round(top)} mm
      </text>
      {values.map((v, i) => {
        const h = (v.value / top) * innerH;
        return (
          <rect
            key={v.date}
            x={PAD.left + i * slot + (slot - barW) / 2}
            y={PAD.top + innerH - h}
            width={barW}
            height={h}
            className="chart-rain"
          >
            <title>{`${v.date}: ${v.value} mm`}</title>
          </rect>
        );
      })}
      <text x={PAD.left} y={CHART_H - 8} className="chart-label">{values[0].date}</text>
      <text x={CHART_W - PAD.right} y={CHART_H - 8} className="chart-label" textAnchor="end">
        {values[values.length - 1].date}
      </text>
    </svg>
  );
}

function ScorecardCard({ scorecard, error }: { scorecard: Scorecard | null; error: string | null }) {
  if (error) return <div className="card"><h3>Forecast scorecard</h3><ErrorNote message={error} /></div>;
  if (!scorecard) return null;
  return (
    <div className="card">
      <h3>Forecast scorecard</h3>
      <table className="scorecard">
        <tbody>
          <tr><th>Holdout window</th><td>{scorecard.holdout_hours} hours</td></tr>
          <tr><th>Error, same as now</th><td>{scorecard.naive_mae_pct} % points</td></tr>
          <tr><th>Error, seasonal model</th><td>{scorecard.model_mae_pct} % points</td></tr>
          <tr>
            <th>Verdict</th>
            <td>
              {scorecard.model_beats_naive
                ? `Model beats "same as now" by ${scorecard.improvement_pct}%`
                : `Model does not beat "same as now" over this window`}
            </td>
          </tr>
        </tbody>
      </table>
      <p className="muted">{scorecard.note}</p>
    </div>
  );
}

export function ReadingsScreen() {
  const [farms, setFarms] = useState<Farm[]>([]);
  const [farmId, setFarmId] = useState("");
  const [fields, setFields] = useState<Field[]>([]);
  const [fieldId, setFieldId] = useState("");
  const [readings, setReadings] = useState<Readings | null>(null);
  const [loading, setLoading] = useState(false);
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
      .then((list) => {
        setFields(list);
        if (list.length > 0) setFieldId(list[0].id);
      })
      .catch((err: Error) => setError(err.message));
  }, [farmId]);

  useEffect(() => {
    setReadings(null);
    if (!fieldId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.allSettled([
      getSoilSummary(fieldId, 7),
      getSoilDaily(fieldId, DAYS),
      getSoilForecast(fieldId, FORECAST_HOURS),
      getScorecard(fieldId, HOLDOUT_HOURS),
      getIrrigation(fieldId, DAYS),
      farmId ? getWeather(farmId, DAYS) : Promise.reject(new Error("No farm selected.")),
    ]).then(([summary, daily, forecast, scorecard, irrigation, weather]) => {
      if (cancelled) return;
      const required = [summary, daily, forecast, irrigation];
      const failed = required.find((r) => r.status === "rejected");
      if (failed && failed.status === "rejected") {
        setError(failed.reason instanceof Error ? failed.reason.message : "Could not load readings.");
        setLoading(false);
        return;
      }
      const sc = settle(scorecard);
      setReadings({
        summary: (summary as PromiseFulfilledResult<SoilSummary>).value,
        daily: (daily as PromiseFulfilledResult<SoilDaily>).value,
        forecast: (forecast as PromiseFulfilledResult<SoilForecast>).value,
        irrigation: (irrigation as PromiseFulfilledResult<Irrigation>).value,
        scorecard: sc.value,
        scorecardError: sc.error,
        weather: settle(weather).value,
      });
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [fieldId, farmId]);

  // The forecast starts from the latest stored reading. If that reading is old, say so.
  const lastObserved = readings?.forecast.last_observed_at;
  const staleDays =
    lastObserved && Date.now() - Date.parse(lastObserved) > 24 * 3_600_000
      ? Math.floor((Date.now() - Date.parse(lastObserved)) / 86_400_000)
      : null;

  const sources = readings ? [...(readings.summary.sources ?? []), ...(readings.weather?.sources ?? [])] : [];

  return (
    <section className="screen">
      <div className="screen-header">
        <h2>Readings</h2>
        <p className="muted">
          Soil moisture, forecast, irrigation and rain for one field. Each series is labelled with its
          source.
        </p>
      </div>

      <div className="card-row">
        <FarmSelect farms={farms} value={farmId} onChange={setFarmId} allowNone={false} />
        <label className="farm-picker">
          <span>Field</span>
          <select value={fieldId} onChange={(e) => setFieldId(e.target.value)} disabled={fields.length === 0}>
            {fields.length === 0 && <option value="">No fields</option>}
            {fields.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </label>
        {sources.length > 0 && <SourceBadge sources={sources} />}
      </div>

      <ErrorNote message={error} />
      {loading && <p className="muted">Loading readings…</p>}

      {readings && (
        <>
          {readings.daily.count === 0 && (
            <p className="notice">
              No soil moisture readings for this field in the last {DAYS} days. Load simulated ones with{" "}
              <code>python scripts/seed_readings.py --days 60</code>.
            </p>
          )}
          {staleDays !== null && (
            <p className="notice">
              The latest reading is {staleDays} days old. The forecast starts from that reading, not from
              today, so the dashed line is not a forecast for the coming hours.
            </p>
          )}

          <div className="card">
            <h3>Soil moisture</h3>
            <p className="muted">
              Shaded band: daily min to max. Line: daily mean. Dashed: forecast for the next{" "}
              {FORECAST_HOURS} hours. Vertical lines: irrigation.
            </p>
            {readings.daily.count > 0 || (readings.forecast.forecast?.length ?? 0) > 0 ? (
              <SoilChart
                daily={readings.daily}
                forecast={readings.forecast}
                irrigationTimes={(readings.irrigation.events ?? []).map((e) => ({
                  at: Date.parse(e.observed_at),
                  mm: e.applied_mm,
                }))}
              />
            ) : (
              <p className="muted">{readings.daily.note ?? "No data to chart."}</p>
            )}
            {readings.summary.latest && (
              <p className="muted">
                Latest: {readings.summary.latest.moisture_pct}% at{" "}
                {new Date(readings.summary.latest.observed_at).toLocaleString()}
              </p>
            )}
            {readings.forecast.note && <p className="muted">{readings.forecast.note}</p>}
            {readings.forecast.reliability_check_7_days && (
              <p className="muted">{readings.forecast.reliability_check_7_days.note}</p>
            )}
          </div>

          <ScorecardCard scorecard={readings.scorecard} error={readings.scorecardError} />

          <div className="card">
            <h3>Irrigation</h3>
            {readings.irrigation.count === 0 ? (
              <p className="muted">{readings.irrigation.note ?? "No irrigation events."}</p>
            ) : (
              <p className="muted">
                {readings.irrigation.count} events, {readings.irrigation.total_applied_mm} mm in the last{" "}
                {DAYS} days. <SourceBadge sources={readings.irrigation.sources} />
              </p>
            )}
          </div>

          {readings.weather && (
            <div className="card">
              <h3>Rain</h3>
              {readings.weather.count === 0 ? (
                <p className="muted">{readings.weather.note ?? "No weather readings."}</p>
              ) : (
                <>
                  <p className="muted">
                    Total {readings.weather.total_rain_mm} mm over {DAYS} days, temperature{" "}
                    {readings.weather.min_temp_c}–{readings.weather.max_temp_c} °C.{" "}
                    <SourceBadge sources={readings.weather.sources} />
                  </p>
                  <RainChart values={readings.weather.daily_rain_mm ?? []} />
                </>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
