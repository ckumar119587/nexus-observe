"""Dependency impact derived from VOYAGE investigation.impact."""


def impact(components, config):
    """Traverse consumers of evidenced services, preserving explicit unknowns."""
    services, dependencies = config["services"], config["dependencies"]
    observed = set(components)
    known = observed & services.keys()
    reached = observed.copy()
    for _ in range(len(services)):
        parents = {parent for parent, deps in dependencies.items()
                   if parent in services and reached.intersection(deps)}
        if parents <= reached:
            break
        reached.update(parents)
    reached.intersection_update(services)
    edges = sorted([parent, dep] for parent in reached for dep in dependencies.get(parent, [])
                   if dep in reached)
    unresolved = sorted([parent, dep] for parent in reached for dep in dependencies.get(parent, [])
                        if dep not in services)
    return {
        "evidenced": sorted(known),
        "potential_consumers": sorted(reached - known),
        "depends_on": edges,
        "owners": {key: services[key].get("owner") for key in sorted(reached)},
        "unknown_services": sorted(observed - known),
        "unknown_dependency_lists": sorted(reached - dependencies.keys()),
        "unresolved_edges": unresolved,
    }
