import Markdown from "./Markdown";

// Source numbers like [2] are not shown in the text: citations appear only inside "Why?".
const CITE_MARK = /\s?\[(\d+)\](?!\()/g;

/** An assistant message: markdown (lists, tables, bold...). */
export default function AnswerText({ text }: { text: string }) {
  return <Markdown>{text.replace(CITE_MARK, "")}</Markdown>;
}
