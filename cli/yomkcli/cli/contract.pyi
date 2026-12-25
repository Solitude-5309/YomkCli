class CommandExtension:
    EXTENSION_POINT_VERSION: str
    NAME: str | None
    def add_arguments(self, parser, cli_name: str, *,
                      argv: list[str] | None = None) -> None: ...

    def main(self, *, parser, args) -> int | None: ...


class VerbExtension:
    EXTENSION_POINT_VERSION: str
    NAME: str | None
    def add_arguments(self, parser, cli_name: str) -> None: ...
    def main(self, *, args) -> int | None: ...
