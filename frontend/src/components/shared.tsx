import type { Farm } from "../api";

export function FarmSelect({
  farms,
  value,
  onChange,
  disabled,
  allowNone = true,
}: {
  farms: Farm[];
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  allowNone?: boolean;
}) {
  return (
    <label className="farm-picker">
      <span>Farm</span>
      <select value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled}>
        {allowNone && <option value="">No farm (general questions)</option>}
        {!allowNone && value === "" && <option value="">Choose a farm</option>}
        {farms.map((farm) => (
          <option key={farm.id} value={farm.id}>
            {farm.name}
            {farm.region ? ` (${farm.region})` : ""}
          </option>
        ))}
      </select>
    </label>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p className="error" role="alert">
      {message}
    </p>
  );
}

export function Confidence({ level }: { level: "low" | "medium" | "high" }) {
  return <span className={`badge badge-${level}`}>Confidence: {level}</span>;
}

export function ListBlock({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="result-block">
      <h3>{title}</h3>
      <ul>
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </div>
  );
}
