import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { startNewChat } from "../../hooks/useAssistant";

export const CHAT_PATH = "/rm/chat";
/** Saved conversations; `${CHATS_PATH}/:sessionId` resumes one. */
export const CHATS_PATH = "/rm/chats";

/** Open the chat screen with a fresh conversation. */
export function useNewChat() {
  const navigate = useNavigate();
  return useCallback(() => {
    startNewChat();
    navigate(CHAT_PATH, { state: { fresh: Date.now() } });
  }, [navigate]);
}
