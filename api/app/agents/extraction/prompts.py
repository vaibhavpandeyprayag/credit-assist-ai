def extract(doc_name: str, hint: str) -> str:
    return (
        f"TASK: extract the fields in the answer schema from the document above ({doc_name}; {hint}).\n"
        "- value: only what the document states; never guess, infer or calculate. Return null if not found.\n"
        "- A value written in another notation (a date format, an amount with commas, Rs., lakh or crore) is "
        "still present: convert it to the format the field asks for.\n"
        "- Indian documents write dates day first (01/07/2019 is 1 July 2019).\n"
        "- confidence: 0 to 1. source_page: the page number from the page header. source_snippet: the exact "
        "text the value was read from, copied character for character from the page (transcribe it from an "
        "image), at most 120 characters. Use null for both when the value is null."
    )


def label_narrations(labels: str) -> str:
    return (
        "TASK: give each bank-statement transaction above one label (answer with the label name):\n" + labels
        + "\n- other: none of the labels.\nReturn one entry per transaction index. Judge from the narration and "
        "the direction (debit or credit) only."
    )
