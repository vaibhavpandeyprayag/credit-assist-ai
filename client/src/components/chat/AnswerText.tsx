import type { Components } from "react-markdown";
import Markdown from "../ui/Markdown";

/** Small superscript source number for a [n] marker. */
function CiteMark({ n }: { n: string }) {
  return (
    <sup className="ml-0.5 rounded bg-primary/10 px-1 text-[11px] font-semibold not-italic text-deep">
      <span className="sr-only">source </span>
      {n}
    </sup>
  );
}

// [n] markers become "#cite-n" links, so they survive markdown parsing (even inside
// tables) and can be drawn as superscripts. Real links like [text](url) are left alone.
const CITE_MARK = /\[(\d+)\](?!\()/g;
const CITE_HREF = /^#cite-(\d+)$/;

const COMPONENTS: Components = {
  a: ({ node, href, children, ...props }) => {
    void node;
    const cite = href ? CITE_HREF.exec(href) : null;
    if (cite) return <CiteMark n={cite[1]} />;
    return (
      <a {...props} href={href} className="text-primary underline hover:text-deep" target="_blank" rel="noopener noreferrer">
        {children}
      </a>
    );
  },
};

/** An assistant answer: markdown (lists, tables, bold...) with [n] source numbers. */
export default function AnswerText({ text }: { text: string }) {
  return <Markdown components={COMPONENTS}>{text.replace(CITE_MARK, "[$1](#cite-$1)")}</Markdown>;
}
