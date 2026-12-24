"""Validated contracts for custom, event-scoped public page content."""
from __future__ import annotations

from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator


PageContentKind = Literal["CATEGORIES", "ROUTE", "GALLERY", "VENUES", "PARTICIPANTS"]

# Metadata is intentionally kind-specific. Common title, description and URL
# fields stay queryable while these typed attributes give each module a clear
# editing and public display contract.
PAGE_CONTENT_METADATA_FIELDS: dict[str, dict[str, str]] = {
    "CATEGORIES": {"age_group": "text", "gender": "text", "format": "text"},
    "ROUTE": {"distance": "text", "start_point": "text", "finish_point": "text", "checkpoints": "list"},
    "GALLERY": {"alt_text": "text", "credit": "text"},
    "VENUES": {"address": "text", "reporting_point": "text", "facilities": "list"},
    "PARTICIPANTS": {"affiliation": "text", "category": "text", "role": "text"},
}


def validate_page_content_metadata(kind: str, metadata: dict[str, Any]) -> dict[str, Any]:
    """Normalize known metadata and reject fields that the public page ignores."""
    schema = PAGE_CONTENT_METADATA_FIELDS.get(kind)
    if schema is None:
        raise ValueError(f"Unsupported event page content type: {kind}")
    unknown = sorted(set(metadata) - set(schema))
    if unknown:
        raise ValueError(f"Unsupported {kind.lower()} fields: {', '.join(unknown)}")

    normalized: dict[str, Any] = {}
    for key, value in metadata.items():
        if value is None or value == "":
            continue
        if schema[key] == "list":
            if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
                raise ValueError(f"{key.replace('_', ' ').capitalize()} must be a list of text values")
            values = [item.strip()[:180] for item in value if item.strip()]
            if len(values) > 100:
                raise ValueError(f"{key.replace('_', ' ').capitalize()} can contain at most 100 values")
            if values:
                normalized[key] = values
            continue
        if not isinstance(value, str):
            raise ValueError(f"{key.replace('_', ' ').capitalize()} must be text")
        cleaned = value.strip()
        if len(cleaned) > 1000:
            raise ValueError(f"{key.replace('_', ' ').capitalize()} must be 1,000 characters or fewer")
        if cleaned:
            normalized[key] = cleaned
    return normalized


def _clean_text(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{label} cannot be blank")
    return cleaned


def _validate_external_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if cleaned:
        try:
            parsed = urlsplit(cleaned)
            hostname = parsed.hostname or ""
            parsed.port  # Accessing this also rejects malformed and out-of-range ports.
            valid = parsed.scheme.lower() in {"http", "https"} and bool(hostname) and not any(char.isspace() for char in hostname)
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Reference links must be valid http:// or https:// URLs")
    return cleaned


class SectionIn(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    section_type: Literal["RICH_TEXT", "IMAGE", "LINK", "TABLE"] = "RICH_TEXT"
    content: str = Field(default="", max_length=20000)
    sort_order: int = Field(default=0, ge=0)
    visible: bool = True

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        return _clean_text(value, "Section title") or ""


class SectionPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    section_type: Literal["RICH_TEXT", "IMAGE", "LINK", "TABLE"] | None = None
    content: str | None = Field(default=None, max_length=20000)
    sort_order: int | None = Field(default=None, ge=0)
    visible: bool | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        return _clean_text(value, "Section title")


class PageContentIn(BaseModel):
    kind: PageContentKind
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(default="", max_length=10000)
    url: str = Field(default="", max_length=1000)
    metadata: dict[str, Any] = Field(default_factory=dict)
    sort_order: int = Field(default=0, ge=0)
    visible: Literal[False] = False

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        return _clean_text(value, "Entry title") or ""

    @field_validator("url")
    @classmethod
    def url_must_be_external(cls, value: str) -> str:
        return _validate_external_url(value) or ""

    @model_validator(mode="after")
    def gallery_needs_image_url(self):
        if self.kind == "GALLERY" and not self.url:
            raise ValueError("Gallery entries need an image URL")
        return self


class PageContentPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=10000)
    url: str | None = Field(default=None, max_length=1000)
    metadata: dict[str, Any] | None = None
    sort_order: int | None = Field(default=None, ge=0)
    visible: bool | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str | None) -> str | None:
        return _clean_text(value, "Entry title")

    @field_validator("url")
    @classmethod
    def url_must_be_external(cls, value: str | None) -> str | None:
        return _validate_external_url(value)
