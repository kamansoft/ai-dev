import contextlib
import io
import unittest

from aidev_installer.cli import main
from aidev_installer.registry import DuplicateStrategyError, Registry, registry


class RegistryTests(unittest.TestCase):
    def test_decorator_registers_and_gets_a_strategy(self) -> None:
        isolated = Registry()

        @isolated.register
        class DummyStrategy:
            id = "dummy"

        assert isolated.get("dummy") is DummyStrategy
        assert isolated.all() == (DummyStrategy,)

    def test_duplicate_id_raises_a_startup_error(self) -> None:
        isolated = Registry()

        @isolated.register
        class FirstStrategy:
            id = "duplicate"

        with self.assertRaises(DuplicateStrategyError):
            @isolated.register
            class SecondStrategy:
                id = "duplicate"

    def test_get_returns_none_for_unknown_id(self) -> None:
        assert Registry().get("missing") is None

    def test_product_registry_holds_the_supported_tools(self) -> None:
        assert [strategy.id for strategy in registry.all()] == [
            "antigravity",
            "claude",
            "copilot",
            "cursor",
            "kilo",
            "opencode",
        ]


class CliTests(unittest.TestCase):
    def test_help_exits_zero_and_lists_master_plan_interface(self) -> None:
        output = io.StringIO()

        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stdout(output):
            main(["--help"])

        assert raised.exception.code == 0
        help_text = output.getvalue()
        for command in ("init", "update", "verify", "uninstall", "plan", "list-tools", "doctor"):
            assert command in help_text
        for option in (
            "--tools",
            "--components",
            "--profile",
            "--language",
            "--gitignore",
            "--yes",
            "--dry-run",
            "--json",
            "--force",
            "--theirs",
            "--rewrite-jsonc",
        ):
            assert option in help_text

    def test_list_tools_exits_zero_and_lists_every_strategy(self) -> None:
        output = io.StringIO()

        with contextlib.redirect_stdout(output):
            result = main(["list-tools"])

        assert result == 0
        listing = output.getvalue()
        for tool_id in ("antigravity", "claude", "copilot", "cursor", "kilo", "opencode"):
            assert tool_id in listing

    def test_bad_usage_exits_two(self) -> None:
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
            main(["not-a-command"])

        assert raised.exception.code == 2


if __name__ == "__main__":
    unittest.main()
