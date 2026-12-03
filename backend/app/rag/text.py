import re


CONTACT = re.compile(
    r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b|"
    r"(?<!\w)(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\w)"
)


def cloud_text(value: str | None, max_chars: int) -> str | None:
    if value is None:
        return None
    return " ".join(CONTACT.sub("[contact removed]", value).split())[:max_chars]
