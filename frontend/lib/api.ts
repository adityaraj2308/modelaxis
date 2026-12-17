export async function api<T = unknown>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch("/backend" + path, {
    ...options,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : body.detail
          ? "Check the entered values and try again."
          : `Request failed (${response.status})`,
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}
export const money = (micros: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 4,
  }).format(micros / 1e6);
export type Model = {
  id: string;
  name: string;
  provider: string;
  local: boolean;
  input_micros: number;
  output_micros: number;
};
export type Workspace = {
  id: string;
  name: string;
  role: string;
  budget_micros: number;
  spent_micros: number;
  reserved_micros: number;
};

export async function readSSE(
  response: Response,
  onChunk: (text: string) => void,
  onModel?: (name: string) => void,
  onDecision?: (reason: string) => void,
) {
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.detail || "Request failed");
  }
  if (!response.body) throw new Error("Streaming is unavailable");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done = false;
  let resolved: string | undefined;
  try {
    while (true) {
      const result = await reader.read();
      buffer += decoder.decode(result.value, { stream: !result.done });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const raw = line.slice(6).trim();
        if (raw === "[DONE]") {
          done = true;
          continue;
        }
        const data = JSON.parse(raw);
        if (data.error) throw new Error(data.error.message);
        if (done) throw new Error("Unexpected data after stream completion");
        if (typeof data.model === "string" && data.model) {
          if (resolved && resolved !== data.model)
            throw new Error("Model changed mid-stream");
          if (!resolved) onModel?.(data.model);
          resolved = data.model;
        }
        if (typeof data.modelaxis?.explanation === "string")
          onDecision?.(data.modelaxis.explanation);
        const content = data.choices?.[0]?.delta?.content;
        if (content) onChunk(content);
      }
      if (result.done) break;
    }
    if (!done)
      throw new Error("Connection ended before the response completed");
  } finally {
    reader.releaseLock();
  }
}
