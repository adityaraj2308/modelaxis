import { describe, it, expect } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MarkdownResponse } from "../components/markdown-response";
describe("Untrusted provider Markdown", () => {
  it("does not execute raw HTML or javascript links", () => {
    const html = renderToStaticMarkup(
      createElement(MarkdownResponse, {
        text: '<img src=x onerror="alert(1)">\n\n[click](javascript:alert(1))',
      }),
    );
    expect(html).not.toContain("<img");
    expect(html).not.toContain('href="javascript:');
  });
  it("renders code as text and provides a copy control", () => {
    const html = renderToStaticMarkup(
      createElement(MarkdownResponse, {
        text: "```html\n<script>alert(1)</script>\n```",
      }),
    );
    expect(html).toContain("Copy code");
    expect(html).toContain("&lt;script&gt;");
    expect(html).not.toContain("<script>");
  });
});
