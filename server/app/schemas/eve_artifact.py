from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

MAX_DOCUMENT_CHARS = 200_000
MAX_CODE_CHARS = 200_000
MAX_SOURCES = 60
MAX_SLIDES = 60

ArtifactKind = Literal["document", "presentation", "code"]
SlideTheme = Literal["paper", "ink", "forest", "clay"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Bullet = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
Cell = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class _Content(BaseModel):
    # Models write numbers where text is expected, for example in tables
    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)


class Source(_Content):
    title: Title
    url: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https?://\S+$", max_length=2000)]


class DocumentContent(_Content):
    markdown: str = Field(max_length=MAX_DOCUMENT_CHARS)
    # Cited in the text as [1], [2] in this order
    sources: list[Source] = Field(default_factory=list, max_length=MAX_SOURCES)


class CodeContent(_Content):
    language: Annotated[str, StringConstraints(to_lower=True, pattern=r"^[A-Za-z0-9+#.-]{1,30}$")] = "text"
    code: str = Field(max_length=MAX_CODE_CHARS)


class SlideColumn(_Content):
    heading: str = Field(default="", max_length=100)
    bullets: list[Bullet] = Field(default_factory=list, max_length=8)


class SlideTable(_Content):
    columns: list[Cell] = Field(min_length=1, max_length=6)
    rows: list[list[Cell]] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def fill_rows(self):
        """Every row gets one cell per column."""
        width = len(self.columns)
        if any(len(row) > width for row in self.rows):
            raise ValueError("a row has more cells than there are columns")
        self.rows = [[*row, *[""] * (width - len(row))] for row in self.rows]
        return self


class Slide(_Content):
    title: str = Field(default="", max_length=200)
    subtitle: str = Field(default="", max_length=300)
    bullets: list[Bullet] = Field(default_factory=list, max_length=10)
    columns: list[SlideColumn] = Field(default_factory=list, max_length=2)
    table: SlideTable | None = None
    quote: str = Field(default="", max_length=500)
    quote_author: str = Field(default="", max_length=100)
    notes: str = Field(default="", max_length=5000)

    @model_validator(mode="after")
    def allow_one_body(self):
        bodies = [name for name in ("bullets", "columns", "table", "quote") if getattr(self, name)]
        if len(bodies) > 1:
            raise ValueError(f"a slide shows only one of bullets, columns, table and quote, but this has {bodies}")
        if not bodies and not self.title:
            raise ValueError("the slide is empty")
        return self


class PresentationContent(_Content):
    theme: SlideTheme = "paper"
    slides: list[Slide] = Field(min_length=1, max_length=MAX_SLIDES)


class ArtifactSummary(BaseModel):
    id: str
    kind: ArtifactKind
    title: str
    version: int
    created_at: str
    updated_at: str


class ArtifactVersion(BaseModel):
    version: int
    title: str
    saved_at: str


class SlideDesign(BaseModel):
    """Sizes are in points on a slide that is 960 points wide."""

    layout: str
    title_size: int
    text_size: int


class PresentationDesign(BaseModel):
    colors: dict[str, str]
    slides: list[SlideDesign]


class ArtifactResponse(ArtifactSummary):
    content: dict[str, Any]
    previous_versions: list[ArtifactVersion]
    # How a presentation looks, so that the preview matches the file
    design: PresentationDesign | None = None
    # An interactive page, prepared for a sandboxed frame
    preview_html: str | None = None


class ArtifactUpdate(BaseModel):
    title: Title | None = None
    content: dict[str, Any] | None = None
    # The version that was edited; when it is no longer the latest one the change is refused
    base_version: int

    @model_validator(mode="after")
    def require_change(self):
        if self.title is None and self.content is None:
            raise ValueError("A title or content is required.")
        return self


class ArtifactRestore(BaseModel):
    version: int
