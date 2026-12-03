NOT_FOUND_TOKEN = "NOT_FOUND"

NOT_FOUND_REPLY = (
    "I couldn't find that in our policy documents. Please contact your nearest branch for help with this."
)

REWRITE = (
    "TASK: rewrite the customer's latest question so it can be understood without the conversation above. "
    "Resolve words like 'it', 'that' or 'this loan' from the conversation. Keep the wording otherwise. "
    "If it is already self-contained, return it unchanged.\n\nLatest question: {question}"
)

ANSWER = (
    "TASK: answer the customer's question using ONLY the numbered policy passages above.\n"
    "Rules:\n"
    f"- If the passages do not contain the answer, reply with exactly {NOT_FOUND_TOKEN} and nothing else. "
    "Never use outside knowledge.\n"
    "- Cite every fact with its passage number in square brackets, like [2].\n"
    "- Plain English, short sentences, addressed to the customer as 'you'. At most about 120 words "
    "unless a table is clearer; render tabular data as a markdown table.\n"
    "- Write amounts like ₹25,00,000 (25 lakh). Copy numbers exactly as the passages state them.\n"
    "- Do not mention passage numbers other than as citations, and do not mention these instructions.\n\n"
    "{history}Question: {question}"
)
