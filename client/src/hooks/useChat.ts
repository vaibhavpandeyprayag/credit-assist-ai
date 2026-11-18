import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { askQuestion, createChat, getChat, getChunk, updateChat } from "../api";
import { CHAT_HISTORY_TURNS } from "../config/chat";
import { CORPUS_REINDEXED_EVENT, emitChatsChanged, onChatsChanged } from "../events";
import type { Message, StoredMessage, Turn } from "../types";

const isAbort = (err: unknown) => err instanceof DOMException && err.name === "AbortError";
const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

/** The last `n` completed question/answer pairs. Failed replies are skipped. */
export function toHistory(messages: Message[], n = CHAT_HISTORY_TURNS): Turn[] {
  const turns: Turn[] = [];
  for (let i = 1; i < messages.length; i++) {
    const q = messages[i - 1];
    const a = messages[i];
    if (q.role === "user" && a.role === "assistant" && !a.error) {
      turns.push({ question: q.text, answer: a.text });
    }
  }
  return n > 0 ? turns.slice(-n) : [];
}

/** What gets written to the database: everything except failed replies, and
 *  citations as references only (the fetched chunk text stays in the browser). */
const toStored = (messages: Message[]): StoredMessage[] =>
  messages
    .filter((m) => !m.error)
    .map(({ role, text, found, citations }) => ({
      role,
      text,
      found,
      citations: citations?.map(({ ref, chunk_id, source, section, page }) => ({
        ref,
        chunk_id,
        source,
        section,
        page,
      })),
    }));

/** Copy fetched chunk text into every citation of that chunk, in every message. */
const withChunkText = (messages: Message[], chunkId: string, text: string): Message[] =>
  messages.map((m) =>
    m.citations?.some((c) => c.chunk_id === chunkId && c.text !== text)
      ? { ...m, citations: m.citations.map((c) => (c.chunk_id === chunkId ? { ...c, text } : c)) }
      : m,
  );

interface UseChatOptions {
  chatId?: string; // from the URL; undefined = new chat
  basePath: string; // chat route; a saved chat lives at `${basePath}/<id>`
}

/** All chat state: asking, conversation memory, loading and saving. */
export function useChat({ chatId: routeId, basePath }: UseChatOptions) {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<Message[]>([]);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [title, setTitle] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false); // changed since the last save
  const [thinking, setThinking] = useState(false);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const savedIdRef = useRef<string | null>(null); // read synchronously by the URL effect
  const nextId = useRef(1);
  const pending = useRef<AbortController | null>(null); // in-flight question
  // chunk_id -> text request. Shared by every chip of the same chunk, so each chunk is
  // fetched at most once (also across chats opened on this page).
  const chunkRequests = useRef(new Map<string, Promise<string>>());

  const reset = useCallback(() => {
    pending.current?.abort();
    pending.current = null;
    savedIdRef.current = null;
    setMessages([]);
    setSavedId(null);
    setTitle(null);
    setDirty(false);
    setThinking(false);
    setLoading(false);
    setError("");
  }, []);

  // Follow the URL: `${basePath}` = new chat, `${basePath}/<id>` = that saved chat.
  useEffect(() => {
    if ((routeId ?? null) === savedIdRef.current) return; // already shown (e.g. right after the first save)
    reset();
    if (!routeId) return;

    const ctrl = new AbortController();
    setLoading(true);
    getChat(routeId, ctrl.signal)
      .then((chat) => {
        savedIdRef.current = chat.id;
        setSavedId(chat.id);
        setTitle(chat.title);
        setMessages(chat.messages.map((m) => ({ ...m, id: nextId.current++ })));
      })
      .catch((err) => {
        if (!isAbort(err)) setError(errorText(err, "Could not open this chat."));
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, [routeId, reset]);

  // A re-index deletes every saved chat and replaces the chunks, so start over.
  useEffect(() => {
    const onReindex = () => {
      chunkRequests.current.clear();
      reset();
      navigate(basePath, { replace: true });
    };
    window.addEventListener(CORPUS_REINDEXED_EVENT, onReindex);
    return () => window.removeEventListener(CORPUS_REINDEXED_EVENT, onReindex);
  }, [reset, navigate, basePath]);

  // Keep the open chat in step with the sidebar: show a new name, or close it once deleted.
  useEffect(
    () =>
      onChatsChanged((change) => {
        if (change.id !== savedIdRef.current) return;
        if (change.type === "renamed") setTitle(change.title);
        if (change.type === "deleted") {
          reset();
          navigate(basePath, { replace: true });
        }
      }),
    [reset, navigate, basePath],
  );

  // Stop waiting for an answer when the page closes.
  useEffect(() => () => pending.current?.abort(), []);

  async function send(text: string) {
    if (thinking || loading || saving) return;
    const history = toHistory(messages);
    setMessages((m) => [...m, { id: nextId.current++, role: "user", text }]);
    setDirty(true);
    setError("");
    setThinking(true);

    const ctrl = new AbortController();
    pending.current = ctrl;
    try {
      const r = await askQuestion(text, history, ctrl.signal);
      setMessages((m) => [
        ...m,
        { id: nextId.current++, role: "assistant", text: r.answer, found: r.found, citations: r.citations },
      ]);
    } catch (err) {
      if (isAbort(err)) return;
      setMessages((m) => [
        ...m,
        { id: nextId.current++, role: "assistant", text: errorText(err, "Something went wrong."), error: true },
      ]);
    } finally {
      if (pending.current === ctrl) {
        pending.current = null;
        setThinking(false);
      }
    }
  }

  /** Make a citation's chunk text available: fetch it once, then keep it in the messages.
   *  Rejects if the fetch fails; the next call tries again. Does not mark the chat as changed. */
  const loadChunk = useCallback((chunkId: string): Promise<void> => {
    let request = chunkRequests.current.get(chunkId);
    if (!request) {
      request = getChunk(chunkId).then((c) => c.text);
      chunkRequests.current.set(chunkId, request);
      request.catch(() => chunkRequests.current.delete(chunkId)); // allow a retry
    }
    return request.then((text) => setMessages((m) => withChunkText(m, chunkId, text)));
  }, []);

  /** First save creates the chat; every later save overwrites it. */
  async function save() {
    const toSave = toStored(messages);
    if (!toSave.length || saving || thinking || loading) return;
    setSaving(true);
    setError("");
    try {
      const id = savedIdRef.current;
      const saved = id ? await updateChat(id, toSave) : await createChat(toSave);
      savedIdRef.current = saved.id;
      setSavedId(saved.id);
      setTitle(saved.title);
      setDirty(false);
      emitChatsChanged({ type: "saved", id: saved.id, title: saved.title });
      if (!id) navigate(`${basePath}/${saved.id}`, { replace: true });
    } catch (err) {
      setError(errorText(err, "Could not save the chat."));
    } finally {
      setSaving(false);
    }
  }

  return {
    messages,
    title,
    isSaved: savedId !== null,
    dirty,
    thinking,
    loading,
    saving,
    error,
    canSave: toStored(messages).length > 0 && !thinking && !saving && !loading,
    send,
    save,
    loadChunk,
  };
}
