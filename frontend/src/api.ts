export interface DocumentInfo {
  id: number;
  filename: string;
  pages: number;
  characters: number;
  chunks: number;
  embedder: string;
  created_at: string;
}

export interface Source {
  n: number;
  document_id: number;
  filename: string;
  page: number;
  text: string;
  score: number;
}

export interface Answer {
  answer: string;
  mode: "llm" | "extractive" | "none";
  sources: Source[];
}

export interface Health {
  status: string;
  llm: boolean;
  embedder: string;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new Error(detail);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  health: () => call<Health>("/api/health"),
  documents: () => call<DocumentInfo[]>("/api/documents"),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return call<{ id: number; chunks: number }>("/api/documents", { method: "POST", body: form });
  },
  remove: (id: number) => call<void>(`/api/documents/${id}`, { method: "DELETE" }),
  ask: (question: string, documentIds: number[]) =>
    call<Answer>("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, document_ids: documentIds.length ? documentIds : null }),
    }),
};
