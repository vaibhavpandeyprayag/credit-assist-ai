PICK_PRODUCT = (
    "TASK: which loan product above does the customer's message ask for? Answer with its product_id, or null "
    "when the message does not clearly name or describe one of them.\n\nCustomer message: {message}"
)

PICK_CATEGORY = (
    "TASK: which applicant category above does the customer's message say they belong to? Answer with the "
    "category name exactly as listed, or null when the message does not make it clear. Do not guess from "
    "the loan product alone.\n\nCustomer message: {message}"
)

PARSE_ANSWERS = (
    "TASK: the customer is answering application questions. The question just asked is '{current}'. "
    "Read the customer's message and return an answer for every question above that the message answers. "
    "Copy each value as the customer stated it (keep numbers and units like lakh, crore, months, years as "
    "written; for a choice, the option that matches). Leave out questions the message does not answer. "
    "Never infer a value that is not stated.\n\nCustomer message: {message}"
)
