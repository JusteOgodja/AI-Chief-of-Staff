"""Keep the hosting dependency input parseable and version-equivalent."""
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def _pinned_requirements(path: str) -> dict[str, Requirement]:
    requirements = {}
    for line in (ROOT / path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # The hosting parser accepts flat PEP 508 requirements, not pip flags.
        assert not line.startswith("-"), f"Unsupported directive in {path}: {line}"
        requirement = Requirement(line)
        assert requirement.url is None
        assert len(requirement.specifier) == 1
        assert next(iter(requirement.specifier)).operator == "=="
        requirements[canonicalize_name(requirement.name)] = requirement
    return requirements


def test_runtime_lock_matches_tested_constraints():
    runtime = _pinned_requirements("requirements.txt")
    constraints = _pinned_requirements("constraints-py311.txt")
    test_only = {
        "httpcore", "httpx", "iniconfig", "packaging", "pluggy", "pygments", "pytest"
    }
    assert set(runtime) == set(constraints) - test_only
    for name, requirement in runtime.items():
        assert requirement.specifier == constraints[name].specifier
        assert requirement.marker == constraints[name].marker
