"""Deterministic account names for W-UI provisioning.

A plan may carry an optional ``username_template`` the operator sets. Tokens
``{buyer}`` (the customer's sanitized site username) and ``{order}`` (the sale
id) are filled in; when the template names no ``{order}`` the order id is
appended, so every account stays unique and reconcilable by name. The result is
reduced to the charset W-UI accepts for an operator username
(letters, digits, ``. _ -``), which is also valid for a client name.
"""
import re


def _clean(value):
    value = re.sub(r"[^A-Za-z0-9._-]", "-", str(value))
    value = re.sub(r"-{2,}", "-", value).strip("-._")
    return value[:60]


def account_name(template, order, buyer, fallback, prefix="", suffix=""):
    """Render a plan's username template, or ``fallback`` when it has none. A reseller's own
    ``prefix`` stands in front of either and their ``suffix`` after it."""
    if prefix or suffix:
        end = "-" + suffix[:16] if suffix else ""
        front = _clean((prefix[:16] + "-" if prefix else "") + account_name(template, order, buyer, fallback))
        return _clean(front[:60 - len(end)] + end)
    template = (template or "").strip()
    if not template:
        return _clean(fallback)
    buyer = re.sub(r"[^a-z0-9]", "", str(buyer or "").lower())[:16] or "member"
    order = re.sub(r"[^A-Za-z0-9]", "", str(order))[:24] or "order"
    name = template.replace("{buyer}", buyer)
    name = name.replace("{order}", order) if "{order}" in name else name + "-" + order
    cleaned = _clean(name)
    return cleaned if len(cleaned) >= 3 else _clean(fallback)
