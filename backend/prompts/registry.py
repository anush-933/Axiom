import os
import yaml
import logging
from pathlib import Path
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

REQUIRED_PROMPTS = [
    "fault_diagnosis",
    "report_generator",
    "eval_judge",
    "intent_classifier",
    "summary_generator",
    "safety_checker",
    "query_expander",
]

_registry: Dict[str, Dict] = {}

def _load_prompts():
    """Load all YAML prompt files at module import time. Fails fast if any missing."""
    prompts_dir = Path(__file__).parent
    for name in REQUIRED_PROMPTS:
        yaml_path = prompts_dir / f"{name}.yaml"
        if not yaml_path.exists():
            raise FileNotFoundError(f"Required prompt file missing: {yaml_path}")
        with open(yaml_path, "r") as f:
            data = yaml.safe_load(f)
        if "name" not in data or "template" not in data or "version" not in data:
            raise ValueError(f"Prompt {name}.yaml missing required fields: name, template, version")
        _registry[name] = data
        logger.info(f"Loaded prompt: {name} v{data['version']}")

def get_prompt(name: str, version: Optional[str] = None) -> Dict[str, Any]:
    """Returns the prompt dict for the given name (latest version or specific version)."""
    if name not in _registry:
        raise KeyError(f"Prompt '{name}' not found in registry. Available: {list(_registry.keys())}")
    prompt = _registry[name]
    if version and prompt["version"] != version:
        raise ValueError(f"Version {version} not found for prompt '{name}'. Current version: {prompt['version']}")
    return prompt

def fill_prompt(name: str, version: Optional[str] = None, **kwargs) -> str:
    """Fill prompt template with kwargs. Returns the filled prompt string."""
    prompt = get_prompt(name, version)
    template = prompt["template"]
    try:
        return template.format_map(kwargs)
    except KeyError as e:
        raise ValueError(f"Missing template variable {e} for prompt '{name}'")

def get_active_version(name: str) -> str:
    """Returns the current version string for a prompt."""
    return get_prompt(name)["version"]

def list_prompts() -> list:
    """Returns list of all loaded prompts with metadata."""
    return [
        {
            "name": p["name"],
            "version": p["version"],
            "description": p.get("description", ""),
            "model": p.get("model", "unknown"),
        }
        for p in _registry.values()
    ]

# Load at module import time — fail fast if prompts are missing
_load_prompts()
