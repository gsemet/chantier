"""`note`, `log`, `handoff` and `asks`, which a steering session runs too, take `--epoch`: optional,
and a stale one is refused before anything is read out or written."""

from __future__ import annotations

import json

import pytest
from batch_helpers import record
from test_leases import Led, leased  # noqa: F401 - the `leased` fixture

from chantier.core.errors import EXIT_CONFLICT

STEERING_FORMS = [  # the form, and the notes and asks one run of it records
    (("note", "{cr}", "a note"), 1),
    (("log", "{cr}"), 0),
    (("handoff", "{cr}"), 0),
    (("asks",), 0),
    (("asks", "an ask"), 1),
]


@pytest.mark.parametrize(
    ("form", "adds"), STEERING_FORMS, ids=[" ".join(f) for f, _ in STEERING_FORMS]
)
def test_an_epoch_is_optional_and_a_stale_one_is_refused(
    leased: Led,  # noqa: F811
    form: tuple[str, ...],
    adds: int,
) -> None:
    repo, chantier, (one, _) = leased
    argv = [a.format(cr=one) for a in form]

    def written() -> int:
        data = record(repo)
        return len(data["crs"][0].get("notes", [])) + len(data.get("asks", []))

    start, before = written(), json.dumps(record(repo), sort_keys=True)
    code, _, err = chantier.bare(*argv, "--epoch", 9)
    assert code == EXIT_CONFLICT and "stale Foreman" in err
    assert json.dumps(record(repo), sort_keys=True) == before
    code, _, err = chantier.bare(*argv, "--epoch", 1)
    assert code == 0, err
    assert written() == start + adds
    code, _, err = chantier.bare(*argv)
    assert code == 0, err
    assert written() == start + 2 * adds
