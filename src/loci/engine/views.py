"""What queries return: records joined with what they resolve to now.

Views are computed, never stored. They are plain values a host can serialize as is.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from loci.kernel.models import Place, Placement, Thing


class View(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PlacementView(View):
    """One placement with its place and its effective attributes."""

    placement: Placement
    thing: Thing
    place: Place
    path: list[str]  # place names from the top down, ending with this place
    effective: dict[str, list[str]] = Field(default_factory=dict)


class ResourceView(View):
    """A thing and what its binding says about the resource now."""

    thing: Thing
    status: Literal["found", "missing", "unavailable"]
    title: str | None = None
    reason: str = ""
