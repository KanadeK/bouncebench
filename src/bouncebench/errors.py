"""Expected errors at BounceBench's external boundaries."""


class BoundaryError(Exception):
    """A handled input, CLI, or filesystem error with one repair action."""

    def __init__(self, *, code: str, message: str, repair: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.repair = repair

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}\nrepair: {self.repair}"
