import frappe


def execute():
    for name in (
        "Journal Entry-naming_series-options",
    ):
        if frappe.db.exists("Property Setter", name):
            frappe.delete_doc("Property Setter", name, force=1, ignore_permissions=True)

    frappe.clear_cache(doctype="Journal Entry")