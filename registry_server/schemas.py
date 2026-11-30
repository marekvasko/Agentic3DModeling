"""Typed inputs and outputs of the registry API (also the on-disk ``meta.json`` format)."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

MODEL_PATTERN = r"^[a-z0-9][a-z0-9_]{0,63}$"
SHA_PATTERN = r"^[0-9a-f]{40}$"

ModelName = Annotated[str, Path(pattern=MODEL_PATTERN, description="snake_case model name",
                                examples=["room_sensor"])]
CommitSha = Annotated[str, Path(pattern=SHA_PATTERN,
                                description="full 40-character git commit sha")]
VersionRef = Annotated[str, Path(
    description="full commit sha, unique sha prefix (>= 7 chars), release tag, or `latest`",
    examples=["latest"])]
Text = Annotated[str, StringConstraints(max_length=500)]


class PartInfo(BaseModel):
    """One separately printable part, as written by ``tools/build.py``."""
    stl: str = Field(description="file path relative to the version, e.g. `base.stl`")
    step: str
    bbox_mm: tuple[float, float, float] = Field(description="X, Y, Z size in print orientation")
    volume_cm3: float


class SketchInfo(BaseModel):
    """One 2D deliverable (cutting outline, drill template, ...)."""
    svg: str
    dxf: str
    bbox_mm: tuple[float, float] = Field(description="X, Y size")
    area_cm2: float


class FileEntry(BaseModel):
    path: str = Field(description="path below `/files/<model>/<ver>/`")
    size: int = Field(description="bytes")


class PublishInfo(BaseModel):
    """Where a version came from. Query parameters of the upload request."""
    model_config = ConfigDict(extra="forbid")

    ref: Text | None = Field(None, description="branch the commit was built from")
    pr: int | None = Field(None, ge=1, description="pull request number")
    tag: Text | None = Field(None, pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*$",
                             description="release tag; usable as version alias")
    message: Text | None = Field(None, description="commit subject")
    repo: Text | None = Field(None, pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$",
                              description="GitHub `owner/name`")
    run_url: Text | None = Field(None, pattern=r"^https://[^\s\"'<>]+$",
                                 description="CI run that built it (https only)")
    committed_at: datetime | None = None


class VersionSummary(PublishInfo):
    model_config = ConfigDict(extra="ignore")

    model: str
    commit: str
    uploaded_at: datetime
    thumbnail: str | None = Field(None, description="file path of a preview render, if any")
    parts: list[str] = Field(description="names of the printable parts")
    sketches: list[str] = Field(description="names of the 2D sketches")


class Version(PublishInfo):
    """One model at one git commit."""
    model_config = ConfigDict(extra="ignore")

    model: str
    commit: str
    uploaded_at: datetime
    thumbnail: str | None = None
    parts: dict[str, PartInfo]
    sketches: dict[str, SketchInfo]
    scenes: list[str] = Field(description="3D viewer scenes: `viewer/<scene>.json`")
    files: list[FileEntry]

    def summary(self) -> VersionSummary:
        return VersionSummary(**self.model_dump(exclude={"parts", "sketches", "scenes", "files"}),
                              parts=sorted(self.parts), sketches=sorted(self.sketches))


class ModelEntry(BaseModel):
    name: str
    versions: int = Field(description="number of published versions")
    latest: VersionSummary = Field(description="newest default-branch version (or the one "
                                               "matching the `commit` filter)")


class ModelList(BaseModel):
    models: list[ModelEntry]
    default_branch: str


class ModelVersions(BaseModel):
    name: str
    latest: str = Field(description="commit sha that `latest` resolves to")
    versions: list[VersionSummary] = Field(description="newest first")


class UploadResult(BaseModel):
    model: str
    commit: str
    files: int
    url: str = Field(description="path of the version's page")


class DeleteResult(BaseModel):
    deleted: str


class Health(BaseModel):
    ok: bool


class Error(BaseModel):
    detail: str
