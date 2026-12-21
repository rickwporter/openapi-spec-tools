"""Functions to merge two layouts together with."""
from copy import deepcopy

from openapi_spec_tools.layout.types import LayoutNode


def operations_to_node(node: LayoutNode) -> dict[str, LayoutNode]:
    """Create map of operationId to parent LayoutNode."""
    result = {node.identifier: node}
    for child in node.children:
        result.update(operations_to_node(child))

    return result


def operations_to_parent(node: LayoutNode) -> dict[str, LayoutNode]:
    """Map operations to their parents."""
    result = {}
    for child in node.children:
        result[child.identifier] = node
        result.update(operations_to_parent(child))
    return result


def find_peers(node: LayoutNode, op_id: str) -> list[str]:
    """Find something that is a peer of the specified op_id."""
    op_ids = [_.identifier for _ in node.children]
    if op_id in op_ids:
        return [_ for _ in op_ids if _ != op_id]

    for child in node.children:
        op_ids = find_peers(child, op_id)
        if op_ids:
            return op_ids

    return []


def missing_operation_ids(source: LayoutNode, destination: LayoutNode) -> list[str]:
    """Return operation ids that are leaves in source and absent from destination."""
    src_nodes = operations_to_node(source)
    src_ids = set(src_nodes)
    dst_ids = set(operations_to_node(destination))
    missing = src_ids - dst_ids

    # NOTE: order matters to get proper placement with new children
    return [
        op_id
        for op_id, node in src_nodes.items()
        if op_id in missing and op_id and not node.children and not node.reference
    ]


def _insert_child(children: list[LayoutNode], node: LayoutNode) -> list[LayoutNode]:
    """Return children with node inserted, ordered by command name."""
    return sorted(children + [node], key=lambda item: item.command)


def _shell_with_child(node: LayoutNode, child: LayoutNode) -> LayoutNode:
    """Copy a command node and keep only the provided child."""
    shell = deepcopy(node)
    shell.children = [child]
    return shell


def _ancestor_chain(source_parents: dict[str, LayoutNode], op_id: str) -> list[LayoutNode]:
    """Return source nodes from the operation parent up to the root."""
    chain = []
    current = source_parents.get(op_id)
    while current is not None:
        chain.append(current)
        current = source_parents.get(current.identifier)
    return chain


def _place_with_peer(
    source: LayoutNode,
    op_id: str,
    src_node: LayoutNode,
    dst_parents: dict[str, LayoutNode],
) -> bool:
    """Add the operation beside a peer that already exists in the destination."""
    for peer_id in find_peers(source, op_id):
        parent = dst_parents.get(peer_id)
        if parent is None:
            continue
        parent.children = _insert_child(parent.children, deepcopy(src_node))
        return True
    return False


def _anchor_for(
    chain: list[LayoutNode],
    destination: LayoutNode,
    dst_ops: dict[str, LayoutNode],
) -> tuple[LayoutNode, list[LayoutNode]]:
    """Find the destination command that should receive the missing operation.

    The returned list is the source commands, nearest parent first, that still need to be created
    under that anchor.
    """
    pending: list[LayoutNode] = []
    for node in chain:
        match = dst_ops.get(node.identifier)
        if match is not None and (match.children or match is destination):
            return match, pending
        pending.append(node)
    return destination, pending


def copy_operations(source: LayoutNode, destination: LayoutNode, operation_ids: list[str]) -> LayoutNode:
    """Copy the given source operations into the destination.

    An operation is placed beside a destination peer when one exists. Otherwise the source command
    chain is created under the nearest destination command that already exists, or under the
    destination root. The destination argument is left unchanged.
    """
    updated = deepcopy(destination)
    source_ops = operations_to_node(source)
    source_parents = operations_to_parent(source)

    for op_id in operation_ids:
        dst_ops = operations_to_node(updated)
        dst_parents = operations_to_parent(updated)
        src_node = source_ops[op_id]
        if _place_with_peer(source, op_id, src_node, dst_parents):
            continue

        chain = _ancestor_chain(source_parents, op_id)
        anchor, pending = _anchor_for(chain, updated, dst_ops)
        node = deepcopy(src_node)
        for ancestor in pending:
            node = _shell_with_child(ancestor, node)
        anchor.children = _insert_child(anchor.children, node)

    return updated


def copy_node_properties(properties: list[str], source: LayoutNode, destination: LayoutNode) -> LayoutNode:
    """Merge the specified properties from the original node (and sub-nodes) into the updated."""
    # map operations to nodes
    result = deepcopy(destination)
    dst_ops = operations_to_node(result)
    src_ops = operations_to_node(source)

    # iterate across the operations
    for name, dst_op in dst_ops.items():
        src_op = src_ops.get(name)
        if not src_op:
            continue

        # copy all properties for each node
        for prop in properties:
            if hasattr(src_op, prop):
                setattr(dst_op, prop, getattr(src_op, prop))
            elif prop in src_op.extra:
                dst_op.extra[prop] = src_op.extra[prop]

    return result


def _missing_subtree(node: LayoutNode, existing: set[str | None]) -> LayoutNode | None:
    """Copy node, keeping only leaves that are not already present."""
    copied = deepcopy(node)
    if not copied.children:
        if copied.identifier in existing:
            return None
        return copied

    children = []
    for child in copied.children:
        kept = _missing_subtree(child, existing)
        if kept is not None:
            children.append(kept)
    if not children:
        return None
    copied.children = children
    return copied


def _add_under_root(destination: LayoutNode, node: LayoutNode) -> None:
    """Add the missing parts of node under the destination root."""
    missing = _missing_subtree(node, set(operations_to_node(destination)))
    for child in destination.children:
        if child.identifier == missing.identifier:
            child.children = sorted(child.children + missing.children, key=lambda item: item.command)
            return

    destination.children = _insert_child(destination.children, missing)


def merge(original: LayoutNode, suggested: LayoutNode) -> LayoutNode:
    """Merge data from suggested into original."""
    updated = deepcopy(original)
    up_parents = operations_to_parent(updated)
    up_ops = operations_to_node(updated)
    sugg_ops = operations_to_node(suggested)
    sugg_parents = operations_to_parent(suggested)

    # prune the items no longer in use
    to_remove = [op_id for op_id, up_op in up_ops.items() if op_id not in sugg_ops and not up_op.children]
    for op_id in to_remove:
        # walk back up the parent tree until there are other children
        remove_id = op_id
        while remove_id:
            parent = up_parents.get(remove_id)
            if parent is None:
                break
            parent.children = [child for child in parent.children if child.identifier != remove_id]
            remove_id = None if parent.children else parent.identifier

    # add missing operations
    to_add = [op_id for op_id, sugg_op in sugg_ops.items() if op_id not in up_ops and not sugg_op.children]
    for op_id in to_add:
        add_id = op_id
        up_ops = operations_to_node(updated)
        up_parents = operations_to_parent(updated)

        # walk back up the parent tree until we find something
        while add_id:
            # find the peers in the suggested, so we can try to find similar in the updated
            sugg_peers = find_peers(suggested, add_id)
            sugg_op = sugg_ops.get(add_id)
            added = False
            for peer_id in sugg_peers:
                up_parent = up_parents.get(peer_id)
                if up_parent:
                    children = up_parent.children
                    # need to check because of way parents are added
                    if add_id not in [_.identifier for _ in children]:
                        up_parent.children = sorted(children + [sugg_op], key=lambda x: x.command)
                    added = True
                    break

            if added:
                # we added this, so move onto the next operation that needs to be added
                break

            # the suggested root has no parent, so unmatched commands go under the original root
            parent = sugg_parents.get(add_id)
            if parent is None or parent.identifier == suggested.identifier:
                _add_under_root(updated, sugg_op)
                add_id = None
            else:
                add_id = parent.identifier

    return updated
