/** Route of the RM chat page. A saved chat opens at `${RM_CHAT_PATH}/<id>`. */
export const RM_CHAT_PATH = "/rm/chat";

/** Longest name a user can give a saved chat (the API enforces the same limit). */
export const CHAT_TITLE_MAX_CHARS = 100;

/** Earlier question/answer pairs sent as conversation memory.
 *  The API applies its own cap too (RAG_HISTORY_MAX_TURNS). */
export const CHAT_HISTORY_TURNS = 3;
