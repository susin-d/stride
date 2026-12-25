"""Artifact editing — single responsibility: Eve's partial changes to a document or presentation."""

from typing import Any

from app.services.artifacts.store import ArtifactError


def clean_slides(slides: list[Any]) -> list[Any]:
    """Models repeat the slide numbers they read and fill unused fields with null."""
    return [
        {name: value for name, value in slide.items() if value is not None and name != "slide_number"}
        if isinstance(slide, dict)
        else slide
        for slide in slides
    ]


def _edited_document(content: dict[str, Any], arguments: dict[str, Any], append: bool) -> dict[str, Any]:
    text = arguments.get("markdown")
    if text is None:
        raise ArtifactError("Give the new text in 'markdown'.")
    current = content["markdown"]
    if append:
        return {"markdown": f"{current.rstrip()}\n\n{text.lstrip()}"}
    passage = arguments.get("find")
    if not passage:
        return {"markdown": text}
    count = current.count(passage)
    if count != 1:
        raise ArtifactError(
            f"The text in 'find' is in the document {count} times; it has to be there exactly once. "
            "Copy it from read_artifact, with more of the text around it if needed."
        )
    return {"markdown": current.replace(passage, text)}


def _edited_presentation(content: dict[str, Any], arguments: dict[str, Any], append: bool) -> dict[str, Any]:
    number = arguments.get("slide_number")
    slides = arguments.get("slides")
    if slides is not None or number is not None:
        slides = clean_slides(slides or [])
    current = content["slides"]
    changed = dict(content)
    if arguments.get("theme"):
        changed["theme"] = arguments["theme"]
    if slides is None:
        if changed == content and not arguments.get("title"):
            raise ArtifactError("Give the new slides in 'slides', or a new theme.")
        return changed
    if append:
        changed["slides"] = [*current, *slides]
    elif number is None:
        changed["slides"] = slides
    elif 1 <= number <= len(current):
        changed["slides"] = [*current[: number - 1], *slides, *current[number:]]
    else:
        raise ArtifactError(f"There is no slide {number}; the presentation has {len(current)} slides.")
    return changed


_EDITORS = {"document": _edited_document, "presentation": _edited_presentation}


def edited_content(kind: str, content: dict[str, Any], arguments: dict[str, Any], append: bool) -> dict[str, Any]:
    """The content after a change by Eve: replace everything, one part, or add to the end."""
    return _EDITORS[kind](content, arguments, append)
