"""Import rules (section 4.2), checked on the source code:

- agents import only from app.rag, app.specs, app.services and app.llm (plus their own package);
- no agent imports another agent;
- only the orchestrator imports agents;
- app/llm.py is the only module that creates an OpenAI client;
- the agents are exactly Orchestrator, QnA, Intake, Classification, Extraction, Eligibility and Revert
  follower (the Relationship Manager's follow-up on a reverted application).
"""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
AGENTS = APP / "agents"
AGENT_NAMES = {"orchestrator", "qna", "intake", "classification", "extraction", "eligibility", "revert_follower"}
ALLOWED_FOR_AGENTS = ("app.rag", "app.specs", "app.services", "app.llm", "app.config")


def imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.append(node.module)
            out += [f"{node.module}.{a.name}" for a in node.names]
    return [m for m in out if m == "app" or m.startswith("app.")]


def agent_of(path: Path) -> str:
    return path.relative_to(AGENTS).parts[0]


def test_agents_are_exactly_these():
    found = {p.name for p in AGENTS.iterdir() if p.is_dir() and not p.name.startswith("__")}
    assert found == AGENT_NAMES
    loose = [p.name for p in AGENTS.glob("*.py") if p.name != "__init__.py"]
    assert not loose, f"modules outside an agent package: {loose}"


def test_agents_import_only_allowed_layers_and_never_each_other():
    problems = []
    for path in AGENTS.rglob("*.py"):
        me = agent_of(path)
        for mod in imports(path):
            if mod.startswith("app.agents"):
                parts = mod.split(".")
                other = parts[2] if len(parts) > 2 else None
                if other in (None, me):
                    continue
                if me != "orchestrator":
                    problems.append(f"{path.relative_to(APP)} imports agent {other} ({mod})")
                continue
            if me == "orchestrator":
                continue  # the orchestrator may import agents and the API-free layers
            if not any(mod == p or mod.startswith(p + ".") for p in ALLOWED_FOR_AGENTS) and mod != "app":
                problems.append(f"{path.relative_to(APP)} imports {mod}")
    assert not problems, "\n".join(problems)


def test_only_orchestrator_imports_agents():
    problems = []
    for path in APP.rglob("*.py"):
        if AGENTS in path.parents:
            continue
        for mod in imports(path):
            if mod.startswith("app.agents") and not mod.startswith("app.agents.orchestrator"):
                problems.append(f"{path.relative_to(APP)} imports {mod}")
    assert not problems, "\n".join(problems)


def test_lower_layers_never_import_agents_or_api():
    problems = []
    for layer in ("rag", "specs", "services"):
        for path in (APP / layer).rglob("*.py"):
            for mod in imports(path):
                if mod.startswith(("app.agents", "app.api")):
                    problems.append(f"{path.relative_to(APP)} imports {mod}")
    assert not problems, "\n".join(problems)


def test_only_llm_module_creates_openai_clients():
    problems = []
    for path in APP.rglob("*.py"):
        if path == APP / "llm.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) else [])
                if any(n and n.split(".")[0] == "openai" for n in names):
                    problems.append(f"{path.relative_to(APP)} imports openai")
    assert not problems, "\n".join(problems)
