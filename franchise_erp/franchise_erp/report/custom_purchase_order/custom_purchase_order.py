# Copyright (c) 2026, Franchise Erp and contributors
# For license information, please see license.txt

# import frappe


import json

import frappe

CHECK_FROM = "Pending Checker Approval"
CHECK_TO = "Pending Final Approval"
APPROVED_STATE = "Approved"
RESET_STATE = "Draft"


def execute(filters=None):
    filters = filters or {}
    return get_columns(), get_data(filters)


def get_columns():
    return [
        {"label": "ID", "fieldname": "name", "fieldtype": "Link", "options": "Purchase Order", "width": 160},
        {"label": "Workflow State", "fieldname": "workflow_state", "fieldtype": "Data", "width": 160},
        {"label": "Is Subcontracted", "fieldname": "is_subcontracted", "fieldtype": "Check", "width": 110},
        {"label": "Supplier", "fieldname": "supplier", "fieldtype": "Link", "options": "Supplier", "width": 160},
        {"label": "Company", "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 180},
        {"label": "Checker Name", "fieldname": "checker_name", "fieldtype": "Data", "width": 150},
        {"label": "Checking Date with Time", "fieldname": "checking_datetime", "fieldtype": "Datetime", "width": 170},
        {"label": "Approver Name", "fieldname": "approver_name", "fieldtype": "Data", "width": 150},
        {"label": "Approving Date & Time", "fieldname": "approving_datetime", "fieldtype": "Datetime", "width": 170},
    ]


def get_data(filters):
    conditions = {"docstatus": ["<", 2]}
    for key in ("company", "supplier", "workflow_state"):
        if filters.get(key):
            conditions[key] = filters[key]
    if filters.get("from_date") and filters.get("to_date"):
        conditions["transaction_date"] = ["between", [filters["from_date"], filters["to_date"]]]
    elif filters.get("from_date"):
        conditions["transaction_date"] = [">=", filters["from_date"]]
    elif filters.get("to_date"):
        conditions["transaction_date"] = ["<=", filters["to_date"]]

    pos = frappe.get_all(
        "Purchase Order",
        filters=conditions,
        fields=["name", "workflow_state", "is_subcontracted", "supplier", "company"],
        order_by="modified desc",
    )
    if not pos:
        return []

    names = [po.name for po in pos]
    versions = frappe.get_all(
        "Version",
        filters={"ref_doctype": "Purchase Order", "docname": ["in", names]},
        fields=["docname", "owner", "creation", "data"],
        order_by="creation asc",
    )

    full_names = {
        u.name: u.full_name
        for u in frappe.get_all("User", fields=["name", "full_name"])
    }

    history = {}
    for v in versions:
        try:
            changes = json.loads(v.data).get("changed", [])
        except Exception:
            continue

        row = history.setdefault(v.docname, {})
        user_name = full_names.get(v.owner) or v.owner

        for change in changes:
            if change[0] != "workflow_state":
                continue
            old, new = change[1], change[2]

            if new == RESET_STATE:
                # Sent back to Draft: clear old check/approval info
                row.clear()
            elif old == CHECK_FROM and new == CHECK_TO:
                row["checker_name"] = user_name
                row["checking_datetime"] = v.creation
            elif new == APPROVED_STATE:
                row["approver_name"] = user_name
                row["approving_datetime"] = v.creation

    for po in pos:
        po.update(history.get(po.name, {}))

    return pos