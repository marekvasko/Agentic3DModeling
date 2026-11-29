from tools.changed import plan

MODELS = ["a_model", "b_model", "c_model"]


def test_model_change_builds_only_that_model():
    p = plan(["models/b_model/model.py", "README.md"], MODELS)
    assert p == {"build": ["b_model"], "test": ["b_model"], "shared": False}


def test_shared_change_tests_all_builds_changed_only():
    p = plan(["tools/render.py", "models/a_model/test_model.py"], MODELS)
    assert p["build"] == ["a_model"] and p["test"] == MODELS


def test_docs_only_change_does_nothing():
    assert plan(["README.md", "AGENTS.md"], MODELS) == {"build": [], "test": [], "shared": False}


def test_deleted_or_unknown_model_ignored():
    assert plan(["models/gone/model.py", "models/__init__.py"], MODELS)["build"] == []


def test_unknown_base_tests_everything():
    assert plan(None, MODELS) == {"build": [], "test": MODELS, "shared": True}
