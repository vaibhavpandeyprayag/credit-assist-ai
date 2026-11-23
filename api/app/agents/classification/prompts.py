def instructions(labels: str, pages: str) -> str:
    return (
        "TASK: classify every page of the document above into one of these document types (answer with the "
        "doc_id):\n" + labels + "\n- unknown: the page fits none of the types, or is blank or unreadable.\n\n"
        "Rules:\n"
        f"- Return exactly one entry per page, for pages {pages}, in order.\n"
        "- One file can hold several documents. A continuation page (next page of a statement, an annexure, a "
        "signature page) takes the doc_id of the document it continues.\n"
        "- Classify by what kind of document the page is. Whether it is signed, executed, current, a copy or "
        "marked as a sample does not matter here; validity is checked later.\n"
        "- confidence: 0 to 1, how sure you are of the type. Use a low value when a page could fit more than "
        "one type or cannot be read."
    )
