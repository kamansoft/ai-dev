import unittest

from aidev_installer.render.regions import (
    REGION_END_TEMPLATE,
    REGION_START_TEMPLATE,
    has_region,
    render_region,
    strip_region,
)


class RegionRendererTests(unittest.TestCase):
    def test_inserts_exact_master_plan_markers(self) -> None:
        rendered = render_region("developer text\n", "rules", "managed rules")

        assert REGION_START_TEMPLATE.format(region="rules") in rendered
        assert REGION_END_TEMPLATE.format(region="rules") in rendered
        assert "developer text" in rendered
        assert has_region(rendered, "rules") is True

    def test_replaces_only_the_named_region(self) -> None:
        source = (
            "before\n"
            "<!-- >>> ai-dev:rules (managed, do not edit inside) >>> -->\n"
            "old\n"
            "<!-- <<< ai-dev:rules <<< -->\n"
            "after\n"
        )

        rendered = render_region(source, "rules", "new")

        assert "old" not in rendered
        assert "new" in rendered
        assert rendered.startswith("before\n")
        assert rendered.endswith("after\n")

    def test_is_idempotent(self) -> None:
        first = render_region("before\n", "rules", "managed")
        second = render_region(first, "rules", "managed")

        assert second == first
        assert second.count("<!-- >>> ai-dev:rules") == 1

    def test_strip_restores_the_original_outside_text(self) -> None:
        source = "before\n\nafter"

        rendered = render_region(source, "rules", "managed")
        stripped = strip_region(rendered, "rules")

        assert stripped == source
        assert has_region(stripped, "rules") is False

    def test_named_regions_are_independent(self) -> None:
        rendered = render_region("before\n", "rules", "rules body")
        rendered = render_region(rendered, "hooks", "hooks body")

        assert has_region(rendered, "rules") is True
        assert has_region(rendered, "hooks") is True
        assert "rules body" in rendered
        assert "hooks body" in rendered


if __name__ == "__main__":
    unittest.main()
