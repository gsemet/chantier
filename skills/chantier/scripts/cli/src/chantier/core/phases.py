"""The steps a Driver records (`chantier phase`): light, so the parser can import it."""

PHASES = (
    "investigator",
    "study",  # the study Driver's own work, in a study with a PR
    "coder",
    "inspector",
    "review",
    "debugger",
    "conflict-resolver",
    "rebase",
    "gate",
    "pr",
    "ci",
    "verifier",
    "release",
)
PHASE_DETAIL_MAX = 40
HOLD_DEFAULT, HOLD_MAX = 45, 90  # a lease hold's minutes: the default and the most
