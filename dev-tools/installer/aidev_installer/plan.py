"""Artifact data shapes and deterministic installation planning."""

from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Literal, Mapping, Sequence


ArtifactKind = Literal["file", "region", "json"]
JsonFormat = Literal["json", "jsonc"]


@dataclass(frozen=True)
class FileArtifact:
    """A whole file rendered by one installer owner."""

    path: str
    content: bytes
    mode: int = 0o644
    owner: str = "*"


@dataclass(frozen=True)
class RegionArtifact:
    """A managed text region rendered inside a shared project file."""

    path: str
    region: str
    content: str
    comment: str
    owner: str


@dataclass(frozen=True)
class JsonKeysArtifact:
    """A keyed JSON merge whose pointers are owned by one installer owner."""

    path: str
    keys: Mapping[str, Any]
    format: JsonFormat
    owner: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "keys", _freeze_mapping(self.keys))


@dataclass(frozen=True)
class PlannedFile:
    """A whole-file artifact with all owners retained after deduplication."""

    path: str
    content: bytes
    mode: int
    owners: tuple[str, ...]


@dataclass(frozen=True)
class PlannedRegion:
    """A managed region with all owners retained after deduplication."""

    path: str
    region: str
    content: str
    comment: str
    owners: tuple[str, ...]


@dataclass(frozen=True)
class PlannedJsonKeys:
    """A JSON merge with per-pointer ownership retained."""

    path: str
    keys: Mapping[str, Any]
    format: JsonFormat
    owners: tuple[str, ...]
    key_owners: Mapping[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "keys", _freeze_mapping(self.keys))
        object.__setattr__(
            self,
            "key_owners",
            MappingProxyType(
                {pointer: tuple(owners) for pointer, owners in self.key_owners.items()}
            ),
        )


@dataclass(frozen=True)
class PlanMetadata:
    """Project and toolkit metadata stored in the installation lock."""

    toolkit_version: str = ""
    toolkit_commit: str = ""
    profile: str = ""
    language: str = ""
    gitignore: Literal["no", "local", "shared"] = "no"
    track_notes: bool = True
    track_ai_dev: bool = True
    tools: tuple[str, ...] = ()
    components: tuple[str, ...] = ()
    allow_track: tuple[str, ...] = ()


@dataclass(frozen=True)
class InstallPlan:
    """A fully deduplicated plan ready for comparison or execution."""

    files: tuple[PlannedFile, ...] = ()
    regions: tuple[PlannedRegion, ...] = ()
    json_keys: tuple[PlannedJsonKeys, ...] = ()
    metadata: PlanMetadata = field(default_factory=PlanMetadata)


class PlanConflict(Exception):
    """Raised when two owners require incompatible content at one path."""

    def __init__(self, path: str, owners: Sequence[str], detail: str) -> None:
        self.path = path
        self.owners = tuple(owners)
        owner_text = ", ".join(self.owners)
        super().__init__(f"conflicting artifacts at {path!r} from owners [{owner_text}]: {detail}")


class Planner:
    """Collect strategy artifacts and merge compatible ownership."""

    def collect(
        self,
        strategies: Iterable[Any],
        context: Any,
    ) -> InstallPlan:
        """Collect artifacts from strategies and build a deduplicated plan."""

        collected: list[Any] = []
        tool_ids: list[str] = []
        for strategy in strategies:
            strategy_id = getattr(strategy, "id", None)
            if isinstance(strategy_id, str):
                tool_ids.append(strategy_id)
            for artifact in strategy.plan(context):
                collected.append(artifact)
        metadata = self._metadata(context, tuple(tool_ids))
        return self.plan_artifacts(collected, metadata)

    def plan_artifacts(
        self,
        artifacts: Iterable[Any],
        metadata: PlanMetadata | None = None,
    ) -> InstallPlan:
        """Merge a sequence of artifact data shapes into an installation plan."""

        files: dict[str, PlannedFile] = {}
        regions: dict[tuple[str, str], PlannedRegion] = {}
        json_values: dict[str, dict[str, Any]] = {}
        json_owners: dict[str, dict[str, tuple[str, ...]]] = {}
        json_formats: dict[str, JsonFormat] = {}
        json_all_owners: dict[str, tuple[str, ...]] = {}

        for artifact in artifacts:
            if isinstance(artifact, FileArtifact):
                self._merge_file(files, artifact)
            elif isinstance(artifact, RegionArtifact):
                self._merge_region(regions, artifact)
            elif isinstance(artifact, JsonKeysArtifact):
                self._merge_json(
                    artifact,
                    json_values,
                    json_owners,
                    json_formats,
                    json_all_owners,
                )
            else:
                raise TypeError(f"unsupported artifact type {type(artifact).__name__}")

        file_paths = set(files)
        region_paths = {path for path, _ in regions}
        json_paths = set(json_values)
        overlaps = file_paths & (region_paths | json_paths)
        if overlaps:
            path = sorted(overlaps)[0]
            owners = _unique(
                files[path].owners
                + tuple(
                    owner
                    for (region_path, _), region in regions.items()
                    if region_path == path
                    for owner in region.owners
                )
                + tuple(
                    owner
                    for json_path, owners in json_all_owners.items()
                    if json_path == path
                    for owner in owners
                )
            )
            raise PlanConflict(path, owners, "whole-file and partial-file artifacts overlap")

        planned_json = tuple(
            PlannedJsonKeys(
                path=path,
                keys=json_values[path],
                format=json_formats[path],
                owners=json_all_owners[path],
                key_owners=json_owners[path],
            )
            for path in json_values
        )
        return InstallPlan(
            files=tuple(files.values()),
            regions=tuple(regions.values()),
            json_keys=planned_json,
            metadata=metadata or PlanMetadata(),
        )

    def _merge_file(
        self,
        files: dict[str, PlannedFile],
        artifact: FileArtifact,
    ) -> None:
        _validate_path(artifact.path)
        existing = files.get(artifact.path)
        if existing is None:
            files[artifact.path] = PlannedFile(
                path=artifact.path,
                content=artifact.content,
                mode=artifact.mode,
                owners=_unique((artifact.owner,)),
            )
            return
        if existing.content != artifact.content or existing.mode != artifact.mode:
            raise PlanConflict(
                artifact.path,
                (*existing.owners, artifact.owner),
                "whole-file content or mode differs",
            )
        files[artifact.path] = PlannedFile(
            path=existing.path,
            content=existing.content,
            mode=existing.mode,
            owners=_unique((*existing.owners, artifact.owner)),
        )

    def _merge_region(
        self,
        regions: dict[tuple[str, str], PlannedRegion],
        artifact: RegionArtifact,
    ) -> None:
        _validate_path(artifact.path)
        _validate_region(artifact.region)
        key = (artifact.path, artifact.region)
        existing = regions.get(key)
        if existing is None:
            regions[key] = PlannedRegion(
                path=artifact.path,
                region=artifact.region,
                content=artifact.content,
                comment=artifact.comment,
                owners=_unique((artifact.owner,)),
            )
            return
        if existing.content != artifact.content or existing.comment != artifact.comment:
            raise PlanConflict(
                artifact.path,
                (*existing.owners, artifact.owner),
                f"managed region {artifact.region!r} differs",
            )
        regions[key] = PlannedRegion(
            path=existing.path,
            region=existing.region,
            content=existing.content,
            comment=existing.comment,
            owners=_unique((*existing.owners, artifact.owner)),
        )

    def _merge_json(
        self,
        artifact: JsonKeysArtifact,
        values: dict[str, dict[str, Any]],
        owners: dict[str, dict[str, tuple[str, ...]]],
        formats: dict[str, JsonFormat],
        all_owners: dict[str, tuple[str, ...]],
    ) -> None:
        _validate_path(artifact.path)
        path_values = values.setdefault(artifact.path, {})
        path_owners = owners.setdefault(artifact.path, {})
        existing_format = formats.get(artifact.path)
        if existing_format is not None and existing_format != artifact.format:
            raise PlanConflict(
                artifact.path,
                (artifact.owner,),
                f"JSON format differs between {existing_format!r} and {artifact.format!r}",
            )
        formats[artifact.path] = artifact.format
        for pointer, value in artifact.keys.items():
            _validate_pointer(pointer)
            if pointer in path_values and path_values[pointer] != value:
                raise PlanConflict(
                    artifact.path,
                    (*path_owners[pointer], artifact.owner),
                    f"JSON pointer {pointer!r} differs",
                )
            path_values[pointer] = value
            path_owners[pointer] = _unique((*path_owners.get(pointer, ()), artifact.owner))
        all_owners[artifact.path] = _unique(
            (*all_owners.get(artifact.path, ()), artifact.owner)
        )

    def _metadata(self, context: Any, tool_ids: tuple[str, ...]) -> PlanMetadata:
        toolkit_version = str(getattr(context, "toolkit_version", ""))
        toolkit_commit = str(getattr(context, "toolkit_commit", ""))
        if not toolkit_commit and "+" in toolkit_version:
            toolkit_version, toolkit_commit = toolkit_version.split("+", 1)
        context_tools = getattr(context, "tools", None)
        tools = tuple(context_tools) if context_tools is not None else tool_ids
        components = tuple(sorted(getattr(context, "components", ())))
        return PlanMetadata(
            toolkit_version=toolkit_version,
            toolkit_commit=toolkit_commit,
            profile=str(getattr(context, "profile", "")),
            language=str(getattr(context, "language", "")),
            gitignore=getattr(context, "gitignore", "no"),
            track_notes=bool(getattr(context, "track_notes", True)),
            track_ai_dev=bool(getattr(context, "track_ai_dev", True)),
            allow_track=tuple(getattr(context, "allow_track", ())),
            tools=_unique(tools),
            components=components,
        )


def _freeze_mapping(values: Mapping[str, Any]) -> Mapping[str, Any]:
    frozen: dict[str, Any] = {}
    for key, value in values.items():
        frozen[key] = _freeze_value(value)
    return MappingProxyType(frozen)


def _freeze_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return _freeze_mapping(value)
    if isinstance(value, list):
        return tuple(_freeze_value(item) for item in value)
    if isinstance(value, tuple):
        return tuple(_freeze_value(item) for item in value)
    return value


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        if value not in result:
            result.append(value)
    return tuple(result)


def _validate_path(path: str) -> None:
    if not isinstance(path, str) or not path:
        raise ValueError("artifact path must be a non-empty string")
    candidate = Path(path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError(f"artifact path must stay inside the project: {path!r}")


def _validate_region(region: str) -> None:
    if not isinstance(region, str) or not region:
        raise ValueError("managed region name must be a non-empty string")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
    if region[0].isalnum() and all(character in allowed for character in region):
        return
    raise ValueError(f"invalid managed region name {region!r}")


def _validate_pointer(pointer: str) -> None:
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise ValueError(f"JSON pointer must start with '/': {pointer!r}")
    if pointer != "/" and pointer.endswith("/"):
        raise ValueError(f"JSON pointer must not end with '/': {pointer!r}")
