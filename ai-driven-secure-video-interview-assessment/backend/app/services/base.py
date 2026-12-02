from typing import Protocol


class BaseAIModule(Protocol):
    name: str
    version: str
    def health(self) -> dict: ...


class AIModuleRegistry:
    def __init__(self):
        self._modules = {}

    def register(self, module: BaseAIModule):
        self._modules[module.name] = module

    def get(self, name: str):
        return self._modules[name]

    def health(self) -> dict:
        return {name: module.health() for name, module in self._modules.items()}


registry = AIModuleRegistry()
