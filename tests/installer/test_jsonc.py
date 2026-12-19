import json
import tempfile
import unittest
from pathlib import Path

from aidev_installer.render.jsonc import (
    JsoncError,
    JsoncRewriteError,
    parse_jsonc,
    read_jsonc,
    rewrite_jsonc,
)


class JsoncReaderTests(unittest.TestCase):
    def test_parses_comments_and_trailing_commas(self) -> None:
        source = """{
  // project setting
  "name": "sample",
  /* enabled setting */
  "enabled": true,
  "items": [1, 2,],
}
"""

        document = parse_jsonc(source)

        assert document.data == {
            "name": "sample",
            "enabled": True,
            "items": [1, 2],
        }
        assert document.has_comments is True

    def test_reports_when_comments_are_absent(self) -> None:
        document = parse_jsonc('{"name": "sample"}')

        assert document.has_comments is False
        assert document.data == {"name": "sample"}

    def test_comment_markers_inside_strings_are_not_comments(self) -> None:
        document = parse_jsonc('{"url": "https://example.test/a//b"}')

        assert document.has_comments is False
        assert document.data == {"url": "https://example.test/a//b"}

    def test_invalid_json_error_includes_useful_snippet(self) -> None:
        with self.assertRaises(JsoncError) as raised:
            parse_jsonc('{\n  "name": "sample"\n  "broken": true,\n}')

        message = str(raised.exception)
        assert "line 3" in message
        assert '"broken": true' in message
        assert raised.exception.snippet

    def test_reads_jsonc_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "settings.jsonc"
            path.write_text('{"value": 1,}\n', encoding="utf-8")

            document = read_jsonc(path)

        assert document.data == {"value": 1}
        assert document.has_comments is False

    def test_refuses_rewrite_when_comments_exist(self) -> None:
        source = '{\n  // keep this explanation\n  "name": "sample"\n}\n'

        with self.assertRaises(JsoncRewriteError) as raised:
            rewrite_jsonc(source, {"name": "changed"})

        assert "rewrite_jsonc=True" in str(raised.exception)
        assert "keep this explanation" in str(raised.exception)

    def test_explicit_rewrite_removes_comments_and_trailing_commas(self) -> None:
        source = '{\n  // remove this explanation\n  "name": "sample",\n}\n'

        rendered = rewrite_jsonc(source, {"name": "changed"}, rewrite_jsonc=True)

        assert json.loads(rendered) == {"name": "changed"}
        assert "remove this explanation" not in rendered
        assert rendered.endswith("\n")


if __name__ == "__main__":
    unittest.main()
