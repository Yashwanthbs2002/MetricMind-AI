"""Read prompt files. Prompts are kept outside the code so that changes are easy to review."""

from metricmind.config import PROJECT_ROOT


def load_prompt(name: str) -> str:
    return (PROJECT_ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8")
