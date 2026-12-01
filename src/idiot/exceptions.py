class PurpleIdiotError(Exception):
    pass


class DuplicateModuleError(PurpleIdiotError):
    pass


class DuplicateProviderError(PurpleIdiotError):
    pass


class ModuleNotFoundError(PurpleIdiotError, KeyError):
    pass


class MissingModuleDependencyError(PurpleIdiotError):
    pass


class CircularModuleDependencyError(PurpleIdiotError):
    pass


class ProviderNotFoundError(PurpleIdiotError, KeyError):
    pass


class ProviderNotConfiguredError(PurpleIdiotError):
    pass


class ProviderRequestError(PurpleIdiotError):
    pass


class AgentError(PurpleIdiotError):
    pass


class AgentProtocolError(AgentError):
    pass


class AgentToolError(AgentError):
    pass


class AgentStepLimitError(AgentError):
    pass


class RuntimeErrorBase(PurpleIdiotError):
    pass


class RuntimeStateError(RuntimeErrorBase):
    pass


class RuntimeStartError(RuntimeErrorBase):
    pass


class RuntimeShutdownError(RuntimeErrorBase):
    def __init__(self, errors):
        self.errors = tuple(errors)
        super().__init__(f"{len(self.errors)} module shutdown operation(s) failed")
