import { useCallback, useEffect, useState } from "react";
import { api, type DocumentInfo, type Health } from "./api";
import Chat from "./components/Chat";
import Library from "./components/Library";

export default function App() {
  const [docs, setDocs] = useState<DocumentInfo[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [health, setHealth] = useState<Health | null>(null);

  const refresh = useCallback(async () => {
    const d = await api.documents();
    setDocs(d);
    setSelected((s) => s.filter((id) => d.some((x) => x.id === id)));
  }, []);

  useEffect(() => {
    refresh();
    api.health().then(setHealth).catch(() => setHealth(null));
  }, [refresh]);

  const toggle = (id: number) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <div className="app">
      <header>
        <span className="logo">DocMind</span>
        <span className="status">
          {health ? (
            <>
              <i className={health.llm ? "dot ok" : "dot"} /> {health.llm ? "LLM answers" : "Offline answers"} ·{" "}
              {health.embedder}
            </>
          ) : (
            "API not reachable"
          )}
        </span>
      </header>
      <main>
        <Library docs={docs} selected={selected} onToggle={toggle} onChange={refresh} />
        <Chat selected={selected} hasDocs={docs.length > 0} />
      </main>
    </div>
  );
}
