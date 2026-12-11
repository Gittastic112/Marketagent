import re
import unittest

from scripts.check_dependency_locks import ROOT, pins


class LockTests(unittest.TestCase):
    def test_dependency_graph_can_read_manifests_without_generated_locks(self):
        # GitHub gathers requirements text files in an isolated directory.
        manifests = {p.name: p for p in (ROOT / "backend").glob("requirements*.txt")}
        for name, path in manifests.items():
            for line in path.read_text().splitlines():
                include = re.match(r"\s*(?:-[rc]\s*|--(?:requirement|constraint)(?:=|\s+))(\S+)", line)
                if include:
                    with self.subTest(manifest=name, include=include[1]):
                        self.assertIn(include[1], manifests)

    def test_optional_profile_constraint_is_not_a_package(self):
        self.assertEqual(pins("-c requirements.lock\npackage==1.2"), {"package": "1.2"})

    def test_hashes_and_normalized_extras(self):
        self.assertEqual(
            pins(
                "Some_package[extra]==1.2 \\\n    --hash=sha256:" + "a" * 64,
                require_hashes=True,
            ),
            {"some-package": "1.2"},
        )

    def test_missing_hash_duplicate_and_unpinned_rejected(self):
        for value in (
            "package==1",
            "package>=1",
            "package @ https://example.invalid/x",
            "-e .",
            "package==1 --hash=sha256:"
            + "a" * 64
            + "\npackage==1 --hash=sha256:"
            + "a" * 64,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                pins(value, require_hashes=True)


if __name__ == "__main__":
    unittest.main()
