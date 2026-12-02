"""Recommendation boundary and evidence-led investigation derived from VOYAGE."""


def approval_guard(operation):
    if operation != "recommend":
        raise PermissionError("Intervention requires separate human authorization")
    return "Human approval required before intervention."


def inspect_spans(spans):
    by_id, edges, conflicts, missing = {}, {}, set(), set()
    for span in spans:
        key = span["trace_id"], span["span_id"]
        if key in by_id and any(by_id[key][field] != span[field] for field in
                                ("component", "timestamp", "parent_span_id", "attributes")):
            conflicts.update([by_id[key]["evidence_ref"], span["evidence_ref"]])
        by_id[key] = span
    for span in spans:
        if span["parent_span_id"]:
            parent = by_id.get((span["trace_id"], span["parent_span_id"]))
            if parent:
                edge = (span["trace_id"], parent["component"], span["component"])
                edges.setdefault(edge, set()).update([parent["evidence_ref"], span["evidence_ref"]])
            else:
                missing.add("Missing parent span for " + span["evidence_ref"])
    return edges, conflicts, missing


def investigate(case, tools, policy, quarantined, record):
    schedule = [*tools.signals, "dependencies", "ownership", "runbooks"]
    results, missing = {}, set()
    for index, tool in enumerate(schedule):
        result, truncated = tools.read(tool)
        results[tool] = result
        if truncated:
            missing.add("Retrieval limit reached for " + tool)
        if tool in tools.signals and not result:
            missing.add("Missing scoped " + tool)
        returned = ([{"evidence_ref": e["evidence_ref"], "provenance": e["provenance"]} for e in result]
                    if tool in tools.signals else result)
        record(tool, tools.scope, returned, "truncated" if truncated else "retrieved",
               (schedule + ["assess"])[index + 1])
    spans = results["traces"]
    edges, conflicts, gaps = inspect_spans(spans)
    missing.update(gaps)
    conflicts.update(e["evidence_ref"] for e in quarantined if tools.matches(e)
                     and (e["component"] in tools.services or e["signal_type"] == "trace"))
    evidence = {e["evidence_ref"]: e for name in tools.signals for e in results[name]}
    known_spans = {(s["trace_id"], s["span_id"]): s for s in spans}
    for e in evidence.values():
        if e["span_id"] and (e["trace_id"], e["span_id"]) not in known_spans:
            missing.add("Missing linked span for " + e["evidence_ref"])
        elif e["span_id"]:
            span = known_spans[e["trace_id"], e["span_id"]]
            if span["component"] != e["component"]:
                conflicts.update([span["evidence_ref"], e["evidence_ref"]])
    graph = results["dependencies"]
    if graph["unknown_services"] or graph["unknown_dependency_lists"] or graph["unresolved_edges"]:
        missing.add("Incomplete service dependency inventory.")
    if any(not results["ownership"].get(service) for service in tools.services):
        missing.add("Missing service ownership.")
    observed = {(e["service"], e["rule"]): e["evidence_ref"] for e in case["ledger"]
                if e["evidence_ref"] in evidence}
    if tools.refs - evidence.keys():
        missing.add("Some detected observations were unavailable in bounded retrieval.")
    book = policy["fallback"]
    reason = "Insufficient corroborating evidence to identify a cause."
    refs = []
    if not conflicts and not missing:
        for rule in policy["rules"]:
            pairs = [tuple(pair) for pair in rule["requires"]]
            links = {tuple(link) for link in rule["links"]}
            if not set(pairs) <= observed.keys():
                continue
            cited = [evidence[observed[pair]] for pair in pairs]
            span_keys = {(e["trace_id"], e["span_id"]) for e in cited}
            if rule.get("same_span") and (len(span_keys) != 1 or not span_keys <= known_spans.keys()):
                missing.add("Required observations do not resolve to the same span.")
                break
            traces = {e["trace_id"] for e in cited if e["trace_id"]}
            trace_edges = {(trace, parent, child) for trace in traces for parent, child in links}
            if links and (len(traces) != 1 or not trace_edges <= edges.keys()
                          or not links <= {tuple(link) for link in graph["depends_on"]}):
                missing.add("Required trace and topology links lack corroboration.")
                break
            book, reason = rule["runbook"], rule["hypothesis"]
            refs = sorted({e["evidence_ref"] for e in cited}.union(*(edges[edge] for edge in trace_edges)))
            break
    if conflicts:
        reason = "Conflicting evidence requires operator review."
    if not refs:
        missing.add("Independent observations that explain the reported symptom.")
    missing.add("Operator confirmation of actual business impact and underlying cause.")
    runbook = results["runbooks"][book]
    return {"case_id": case["case_id"], "provenance": "synthetic", "observed": case["ledger"],
            "hypothesis": reason, "cause_status": "suspected" if refs else "undetermined",
            "references": refs, "conflicts": sorted(conflicts), "missing": sorted(missing),
            "span_edges": sorted({(parent, child) for _, parent, child in edges}),
            "impact": graph, "ownership": results["ownership"],
            "runbook": runbook, "approval": approval_guard("recommend")}
