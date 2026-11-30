import { useRef, useState } from "react";
import { api, type DocumentInfo } from "../api";

interface Props {
  docs: DocumentInfo[];
  selected: number[];
  onToggle: (id: number) => void;
  onChange: () => void;
}

export default function Library({ docs, selected, onToggle, onChange }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState(false);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    setBusy(true);
    setError("");
    try {
      for (const f of Array.from(files)) await api.upload(f);
      onChange();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  async function remove(id: number) {
    await api.remove(id);
    onChange();
  }

  return (
    <aside className="library">
      <h2>Documents</h2>
      <div
        className={`drop ${drag ? "drag" : ""}`}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          upload(e.dataTransfer.files);
        }}
      >
        {busy ? "Reading and indexing…" : "Drop PDF, TXT or MD files here, or click to choose"}
        <input ref={input} type="file" accept=".pdf,.txt,.md" multiple hidden onChange={(e) => upload(e.target.files)} />
      </div>
      {error && <p className="error">{error}</p>}
      {docs.length === 0 ? (
        <p className="muted">No documents yet.</p>
      ) : (
        <ul className="docs">
          {docs.map((d) => (
            <li key={d.id} className={selected.includes(d.id) ? "on" : ""}>
              <label>
                <input type="checkbox" checked={selected.includes(d.id)} onChange={() => onToggle(d.id)} />
                <span className="name">{d.filename}</span>
              </label>
              <span className="meta">
                {d.pages} page{d.pages > 1 ? "s" : ""} · {d.chunks} chunks
              </span>
              <button className="link" onClick={() => remove(d.id)} aria-label={`Delete ${d.filename}`}>
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="hint">Tick documents to search only those. None ticked = search all.</p>
    </aside>
  );
}
