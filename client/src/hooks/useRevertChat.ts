import { useCallback, useEffect, useRef, useState } from "react";
import { getRevertFollowUp, streamRevert, uploadFiles, type ChatEvent } from "../api";
import type { Action, Block, ChatMessage, RevertFollowUp } from "../types";

const errorText = (err: unknown, fallback: string) => (err instanceof Error && err.message ? err.message : fallback);

// Applications whose follow-up this page already started, so a re-render (or React's development double
// mount) never asks the server to start it twice.
const started = new Set<string>();

/** The Relationship Manager's follow-up on a reverted application. The conversation is saved on the
 *  application: it loads with the tab, and the first opening starts it (the agent asks for what the
 *  underwriter wants). `onResubmitted` runs once the application is resubmitted. */
export function useRevertChat(number: string, onResubmitted?: () => void) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [info, setInfo] = useState<RevertFollowUp | null>(null);
  const [loadError, setLoadError] = useState("");
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const pending = useRef<AbortController | null>(null);
  const resubmitted = useRef(onResubmitted);
  resubmitted.current = onResubmitted;

  useEffect(() => () => pending.current?.abort(), []);

  const push = (m: Omit<ChatMessage, "id">) => setMessages((all) => [...all, { ...m, id: nextId.current++ }]);

  const onEvent = useCallback(({ event, data }: ChatEvent) => {
    if (event === "message") {
      setMessages((all) => [...all, { id: nextId.current++, role: "assistant", text: "", blocks: [] }]);
    } else if (event === "token") {
      setMessages((all) => {
        const i = all.length - 1;
        if (i < 0 || all[i].role !== "assistant") return all;
        return [...all.slice(0, i), { ...all[i], text: all[i].text + String(data.delta ?? "") }];
      });
    } else if (event === "block") {
      const block = data.block as Block;
      setMessages((all) => {
        // A block with an id already on screen (a status line) is updated in place.
        if (block.id && all.some((m) => m.blocks.some((b) => b.id === block.id))) {
          return all.map((m) => ({ ...m, blocks: m.blocks.map((b) => (b.id === block.id ? block : b)) }));
        }
        const i = all.length - 1;
        if (i < 0 || all[i].role !== "assistant") return all;
        return [...all.slice(0, i), { ...all[i], blocks: [...all[i].blocks, block] }];
      });
    } else if (event === "resubmitted") {
      resubmitted.current?.();
    } else if (event === "error") {
      setMessages((all) => [
        ...all,
        { id: nextId.current++, role: "assistant", text: String(data.message ?? "Something went wrong."), blocks: [], error: true },
      ]);
    }
  }, []);

  const refresh = useCallback(async () => {
    const data = await getRevertFollowUp(number);
    setInfo(data);
    return data;
  }, [number]);

  const run = useCallback(
    async (input: { message?: string; action?: Action }, shown: string) => {
      if (pending.current) return;
      if (shown) push({ role: "user", text: shown, blocks: [] });
      setBusy(true);
      const ctrl = new AbortController();
      pending.current = ctrl;
      try {
        await streamRevert(number, input, onEvent, ctrl.signal);
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          push({ role: "assistant", text: errorText(err, "Something went wrong. Please try again."), blocks: [], error: true });
        }
      } finally {
        pending.current = null;
        setBusy(false);
        setMessages((all) =>
          all.map((m) => ({
            ...m,
            blocks: m.blocks.map((b) => (b.type === "status" && b.state === "busy" ? { ...b, state: "error", label: `${b.label} stopped` } : b)),
          })),
        );
      }
    },
    [number, onEvent],
  );

  // Load the saved conversation; the first opening of a reverted application starts the follow-up.
  useEffect(() => {
    let live = true;
    getRevertFollowUp(number)
      .then(async (data) => {
        if (!live) return;
        setInfo(data);
        setMessages(data.messages.map((m) => ({ id: nextId.current++, role: m.role, text: m.text, blocks: m.blocks })));
        if (data.can_follow_up && !data.open && !started.has(number)) {
          started.add(number);
          await run({ action: { type: "start", label: "" } }, "");
          if (live) await refresh().catch(() => undefined); // the upload session is created by the start
        }
      })
      .catch((err) => live && setLoadError(errorText(err, "Could not load the follow-up.")));
    return () => {
      live = false;
    };
  }, [number, run, refresh]);

  const send = useCallback((text: string) => run({ message: text }, text), [run]);
  const act = useCallback((action: Action) => run({ action }, action.label), [run]);

  const upload = useCallback(
    async (files: File[]) => {
      if (!files.length || pending.current) return;
      const session = info?.session_id ?? (await refresh().catch(() => null))?.session_id;
      if (!session) {
        push({ role: "assistant", text: "The follow-up isn't ready for files yet. Please try again in a moment.", blocks: [], error: true });
        return;
      }
      setBusy(true);
      try {
        const result = await uploadFiles(session, files);
        for (const e of result.errors) push({ role: "assistant", text: e.message, blocks: [], error: true });
        setBusy(false);
        if (result.files.length) {
          const names = result.files.map((f) => f.name).join(", ");
          await act({ type: "files_uploaded", file_ids: result.files.map((f) => f.file_id), label: `Uploaded ${names}` });
        }
      } catch (err) {
        push({ role: "assistant", text: errorText(err, "The upload failed. Please try again."), blocks: [], error: true });
        setBusy(false);
      }
    },
    [act, info?.session_id, refresh],
  );

  return { messages, busy, info, loadError, send, act, upload };
}
