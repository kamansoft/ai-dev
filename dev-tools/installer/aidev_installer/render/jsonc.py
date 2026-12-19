"""Read and rewrite JSON with comments using only the standard library."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class JsoncError(ValueError):
    """Raised when JSONC cannot be parsed safely."""

    def __init__(self, message: str, snippet: str = "") -> None:
        super().__init__(message)
        self.snippet = snippet


class JsoncRewriteError(JsoncError):
    """Raised when a rewrite would discard JSONC comments."""


@dataclass(frozen=True)
class JsoncDocument:
    """Parsed JSONC data and its source characteristics."""

    data: Any
    text: str
    has_comments: bool


def parse_jsonc(text: str) -> JsoncDocument:
    """Parse JSONC text, including comments and trailing commas."""

    stripped, has_comments, comment_positions = _scan_jsonc(text)
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError as error:
        snippet = _line_snippet(text, error.lineno)
        message = (
            f"invalid JSONC at line {error.lineno}, column {error.colno}: {error.msg}"
            f"\nSnippet: {snippet}"
        )
        raise JsoncError(message, snippet) from error
    return JsoncDocument(data=data, text=text, has_comments=has_comments)


def read_jsonc(path: Path | str) -> JsoncDocument:
    """Read and parse a JSONC file."""

    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise JsoncError(f"cannot read JSONC file {source}: {error}") from error
    return parse_jsonc(text)


def rewrite_jsonc(
    original: str,
    data: Any,
    *,
    rewrite_jsonc: bool = False,
) -> str:
    """Rewrite JSONC as deterministic JSON, refusing comment loss by default."""

    document = parse_jsonc(original)
    if document.has_comments and not rewrite_jsonc:
        snippet = _comment_snippet(original)
        raise JsoncRewriteError(
            "JSONC contains comments; pass rewrite_jsonc=True to replace it with JSON. "
            f"Snippet: {snippet}",
            snippet,
        )
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


class _Scanner:
    """Walk JSONC text one character at a time and classify it."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.characters = list(text)
        self.index = 0
        self.in_string = False
        self.escaped = False

    def step_in_string(self, character: str) -> None:
        """Advance inside a string literal."""

        if self.escaped:
            self.escaped = False
        elif character == "\\":
            self.escaped = True
        elif character == '"':
            self.in_string = False
        self.index += 1

    def step_outside_string(self, character: str) -> bool:
        """Advance outside a string literal; return whether the index moved."""

        if character == '"':
            self.in_string = True
            self.index += 1
            return True
        return False


class _CommentScanner(_Scanner):
    """Find the comments of a JSONC text and blank them out."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.comment_positions: list[int] = []

    def scan(self) -> tuple[str, bool, list[int]]:
        """Return the stripped text, whether it had comments, and their positions."""

        while self.index < len(self.characters):
            self.step()
        stripped = _remove_trailing_commas("".join(self.characters))
        return stripped, bool(self.comment_positions), self.comment_positions

    def step(self) -> None:
        """Advance over the next character."""

        character = self.characters[self.index]
        if self.in_string:
            self.step_in_string(character)
            return
        if self.step_outside_string(character):
            return
        if self.text.startswith("//", self.index):
            self.skip_line_comment()
            return
        if self.text.startswith("/*", self.index):
            self.skip_block_comment()
            return
        self.index += 1

    def skip_line_comment(self) -> None:
        """Blank a line comment and move past it."""

        start = self.index
        self.index += 2
        while self.index < len(self.characters) and self.characters[self.index] not in "\r\n":
            self.index += 1
        self.comment_positions.extend(range(start, self.index))
        for position in range(start, self.index):
            self.characters[position] = " "

    def skip_block_comment(self) -> None:
        """Blank a block comment and move past it."""

        start = self.index
        self.index += 2
        while self.index < len(self.characters) and not self.text.startswith("*/", self.index):
            if self.characters[self.index] not in "\r\n":
                self.characters[self.index] = " "
            self.index += 1
        if self.index >= len(self.characters):
            raise JsoncError(
                "unterminated JSONC block comment",
                _line_snippet(self.text, self.text.count("\n", 0, start) + 1),
            )
        self.comment_positions.extend(range(start, self.index + 2))
        self.characters[start] = " "
        self.characters[start + 1] = " "
        self.characters[self.index] = " "
        self.characters[self.index + 1] = " "
        self.index += 2


class _CommaScanner(_Scanner):
    """Blank the trailing commas of a JSONC text."""

    def scan(self) -> str:
        """Return the text without trailing commas."""

        while self.index < len(self.characters):
            self.step()
        return "".join(self.characters)

    def step(self) -> None:
        """Advance over the next character."""

        character = self.characters[self.index]
        if self.in_string:
            self.step_in_string(character)
            return
        if self.step_outside_string(character):
            return
        if character == ",":
            self.blank_trailing_comma()
        self.index += 1

    def blank_trailing_comma(self) -> None:
        """Blank the comma when the next meaningful character closes a list or an object."""

        lookahead = self.index + 1
        while lookahead < len(self.characters) and self.characters[lookahead].isspace():
            lookahead += 1
        if lookahead < len(self.characters) and self.characters[lookahead] in "]}":
            self.characters[self.index] = " "


def _scan_jsonc(text: str) -> tuple[str, bool, list[int]]:
    return _CommentScanner(text).scan()


def _remove_trailing_commas(text: str) -> str:
    return _CommaScanner(text).scan()


def _line_snippet(text: str, line_number: int) -> str:
    lines = text.splitlines()
    if 1 <= line_number <= len(lines):
        return lines[line_number - 1].strip()
    return ""


def _comment_snippet(text: str) -> str:
    try:
        _, _, positions = _scan_jsonc(text)
    except JsoncError:
        return ""
    if not positions:
        return ""
    line_number = text.count("\n", 0, positions[0]) + 1
    return _line_snippet(text, line_number)
