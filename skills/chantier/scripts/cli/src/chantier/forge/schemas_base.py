"""The base of the published journal models (`schemas.py`, `schemas_sync.py`,
`schemas_forge.py`): the payload base class, the commit SHA, CR id and wait id types and the
length a SHA is shown with, kept here so each can import them with no cycle."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

SHA = r"^([0-9a-f]{40}|[0-9a-f]{64})$"
SHA_SHOWN = 7
CR_ID = r"^CR-[0-9]+$"
WAIT_ID = r"^w[0-9]+$"

Sha = Annotated[str, StringConstraints(pattern=SHA)]
CrId = Annotated[str, StringConstraints(pattern=CR_ID)]
WaitId = Annotated[str, StringConstraints(pattern=WAIT_ID)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
