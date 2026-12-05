"""
Environment Variable Interpolation Engine.
"""
import re
from typing import Dict, List, Optional
from core.models import Environment, KeyValueItem

VAR_REGEX = re.compile(r"\{\{([a-zA-Z0-9_\-\.]+)\}\}")

class EnvironmentEngine:
    def __init__(self, environments: Optional[List[Environment]] = None, active_env_id: Optional[str] = None):
        self.environments: List[Environment] = environments or []
        self.active_env_id: Optional[str] = active_env_id

    def get_active_env(self) -> Optional[Environment]:
        if not self.active_env_id:
            return None
        for env in self.environments:
            if env.id == self.active_env_id:
                return env
        return None

    def get_variables_map(self) -> Dict[str, str]:
        env = self.get_active_env()
        if not env:
            return {}
        var_map = {}
        for item in env.variables:
            if item.enabled and item.key.strip():
                var_map[item.key.strip()] = item.value
        return var_map

    def interpolate(self, text: str) -> str:
        if not text or not isinstance(text, str):
            return text
        
        var_map = self.get_variables_map()
        if not var_map:
            return text

        def replacer(match):
            key = match.group(1)
            return var_map.get(key, match.group(0))

        return VAR_REGEX.sub(replacer, text)

    def interpolate_dict(self, d: Dict[str, str]) -> Dict[str, str]:
        return {self.interpolate(k): self.interpolate(v) for k, v in d.items()}

    def interpolate_items(self, items: List[KeyValueItem]) -> List[KeyValueItem]:
        result = []
        for it in items:
            result.append(KeyValueItem(
                key=self.interpolate(it.key),
                value=self.interpolate(it.value),
                enabled=it.enabled
            ))
        return result
