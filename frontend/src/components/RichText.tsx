import { lazy, Suspense } from "react";
import { preprocessMath } from "./mathPreprocess";

const RichTextImpl = lazy(() => import("./RichTextImpl"));

export { preprocessMath };

interface Props {
  children: string;
  inline?: boolean;
  className?: string;
}

export default function RichText({ children, inline = false, className = "" }: Props) {
  const fallback = inline ? (
    <span className={className}>{children}</span>
  ) : (
    <div className={`whitespace-pre-wrap ${className}`}>{children}</div>
  );
  return (
    <Suspense fallback={fallback}>
      <RichTextImpl inline={inline} className={className}>
        {children}
      </RichTextImpl>
    </Suspense>
  );
}
