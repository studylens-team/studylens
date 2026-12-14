import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import { preprocessMath } from "./mathPreprocess";

const remarkPlugins = [remarkGfm, remarkMath];
const rehypePlugins: NonNullable<React.ComponentProps<typeof ReactMarkdown>["rehypePlugins"]> = [
  [rehypeKatex, { throwOnError: false, trust: false, strict: "ignore" }],
];

const components: Components = {
  a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" />,
};

const inlineComponents: Components = {
  ...components,
  p: ({ children }) => <>{children}</>,
};

export default function RichTextImpl({
  children,
  inline,
  className,
}: {
  children: string;
  inline: boolean;
  className: string;
}) {
  const source = preprocessMath(children);
  if (inline) {
    return (
      <span className={`rich-text rich-text-inline ${className}`}>
        <ReactMarkdown
          remarkPlugins={remarkPlugins}
          rehypePlugins={rehypePlugins}
          components={inlineComponents}
        >
          {source}
        </ReactMarkdown>
      </span>
    );
  }
  return (
    <div className={`rich-text ${className}`}>
      <ReactMarkdown
        remarkPlugins={remarkPlugins}
        rehypePlugins={rehypePlugins}
        components={components}
      >
        {source}
      </ReactMarkdown>
    </div>
  );
}
