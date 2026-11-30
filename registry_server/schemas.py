"""Typed inputs and outputs of the registry API (also the on-disk JSON formats)."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import Path
from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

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
BuildStatus = Literal["pending", "building", "ready", "failed"]
TOOLCHAIN_DIFF = ("packages the registry built with in another version than the commit's "
                  "`uv.lock` pins, e.g. `build123d 0.9.1 (commit pins 0.10.0)`")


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


class SyncRequest(BaseModel):
    """The deploy event CI sends: which commit of which repository to take a snapshot of."""
    model_config = ConfigDict(extra="forbid")

    repo: Text = Field(description="clone URL of the repository, e.g. "
                                   "`https://github.com/owner/name`")
    commit: str = Field(pattern=SHA_PATTERN, description="full sha of the commit to check out")
    branch: Text | None = Field(None, description="branch the commit is on (none for a tag build)")
    pr: int | None = Field(None, ge=1, description="pull request number")
    tag: Text | None = Field(None, pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*$",
                             description="release tag; usable as version alias")
    run_url: Text | None = Field(None, pattern=r"^https://[^\s\"'<>]+$",
                                 description="CI run that tested the commit (https only)")
    models: list[Annotated[str, StringConstraints(pattern=MODEL_PATTERN)]] | None = Field(
        None, max_length=500,
        description="the models this commit affects; each gets a new version. Omit to let "
                    "the registry pick every model whose sources differ from its newest "
                    "version on the same branch.")


class SyncResult(BaseModel):
    commit: str
    models: list[str] = Field(description="models that got a version for this commit")
    unchanged: list[str] = Field(description="models in the commit that were left as they are")
    url: str = Field(description="path of the page showing the result")


class ImportRequest(BaseModel):
    """Register every version the repository's history holds."""
    model_config = ConfigDict(extra="forbid")

    repo: Text | None = Field(None, description="clone URL; default: the tracked repository")


class ImportResult(BaseModel):
    commits: int = Field(description="commits that change a model, over all branches")
    added: int = Field(description="versions that were not in the registry before")
    models: list[str] = Field(description="models that have versions now")


class VersionRecord(BaseModel):
    """What the registry stores for a version (``meta.json``): where to get the sources."""
    model_config = ConfigDict(extra="ignore")

    model: str
    commit: str
    repo: str | None = Field(None, description="clone URL of the repository")
    ref: str | None = Field(None, description="branch the commit was synced from")
    pr: int | None = None
    tag: str | None = None
    message: str | None = Field(None, description="commit subject")
    run_url: str | None = None
    committed_at: datetime | None = None
    # "uploaded_at": versions published before the registry built from source
    synced_at: datetime = Field(validation_alias=AliasChoices("synced_at", "uploaded_at"))
    tree: str | None = Field(None, description="git tree sha of `models/<model>` at the commit")
    build_key: str | None = Field(None, description="cache key of the build of this version")

    @field_validator("repo", mode="before")
    @classmethod
    def _legacy_repo(cls, v):
        """Uploaded versions recorded GitHub's ``owner/name`` instead of a URL."""
        if isinstance(v, str) and "://" not in v and v.count("/") == 1:
            return f"https://github.com/{v}"
        return v


class BuildResult(BaseModel):
    """Outcome of one build, kept next to its files in the cache (``build.json``)."""
    status: Literal["ready", "failed"]
    built_at: datetime
    seconds: float
    log: str = Field(description="tail of the build output")
    toolchain_differences: list[str] = Field([], description=TOOLCHAIN_DIFF)
    thumbnail: str | None = None
    parts: dict[str, PartInfo] = {}
    sketches: dict[str, SketchInfo] = {}
    scenes: list[str] = []
    files: list[FileEntry] = []


class VersionSummary(VersionRecord):
    status: BuildStatus = Field(description="`pending`: not built yet (opening the version "
                                            "or downloading from it starts the build)")
    thumbnail: str | None = Field(None, description="file path of a preview render, once built")
    parts: list[str] = Field(description="names of the printable parts (empty until built)")
    sketches: list[str] = Field(description="names of the 2D sketches (empty until built)")


class Version(VersionRecord):
    """One model at one git commit, with the result of its build (if any yet)."""
    status: BuildStatus
    built_at: datetime | None = None
    log: str | None = Field(None, description="tail of the build output (when built or failed)")
    toolchain_differences: list[str] = Field([], description=TOOLCHAIN_DIFF)
    thumbnail: str | None = None
    parts: dict[str, PartInfo] = {}
    sketches: dict[str, SketchInfo] = {}
    scenes: list[str] = Field([], description="3D viewer scenes: `viewer/<scene>.json`")
    files: list[FileEntry] = []

    def summary(self) -> VersionSummary:
        return VersionSummary(
            **self.model_dump(exclude={"parts", "sketches", "scenes", "files", "log",
                                       "built_at", "toolchain_differences"}),
            parts=sorted(self.parts), sketches=sorted(self.sketches))


class ModelEntry(BaseModel):
    name: str
    versions: int = Field(description="number of versions")
    latest: VersionSummary = Field(description="newest default-branch version (or the one "
                                               "matching the `commit` filter)")


class ModelList(BaseModel):
    models: list[ModelEntry]
    default_branch: str


class ModelVersions(BaseModel):
    name: str
    latest: str = Field(description="commit sha that `latest` resolves to")
    versions: list[VersionSummary] = Field(description="newest first")


class DeleteResult(BaseModel):
    deleted: str


class Health(BaseModel):
    ok: bool


class Error(BaseModel):
    detail: str
