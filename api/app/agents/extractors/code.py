"""Mode `code`: the value was typed into the form; normalise it. Checks run in validation."""
from app.agents.extractors.base import ExtractContext, blank
from app.agents.models import FileResult


def extract(ctx: ExtractContext) -> list[FileResult]:
    fields = []
    for spec in ctx.fields:
        r = blank(spec)
        text = str(ctx.value or "").strip()
        if text:
            r.value = "".join(text.split()).upper() if spec.get("format", "").isupper() else text
            r.confidence = 1.0  # typed by the user, not read from a document
        fields.append(r)
    return [FileResult(name="Entered in the form", fields=fields)]
