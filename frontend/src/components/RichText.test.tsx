import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import RichText, { preprocessMath } from "./RichText";

describe("preprocessMath", () => {
  it("converts inline delimiters", () => {
    expect(preprocessMath("Let \\(x^2\\) be")).toBe("Let $x^2$ be");
  });
  it("converts display delimiters", () => {
    expect(preprocessMath("\\[ E = mc^2 \\]")).toBe("\n$$\nE = mc^2\n$$\n");
  });
  it("handles multi-line display math", () => {
    expect(preprocessMath("a\n\\[\n\\int_0^1 x\\,dx\n= 1/2\n\\]\nb")).toBe(
      "a\n\n$$\n\\int_0^1 x\\,dx\n= 1/2\n$$\n\nb",
    );
  });
  it("leaves code spans and fences untouched", () => {
    const text = "`\\(a\\)` and\n```\n\\[b\\]\n```\nthen \\(c\\)";
    expect(preprocessMath(text)).toBe("`\\(a\\)` and\n```\n\\[b\\]\n```\nthen $c$");
  });
});

// The first render pays a cold lazy import of the markdown/KaTeX chunk; under a busy
// parallel test run that can exceed waitFor's 1 s default.
const LAZY = { timeout: 5000 };

describe("RichText", () => {
  it("shows plain text immediately, then renders KaTeX", async () => {
    const { container } = render(<RichText>{"Energy \\(E=mc^2\\) here"}</RichText>);
    expect(container.textContent).toContain("Energy");
    await screen.findByText(/here/);
    await vi.waitFor(() => expect(container.querySelector(".katex")).not.toBeNull(), LAZY);
  });

  it("renders display math", async () => {
    const { container } = render(<RichText>{"\\[ a^2+b^2=c^2 \\]"}</RichText>);
    await vi.waitFor(() => expect(container.querySelector(".katex-display")).not.toBeNull(), LAZY);
  });

  it("does not turn raw HTML into elements", async () => {
    const { container } = render(
      <RichText>{'<script>alert(1)</script> <img src=x onerror="alert(2)"> **bold**'}</RichText>,
    );
    await screen.findByText(/alert\(1\)/);
    await new Promise((resolve) => setTimeout(resolve, 200));
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<script>alert(1)</script>");
    expect(container.textContent).toContain("onerror");
  });

  it("neutralizes javascript: links and hardens safe ones", async () => {
    const { container } = render(
      <RichText>{"[bad](javascript:alert(1)) [good](https://example.com)"}</RichText>,
    );
    await vi.waitFor(() => expect(container.querySelector("a[href^='https']")).not.toBeNull());
    const good = container.querySelector("a[href^='https']")!;
    expect(good.getAttribute("target")).toBe("_blank");
    expect(good.getAttribute("rel")).toBe("noopener noreferrer");
    for (const a of Array.from(container.querySelectorAll("a"))) {
      expect(a.getAttribute("href") ?? "").not.toMatch(/^javascript:/i);
    }
  });

  it("does not throw on malformed LaTeX", async () => {
    const { container } = render(<RichText>{"Bad \\(\\frac{1}{ \\badcmd\\) end"}</RichText>);
    await vi.waitFor(() => expect(container.querySelector(".rich-text")).not.toBeNull());
    expect(container.textContent).toContain("end");
  });

  it("inline variant has no paragraph wrapper", async () => {
    const { container } = render(<RichText inline>{"just *text*"}</RichText>);
    await vi.waitFor(() => expect(container.querySelector("em")).not.toBeNull());
    expect(container.querySelector("p")).toBeNull();
  });
});
