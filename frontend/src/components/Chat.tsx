import { useState, type FormEvent } from "react";
import { api, type Answer } from "../api";

interface Turn {
  question: string;
  answer?: Answer;
  error?: string;
}

const EXAMPLES = ["What is this document about?", "List the key requirements.", "What are the deadlines?"];

/** Render "text [1][2]" with clickable citation badges. */
function Cited({ text, onCite }: { text: string; onCite: (n: number) => void }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <p className="answer">
      {parts.map((p, i) => {
        const m = p.match(/^\[(\d+)\]$/);
        return m ? (
          <button key={i} className="cite" onClick={() => onCite(Number(m[1]))}>
            {m[1]}
          </button>
        ) : (
          <span key={i}>{p}</span>
        );
      })}
    </p>
  );
}

export default function Chat({ selected, hasDocs }: { selected: number[]; hasDocs: boolean }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string>("");

  async function ask(question: string) {
    if (question.trim().length < 3 || busy) return;
    setBusy(true);
    setQ("");
    setTurns((t) => [...t, { question }]);
    try {
      const answer = await api.ask(question, selected);
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, answer } : x)));
    } catch (e) {
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: (e as Error).message } : x)));
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    ask(q);
  }

  return (
    <section className="chat">
      <div className="turns">
        {turns.length === 0 && (
          <div className="empty">
            <h1>Ask your documents</h1>
            <p className="muted">Answers come only from your files, with page citations you can check.</p>
            {hasDocs && (
              <div className="examples">
                {EXAMPLES.map((x) => (
                  <button key={x} onClick={() => ask(x)}>
                    {x}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {turns.map((t, ti) => (
          <article key={ti} className="turn">
            <p className="question">{t.question}</p>
            {t.error && <p className="error">{t.error}</p>}
            {!t.answer && !t.error && <p className="muted">Thinking…</p>}
            {t.answer && (
              <>
                <Cited text={t.answer.answer} onCite={(n) => setOpen(`${ti}-${n}`)} />
                {t.answer.mode === "extractive" && (
                  <p className="badge">Offline mode: best matching sentences (add an LLM key for written answers)</p>
                )}
                <div className="sources">
                  {t.answer.sources.map((s) => (
                    <details key={s.n} open={open === `${ti}-${s.n}`}>
                      <summary>
                        <b>[{s.n}]</b> {s.filename}, page {s.page} <span className="muted">· score {s.score.toFixed(2)}</span>
                      </summary>
                      <p>{s.text}</p>
                    </details>
                  ))}
                </div>
              </>
            )}
          </article>
        ))}
      </div>
      <form className="ask" onSubmit={submit}>
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={hasDocs ? "Ask a question about your documents…" : "Upload a document first"}
          disabled={!hasDocs || busy}
          aria-label="Question"
        />
        <button type="submit" disabled={!hasDocs || busy || q.trim().length < 3}>
          Ask
        </button>
      </form>
    </section>
  );
}
