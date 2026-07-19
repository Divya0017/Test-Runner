from repository_service import discover_tests


def test_discover_tests_supports_standard_and_inherited_tests(tmp_path):
    test_file = tmp_path / "tests" / "test_examples.py"
    test_file.parent.mkdir()
    test_file.write_text(
        """
def test_function():
    pass

class SharedChecks:
    def test_shared(self):
        pass

class TestFeature(SharedChecks):
    def test_direct(self):
        pass
""".strip(),
        encoding="utf-8",
    )

    node_ids = [test["node_id"] for test in discover_tests(tmp_path)]

    assert node_ids == [
        "tests/test_examples.py::test_function",
        "tests/test_examples.py::TestFeature::test_shared",
        "tests/test_examples.py::TestFeature::test_direct",
    ]


def test_discover_tests_supports_unittest_and_disabled_pytest_classes(tmp_path):
    test_file = tmp_path / "example_test.py"
    test_file.write_text(
        """
import unittest

class LoginTests(unittest.TestCase):
    def test_login(self):
        pass

class TestDisabled:
    __test__ = False

    def test_hidden(self):
        pass
""".strip(),
        encoding="utf-8",
    )

    node_ids = [test["node_id"] for test in discover_tests(tmp_path)]

    assert node_ids == ["example_test.py::LoginTests::test_login"]


def test_discover_tests_keeps_file_patterns_and_skips_hidden_paths(tmp_path):
    (tmp_path / "check.py").write_text("def test_ignored(): pass", encoding="utf-8")
    hidden = tmp_path / ".hidden" / "test_hidden.py"
    hidden.parent.mkdir()
    hidden.write_text("def test_hidden(): pass", encoding="utf-8")
    visible = tmp_path / "feature_test.py"
    visible.write_text("def test_visible(): pass", encoding="utf-8")

    node_ids = [test["node_id"] for test in discover_tests(tmp_path)]

    assert node_ids == ["feature_test.py::test_visible"]
