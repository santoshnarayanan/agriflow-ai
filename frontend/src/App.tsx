import { useEffect, useRef, useState } from "react";
import { type Farm, type Turn, listFarms, streamChat } from "./api";

export function App() {
  const [farms, setFarms] = useState<Farm[]>([]);
  const [farmId, setFarmId] = useState<string>("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    listFarms()
      .then(setFarms)
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;

    const history: Turn[] = [...turns, { role: "user", content: text }];
    setTurns([...history, { role: "assistant", content: "" }]);
    setInput("");
    setError(null);
    setBusy(true);

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await streamChat(
        farmId || null,
        history,
        (chunk) =>
          // Append each piece to the last (assistant) message as it arrives.
          setTurns((current) => {
            const next = [...current];
            const last = next[next.length - 1];
            next[next.length - 1] = { ...last, content: last.content + chunk };
            return next;
          }),
        controller.signal,
      );
    } catch (err) {
      if (!controller.signal.aborted) {
        setError(err instanceof Error ? err.message : "Something went wrong.");
      }
      // Remove an empty assistant placeholder left by a failed request.
      setTurns((current) => {
        const last = current[current.length - 1];
        return last && last.role === "assistant" && last.content === ""
          ? current.slice(0, -1)
          : current;
      });
    } finally {
      abortRef.current = null;
      setBusy(false);
    }
  }

  function stop() {
    abortRef.current?.abort();
  }

  function clearChat() {
    setTurns([]);
    setError(null);
  }

  return (
    <div className="app">
      <header className="topbar">
        <h1>AGRIFLOW-AI</h1>
        <label className="farm-picker">
          <span>Farm</span>
          <select value={farmId} onChange={(e) => setFarmId(e.target.value)} disabled={busy}>
            <option value="">No farm (general questions)</option>
            {farms.map((farm) => (
              <option key={farm.id} value={farm.id}>
                {farm.name}
                {farm.region ? ` (${farm.region})` : ""}
              </option>
            ))}
          </select>
        </label>
      </header>

      <main className="chat">
        {turns.length === 0 && (
          <p className="empty">Ask the agronomist about your fields, crops or soil.</p>
        )}
        {turns.map((turn, index) => (
          <div key={index} className={`bubble ${turn.role}`}>
            <span className="who">{turn.role === "user" ? "You" : "Agronomist"}</span>
            {/* Plain text only: React escapes the reply, so it can never run as HTML. */}
            <p>{turn.content || (busy ? "…" : "")}</p>
          </div>
        ))}
        {error && <p className="error" role="alert">{error}</p>}
        <div ref={endRef} />
      </main>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void send();
            }
          }}
          placeholder="Ask about your fields…"
          maxLength={4000}
          rows={2}
          aria-label="Message"
        />
        <div className="actions">
          <button type="button" className="ghost" onClick={clearChat} disabled={busy}>
            Clear
          </button>
          {busy ? (
            <button type="button" onClick={stop}>
              Stop
            </button>
          ) : (
            <button type="submit" disabled={!input.trim()}>
              Send
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
