import tempfile
import unittest
from pathlib import Path

from aidev_installer.render.frontmatter import (
    FrontmatterError,
    render_frontmatter,
    render_frontmatter_body,
)
from aidev_installer.render.template import (
    TemplateError,
    UnknownVariableError,
    render_template,
)


class TemplateRendererTests(unittest.TestCase):
    def test_renders_named_variables(self) -> None:
        rendered = render_template(
            "Hello {{name}}; version {{version}}.",
            {"name": "developer", "version": "1.2.3"},
        )

        assert rendered == "Hello developer; version 1.2.3."

    def test_unknown_variable_raises(self) -> None:
        with self.assertRaises(UnknownVariableError) as raised:
            render_template("Hello {{name}}.", {})

        assert "name" in str(raised.exception)

    def test_expressions_are_rejected_without_execution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            sentinel = Path(temporary) / "deleted"
            sentinel.write_text("safe", encoding="utf-8")

            with self.assertRaises(TemplateError):
                render_template(
                    "{{__import__('pathlib').Path('" + str(sentinel) + "').unlink()}}",
                    {},
                )

            assert sentinel.exists()

    def test_malformed_variable_is_rejected(self) -> None:
        with self.assertRaises(TemplateError):
            render_template("{{name!}}", {"name": "developer"})

    def test_values_are_not_rendered_recursively(self) -> None:
        rendered = render_template("{{value}}", {"value": "{{other}}", "other": "secret"})

        assert rendered == "{{other}}"


class FrontmatterRendererTests(unittest.TestCase):
    def test_renders_supported_yaml_subset_deterministically(self) -> None:
        values = {
            "name": "aidev-planner",
            "description": "Plans safely",
            "enabled": True,
            "limits": [1, 2],
            "tools": ["read", "search"],
        }

        body = render_frontmatter_body(values)

        assert body == (
            'name: "aidev-planner"\n'
            'description: "Plans safely"\n'
            "enabled: true\n"
            "limits:\n"
            "  - 1\n"
            "  - 2\n"
            "tools:\n"
            '  - "read"\n'
            '  - "search"\n'
        )
        assert render_frontmatter_body(values) == body

    def test_renders_complete_frontmatter_document(self) -> None:
        rendered = render_frontmatter({"name": "example"}, "Body\n")

        assert rendered.startswith("---\nname: \"example\"\n---\n")
        assert rendered.endswith("Body\n")

    def test_rejects_unsupported_values(self) -> None:
        with self.assertRaises(FrontmatterError):
            render_frontmatter_body({"value": 1.5})

        with self.assertRaises(FrontmatterError):
            render_frontmatter_body({"value": [1, "two"]})


if __name__ == "__main__":
    unittest.main()
