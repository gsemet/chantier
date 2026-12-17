"""A role the plugin no longer has (declared as `gone` in `roles.yaml`, with the role that replaces
it): its entries are taken out of each configuration layer as it is read, so no merge or check
sees them. `gone_warn` says each one; the files are never rewritten."""

from __future__ import annotations

from chantier.playbook.yaml_subset import Node
from chantier.skill_roles import gone_of

GONE_TEXT = 'role "{role}" is gone, ignored: set its models under "{now}"'


def drop_gone(tree: Node, roles_by_host: dict[str, list[str]]) -> list[tuple[int, str, str]]:
    """Take out of the tree the entries of the roles the plugin no longer has (declared as `gone`
    in roles.yaml), and the maps they leave empty: `(line, role, the role that replaces it)` for
    each. The file is not touched."""
    found: list[tuple[int, str, str]] = []
    hosts = tree.value.get("hosts") if tree.kind == "map" else None
    if hosts is None or hosts[1].kind != "map":
        return found
    for host, (_, hnode) in list(hosts[1].value.items()):
        held = hnode.value.get("roles") if hnode.kind == "map" else None
        if held is None or held[1].kind != "map":
            continue
        gone = gone_of(roles_by_host.get(host))
        here = [
            (line, role, gone[role]) for role, (line, _) in held[1].value.items() if role in gone
        ]
        for _, role, _ in here:
            del held[1].value[role]
        found += here
        if here and not held[1].value:
            del hnode.value["roles"]
        if here and not hnode.value:
            del hosts[1].value[host]
    if found and not hosts[1].value:
        del tree.value["hosts"]
    return found
