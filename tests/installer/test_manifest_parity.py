import unittest

from _model_support import (
    KINDS,
    LANGUAGES,
    PROFILES,
    load_manifest,
    load_model,
    selected_ids,
)


class ManifestParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load_manifest()
        cls.kit = load_model("kit")
        cls.items = cls.kit["items"]

    def test_kit_items_replace_every_manifest_row_without_changes(self):
        manifest_rows = {
            (row["kind"], row["id"]): (row["source"], row["filters"])
            for row in self.manifest
        }
        model_rows = {
            (item["kind"], item["id"]): (item["source"], item["filters"])
            for item in self.items
        }
        self.assertEqual(model_rows, manifest_rows)
        self.assertEqual(len(model_rows), len(self.manifest))

    def test_filtered_model_matches_manifest_for_every_profile_and_language(self):
        kinds = ("skill", "instruction", "agent")
        cases = 0
        for profile in PROFILES:
            for language in LANGUAGES:
                expected = selected_ids(self.manifest, profile, language, kinds)
                for source, items in (("manifest", self.manifest), ("model", self.items)):
                    cases += 1
                    with self.subTest(source=source, profile=profile, language=language):
                        self.assertEqual(selected_ids(items, profile, language, kinds), expected)
        self.assertEqual(cases, 70)

    def test_manifest_filter_tokens_preserve_comma_alternatives_and_wildcards(self):
        for row in self.manifest:
            with self.subTest(item=row["id"]):
                self.assertTrue(row["filters"])
                self.assertTrue(all(token and "," not in token for token in row["filters"]))
                self.assertTrue(all(token != "" for token in row["filters"]))

    def test_model_only_contains_manifest_kinds(self):
        self.assertTrue(all(item["kind"] in KINDS for item in self.items))


if __name__ == "__main__":
    unittest.main()
