const CODE_SEGMENT = /(```[\s\S]*?(?:```|$)|~~~[\s\S]*?(?:~~~|$)|`+[^`\n]*?`+)/g;

/**
 * Converts LaTeX delimiters \( \) and \[ \] into $ and $$ (remark-math syntax),
 * leaving fenced code blocks and inline code spans untouched.
 */
export function preprocessMath(text: string): string {
  return text
    .split(CODE_SEGMENT)
    .map((segment, index) => {
      if (index % 2 === 1) return segment; // code segment
      return segment
        .replace(/\\\[([\s\S]+?)\\\]/g, (_m, body: string) => `\n$$\n${body.trim()}\n$$\n`)
        .replace(/\\\(([\s\S]+?)\\\)/g, (_m, body: string) => `$${body.trim()}$`);
    })
    .join("");
}
