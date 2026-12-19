import unittest

from _model_support import (
    KINDS,
    LANGUAGES,
    MODEL_DIR,
    PROFILES,
    ROOT,
    extract_agent_body,
    frontmatter_value,
    load_model,
)


class KitModelSchemaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agents = load_model("agents")
        cls.instructions = load_model("instructions")
        cls.mcp = load_model("mcp")
        cls.kit = load_model("kit")

    def test_model_files_have_schema_version(self):
        for model in (self.agents, self.instructions, self.mcp, self.kit):
            self.assertEqual(model.get("schema_version"), 1)

    def test_agents_describe_exactly_the_three_existing_agents(self):
        expected = {
            "aidev-planner": {
                "title": "ai-dev Planner",
                "capabilities": {
                    "read": True,
                    "search": True,
                    "web": True,
                    "delegate": False,
                    "edit": "notes-story",
                    "execute": "readonly-allowlist",
                },
                "skills": [
                    "aidev-story-workflow",
                    "aidev-vector-stack",
                    "aidev-document-writer",
                    "aidev-coding-standards",
                    "aidev-ub-mode",
                    "aidev-architecture-diagrams",
                ],
                "hooks": ["planner-guard", "guards"],
                "role": "primary",
                "available_as_subagent": False,
            },
            "aidev-implementer": {
                "title": "ai-dev Implementer",
                "capabilities": {
                    "read": True,
                    "search": True,
                    "web": True,
                    "delegate": False,
                    "edit": "any",
                    "execute": "any",
                },
                "skills": [
                    "aidev-coding-standards",
                    "aidev-ub-mode",
                    "aidev-quality-gates",
                    "aidev-architecture-diagrams",
                    "aidev-local-env",
                    "aidev-story-workflow",
                    "aidev-git-workflow",
                    "aidev-vector-stack",
                ],
                "hooks": ["guards"],
                "role": "primary",
                "available_as_subagent": False,
            },
            "aidev-verifier": {
                "title": "ai-dev Verifier",
                "capabilities": {
                    "read": True,
                    "search": True,
                    "web": True,
                    "delegate": False,
                    "edit": "notes-logs",
                    "execute": "any",
                },
                "skills": [
                    "aidev-document-writer",
                    "aidev-story-workflow",
                    "aidev-coding-standards",
                    "aidev-quality-gates",
                    "aidev-ub-mode",
                    "aidev-architecture-diagrams",
                    "aidev-acceptance-evidence",
                    "aidev-local-env",
                ],
                "hooks": ["guards"],
                "role": "primary",
                "available_as_subagent": True,
            },
        }
        agents = self.agents.get("agents")
        self.assertIsInstance(agents, list)
        self.assertEqual({agent["id"] for agent in agents}, set(expected))
        self.assertEqual(len(agents), 3)
        for agent in agents:
            with self.subTest(agent=agent.get("id")):
                self.assertEqual(
                    set(agent),
                    {
                        "id",
                        "title",
                        "description",
                        "body",
                        "capabilities",
                        "skills",
                        "hooks",
                        "role",
                        "available_as_subagent",
                    },
                )
                for key, value in expected[agent["id"]].items():
                    self.assertEqual(agent[key], value)

    def test_agent_bodies_are_byte_identical_to_the_source_bodies(self):
        for agent in self.agents["agents"]:
            with self.subTest(agent=agent["id"]):
                source_path = ROOT / "agent-kit" / "agents" / f"{agent['id']}.agent.md"
                body_path = ROOT / "agent-kit" / agent["body"]
                source = source_path.read_bytes()
                self.assertTrue(source_path.is_file())
                self.assertTrue(body_path.is_file())
                self.assertEqual(body_path.read_bytes(), extract_agent_body(source))
                self.assertEqual(
                    agent["description"],
                    frontmatter_value(source, "description"),
                )
                self.assertEqual(agent["body"], f"agents/{agent['id']}.body.md")

    def test_agent_skills_and_hook_names_are_known_kit_items(self):
        kit_items = self.kit["items"]
        skill_ids = {item["id"] for item in kit_items if item["kind"] == "skill"}
        known_hooks = {"guards", "planner-guard"}
        for agent in self.agents["agents"]:
            with self.subTest(agent=agent["id"]):
                self.assertTrue(set(agent["skills"]).issubset(skill_ids))
                self.assertTrue(set(agent["hooks"]).issubset(known_hooks))

    def test_instructions_describe_all_existing_instruction_files(self):
        expected = {
            "aidev-golden-rules": ("**", ["*"], True),
            "aidev-ub-mode": (
                "**/*.{ts,tsx,js,jsx,mjs,cjs,py}",
                ["nestjs-typescript", "typescript", "python"],
                False,
            ),
            "aidev-nestjs-typescript": (
                "**/*.ts",
                ["nestjs-typescript", "typescript"],
                False,
            ),
            "aidev-python": ("**/*.py", ["python"], False),
            "aidev-php": ("**/*.php", ["php"], False),
        }
        instructions = self.instructions.get("instructions")
        self.assertIsInstance(instructions, list)
        self.assertEqual({item["id"] for item in instructions}, set(expected))
        self.assertEqual(len(instructions), len(expected))
        for instruction in instructions:
            with self.subTest(instruction=instruction.get("id")):
                self.assertEqual(
                    set(instruction),
                    {"id", "applies_to", "languages", "body", "always_on"},
                )
                applies_to, languages, always_on = expected[instruction["id"]]
                self.assertEqual(instruction["applies_to"], applies_to)
                self.assertEqual(instruction["languages"], languages)
                self.assertIs(instruction["always_on"], always_on)
                body_path = ROOT / "agent-kit" / instruction["body"]
                self.assertTrue(body_path.is_file())
                self.assertEqual(
                    frontmatter_value(body_path.read_bytes(), "applyTo"),
                    applies_to,
                )

    def test_mcp_contains_only_three_non_secret_launch_entries(self):
        aperio_tools = [
            "remember",
            "propose_memory",
            "recall",
            "update_memory",
            "forget",
            "self_remember",
            "self_recall",
            "self_update",
            "self_forget",
            "wiki_write",
            "wiki_search",
            "wiki_list",
            "wiki_get",
            "propose_wiki",
            "read_file",
            "grep_files",
            "write_file",
            "append_file",
            "edit_file",
        ]
        expected = {
            "aidev-qdrant": ("qdrant", ["*"]),
            "aidev-better-qdrant": ("better-qdrant", ["*"]),
            "aidev-aperio": ("aperio", aperio_tools),
        }
        servers = self.mcp.get("servers")
        self.assertIsInstance(servers, list)
        self.assertEqual({server["name"] for server in servers}, set(expected))
        self.assertEqual(len(servers), 3)
        for server in servers:
            with self.subTest(server=server.get("name")):
                self.assertEqual(
                    set(server),
                    {"name", "server", "command", "args", "tools"},
                )
                name, tools = expected[server["name"]]
                self.assertEqual(server["server"], name)
                self.assertEqual(server["command"], "ai-dev/dev-tools/vector/bin/mcp-launch.sh")
                self.assertEqual(server["args"], [name])
                self.assertEqual(server["tools"], tools)
                self.assertNotIn("env", server)
                self.assertNotIn("secret", server)

    def test_kit_declares_the_filter_contract_and_supported_dimensions(self):
        self.assertEqual(
            set(self.kit),
            {
                "schema_version",
                "toolkit_version",
                "profiles",
                "languages",
                "filter_semantics",
                "items",
            },
        )
        self.assertEqual(self.kit["toolkit_version"], {"source": "VERSION"})
        self.assertEqual(tuple(self.kit["profiles"]), PROFILES)
        self.assertEqual(tuple(self.kit["languages"]), LANGUAGES)
        self.assertEqual(
            self.kit["filter_semantics"],
            {
                "separator": ",",
                "match": "any",
                "tokens": ["profile", "lang:<language>", "*"],
            },
        )
        items = self.kit.get("items")
        self.assertIsInstance(items, list)
        self.assertTrue(items)
        seen = set()
        allowed_filters = set(PROFILES) | {f"lang:{language}" for language in LANGUAGES} | {"*"}
        for item in items:
            with self.subTest(item=item.get("id")):
                self.assertEqual(set(item), {"kind", "id", "source", "filters"})
                self.assertIn(item["kind"], KINDS)
                self.assertNotIn((item["kind"], item["id"]), seen)
                seen.add((item["kind"], item["id"]))
                self.assertTrue(item["filters"])
                self.assertTrue(set(item["filters"]).issubset(allowed_filters))
                self.assertTrue((ROOT / "agent-kit" / item["source"]).exists())

    def test_instruction_filters_and_agent_filters_match_their_metadata(self):
        instruction_items = {
            item["id"]: item for item in self.kit["items"] if item["kind"] == "instruction"
        }
        for instruction in self.instructions["instructions"]:
            with self.subTest(instruction=instruction["id"]):
                expected = ["*"] if instruction["languages"] == ["*"] else [
                    f"lang:{language}" for language in instruction["languages"]
                ]
                self.assertEqual(instruction_items[instruction["id"]]["filters"], expected)
        agent_items = {
            item["id"]: item for item in self.kit["items"] if item["kind"] == "agent"
        }
        for agent in self.agents["agents"]:
            with self.subTest(agent=agent["id"]):
                self.assertEqual(agent_items[agent["id"]]["filters"], ["*"])

    def test_model_directory_contains_only_the_canonical_model_files(self):
        self.assertEqual(
            {path.name for path in MODEL_DIR.iterdir() if path.is_file()},
            {"agents.json", "instructions.json", "mcp.json", "kit.json", "runtime.json"},
        )


if __name__ == "__main__":
    unittest.main()
