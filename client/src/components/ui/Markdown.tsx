import { createElement } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

/** An HTML tag with our classes. Drops react-markdown's internal `node` prop. */
const styled = (tag: string, className: string) =>
  function Styled({ node, ...props }: { node?: unknown }) {
    void node;
    return createElement(tag, { ...props, className });
  };

/** Styles in `em`, so the same markdown fits a small tooltip and a chat bubble. */
const COMPONENTS: Components = {
  h1: styled("h3", "mb-1 mt-3 text-[1.08em] font-bold text-charcoal first:mt-0"),
  h2: styled("h3", "mb-1 mt-3 text-[1.08em] font-bold text-charcoal first:mt-0"),
  h3: styled("h4", "mb-1 mt-2.5 font-semibold text-charcoal first:mt-0"),
  h4: styled("h5", "mb-1 mt-2 font-semibold text-charcoal first:mt-0"),
  p: styled("p", "my-2 first:mt-0 last:mb-0"),
  ul: styled("ul", "my-2 list-disc space-y-1 pl-5 first:mt-0 last:mb-0"),
  ol: styled("ol", "my-2 list-decimal space-y-1 pl-5 first:mt-0 last:mb-0"),
  strong: styled("strong", "font-semibold text-charcoal"),
  code: styled("code", "rounded bg-surface px-1 text-[0.9em]"),
  th: styled("th", "border-b border-line bg-surface px-2.5 py-1.5 font-semibold"),
  td: styled("td", "border-t border-line px-2.5 py-1.5 align-top"),
  table: ({ node, ...props }) => {
    void node;
    return (
      <div className="my-2 overflow-x-auto rounded-md border border-line first:mt-0 last:mb-0">
        <table {...props} className="w-full border-collapse text-left text-[0.92em] leading-snug" />
      </div>
    );
  },
  a: ({ node, ...props }) => {
    void node;
    return <a {...props} className="text-primary underline hover:text-deep" target="_blank" rel="noopener noreferrer" />;
  },
};

const TABLE_ROW = /^[ \t]*\|.*\|[ \t]*$/;

/** Give every table a blank line before and after it. Without that, markdown does not
 *  start a table right after a sentence, and pulls the following line into the table. */
function separateTables(text: string): string {
  const lines = text.split("\n");
  const out: string[] = [];
  lines.forEach((line, i) => {
    const isRow = TABLE_ROW.test(line);
    const prev = lines[i - 1];
    if (isRow && prev !== undefined && prev.trim() && !TABLE_ROW.test(prev)) out.push("");
    out.push(line);
    const next = lines[i + 1];
    if (isRow && next !== undefined && next.trim() && !TABLE_ROW.test(next)) out.push("");
  });
  return out.join("\n");
}

interface MarkdownProps {
  children: string;
  components?: Components; // override how particular elements render
}

/** Renders untrusted markdown safely: raw HTML is not rendered and unsafe link targets are dropped. */
export default function Markdown({ children, components }: MarkdownProps) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={components ? { ...COMPONENTS, ...components } : COMPONENTS}>
      {separateTables(children)}
    </ReactMarkdown>
  );
}
