"""Illustrative case economics, in USD. Rates entered as percentages."""
from math import isfinite

DEFAULTS = {"downtime": 4800000, "incidents": 30, "baseline": 4, "target": 2.5, "tools": 1200000,
            "tool_cut": 25, "engineering": 1000000, "capacity": 20, "operating": 650000,
            "investment": 350000, "discount": 10, "years": 3, "land": 185700, "expand": 600000,
            "cross_sell": 400000, "retain": 240000, "margin": 30}


def calculate(v):
    if v.keys() != DEFAULTS.keys() or any(type(n) not in (int, float) or not 0 <= n <= 1e12
                                          or not isfinite(n) for n in v.values()):
        raise ValueError("Enter bounded nonnegative numbers for every assumption")
    if (not 1 <= v["years"] <= 50 or int(v["years"]) != v["years"] or v["incidents"] <= 0
            or not 0 < v["baseline"] or v["target"] > v["baseline"] or v["margin"] >= 100
            or max(v["tool_cut"], v["capacity"], v["discount"]) > 100):
        raise ValueError("Invalid period, restoration time, incident volume or percentage")
    reduction = 1 - v["target"] / v["baseline"]
    downtime = reduction * v["downtime"]
    tools = v["tool_cut"] * v["tools"] / 100
    net = downtime + tools - v["operating"]
    opportunity = sum(v[k] for k in ("land", "expand", "cross_sell", "retain"))
    profit = opportunity * v["margin"] / 100
    return {"mttr_pct": reduction * 100, "hours_avoided": 12 * v["incidents"] * (v["baseline"] - v["target"]),
            "downtime_benefit": downtime, "tool_benefit": tools, "gross_benefit": downtime + tools,
            "net_benefit": net, "capacity_value": v["engineering"] * v["capacity"] / 100,
            "payback_months": 12 * v["investment"] / net if net > 0 else None,
            "npv": sum(net / (1 + v["discount"] / 100) ** t for t in range(1, int(v["years"]) + 1)) - v["investment"],
            "opportunity": opportunity, "recurring": v["retain"], "delivery_cost": opportunity - profit,
            "gross_profit": profit}


def proposal():
    hours = 8 * 40 * sum((0.5, 0.5, 2, 1, 1, 0.5, 0.5))
    cost = hours * 60 + 14800
    return {"hours": hours, "cost": cost, "price": cost / (1 - 0.30)}
