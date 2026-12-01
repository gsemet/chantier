"""What every JSON record has in common."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class Record(BaseModel):
    """What every record has in common: unknown keys are kept."""

    model_config = ConfigDict(extra="allow", defer_build=True)

    def to_data(self) -> dict[str, Any]:
        """The record as JSON data: the keys that were set, and no other."""
        return self.model_dump(mode="json", exclude_unset=True)

    def unset(self, name: str) -> None:
        """Take a key out of the record: it reads as its default and is no longer written."""
        field = type(self).model_fields.get(name)
        if field is not None:
            self.__dict__[name] = field.get_default(call_default_factory=True)
            self.model_fields_set.discard(name)
        elif self.__pydantic_extra__ is not None:
            self.__pydantic_extra__.pop(name, None)

    def append(self, name: str, value: Any) -> None:
        """Add to a list key by assigning it, so that the key counts as set and is written."""
        setattr(self, name, [*getattr(self, name), value])
