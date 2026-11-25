from fashionlab.core.exceptions import ModelAlreadyRegisteredError, ModelNotFoundError


class ModelRegistry:
    def __init__(self, providers=()):
        self._providers = {}
        for provider in providers:
            self.register(provider)

    def register(self, provider):
        if provider.id in self._providers:
            raise ModelAlreadyRegisteredError(provider.id)
        self._providers[provider.id] = provider

    def get(self, provider_id):
        if provider_id not in self._providers:
            raise ModelNotFoundError(provider_id)
        return self._providers[provider_id]

    def list(self, task=None):
        return tuple(p for p in self._providers.values() if task is None or p.task == task)

    def compatible(self, request):
        return tuple(p for p in self.list() if p.capabilities().supports(request)[0])
