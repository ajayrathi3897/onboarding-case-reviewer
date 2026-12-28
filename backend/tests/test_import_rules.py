import ast
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1] / "app"
FORBIDDEN = ("app.db", "app.actions")


def imported_modules(source: str, package: str) -> set[str]:
    """Return every imported name as an absolute dotted path."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parents = package.split(".")
                parents = parents[: len(parents) - node.level + 1]
                base = ".".join([*parents, base]).rstrip(".")
            modules.add(base)
            modules.update(f"{base}.{alias.name}" for alias in node.names)
    return modules


def is_forbidden(module: str) -> bool:
    return any(module == name or module.startswith(f"{name}.") for name in FORBIDDEN)


@pytest.mark.parametrize("package", ["agents", "llm", "policy"])
def test_package_does_not_import_db_or_actions(package: str) -> None:
    files = list((APP_DIR / package).rglob("*.py"))
    assert files
    for path in files:
        modules = imported_modules(path.read_text(encoding="utf-8"), f"app.{package}")
        assert not [m for m in modules if is_forbidden(m)], path.name


def test_only_the_actions_package_changes_a_case_status() -> None:
    calls: list[str] = []
    updates: list[str] = []
    for path in APP_DIR.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        name = path.relative_to(APP_DIR).as_posix()
        calls += [name] * source.count(".record_action(")
        updates += [name] * source.count("UPDATE cases")
    assert calls == ["actions/execute.py"]
    assert updates == ["db/repository.py"]  # inside record_action


@pytest.mark.parametrize(
    "source",
    [
        "import app.db.pool",
        "from app import db",
        "from app.actions.execute import execute",
        "from ..db import repository",
        "from .. import actions",
        "def f():\n    import app.db",
    ],
)
def test_the_scan_detects_forbidden_imports(source: str) -> None:
    assert any(is_forbidden(m) for m in imported_modules(source, "app.agents"))
