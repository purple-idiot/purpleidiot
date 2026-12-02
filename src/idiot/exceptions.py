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


class ProviderCapabilityError(PurpleIdiotError):
    pass


class ProviderRouteError(ProviderNotConfiguredError):
    pass


class ProviderRequestError(PurpleIdiotError):
    pass


class StructuredOutputError(PurpleIdiotError):
    pass


class StructuredOutputValidationError(StructuredOutputError, ValueError):
    pass


class ToolCallingProtocolError(ProviderRequestError):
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
        super().__init__("{} module shutdown operation(s) failed".format(len(self.errors)))
