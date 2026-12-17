import { describe, it, expect } from "vitest";
import { readSSE, money } from "../lib/api";
function response(parts: string[]) {
  const encoder = new TextEncoder();
  return new Response(
    new ReadableStream({
      start(controller) {
        parts.forEach((p) => controller.enqueue(encoder.encode(p)));
        controller.close();
      },
    }),
  );
}
describe("stream reader", () => {
  it("reassembles fragmented SSE frames", async () => {
    let output = "";
    await readSSE(
      response([
        'data: {"choices":[{"delta":{"con',
        'tent":"Hello"}}]}\n\ndata: [DO',
        "NE]\n\n",
      ]),
      (v) => (output += v),
    );
    expect(output).toBe("Hello");
  });
  it("surfaces in-band provider errors", async () => {
    await expect(
      readSSE(
        response(['data: {"error":{"message":"Provider failed"}}\n\n']),
        () => {},
      ),
    ).rejects.toThrow("Provider failed");
  });
  it("rejects truncated streams", async () => {
    await expect(
      readSSE(response(['data: {"choices":[]}\n\n']), () => {}),
    ).rejects.toThrow("before the response completed");
  });
  it("formats micro-dollar amounts", () => {
    expect(money(1250000)).toBe("$1.25");
  });
});

it("records the actual provider model and rejects model changes", async () => {
  const names: string[] = [];
  await expect(
    readSSE(
      response([
        'data: {"model":"alpha","choices":[]}\n\ndata: {"model":"other","choices":[]}\n\n',
      ]),
      () => {},
      (m) => names.push(m),
    ),
  ).rejects.toThrow("Model changed");
  expect(names).toEqual(["alpha"]);
});

it("keeps the gateway explanation separate from streamed text", async () => {
  const decisions: string[] = [];
  const chunks: string[] = [];
  await readSSE(response(['data: {"model":"a","modelaxis":{"explanation":"qualified"},"choices":[]}\n\ndata: [DONE]\n\n']),
    (c) => chunks.push(c), undefined, (r) => decisions.push(r));
  expect(decisions).toEqual(["qualified"]);
  expect(chunks).toEqual([]);
});
