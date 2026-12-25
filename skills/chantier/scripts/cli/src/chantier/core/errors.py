"""The error every command raises, and the exit codes it carries."""

from __future__ import annotations

EXIT_USAGE, EXIT_PRECONDITION, EXIT_CONFLICT, EXIT_EXTERNAL, EXIT_BUDGET = 1, 2, 3, 4, 5


class ChantierError(Exception):
    """An error with the exit code the CLI must return. `public`, when set, says what failed with
    no path, session or thread id and no helper output: the text a record that is published may
    keep (the message itself, printed to the session, keeps the full text)."""

    def __init__(self, message: str, code: int = EXIT_PRECONDITION, public: str | None = None):
        super().__init__(message)
        self.code = code
        self.public = public
        # a refused list's problems by entry, `[{row, text}]`, for the page to show on its rows
        self.rows: list[dict[str, object]] = []
