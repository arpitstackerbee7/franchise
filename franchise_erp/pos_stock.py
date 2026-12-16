import frappe


def consolidate_on_submit(doc, method=None):
	"""Consolidate a single POS Invoice right after submit so stock is deducted immediately."""
	consolidate_one(doc.name)


def consolidate_one(pos_invoice_name):
	"""Create and submit a one-invoice POS Invoice Merge Log (core flow deducts stock)."""
	inv = frappe.db.get_value(
		"POS Invoice",
		pos_invoice_name,
		["customer", "company", "posting_date", "posting_time", "consolidated_invoice", "docstatus"],
		as_dict=True,
	)
	if not inv or inv.docstatus != 1 or inv.consolidated_invoice:
		return

	merge_log = frappe.new_doc("POS Invoice Merge Log")
	merge_log.customer = inv.customer
	merge_log.company = inv.company
	merge_log.posting_date = inv.posting_date
	merge_log.posting_time = inv.posting_time
	merge_log.set("pos_invoices", [{"pos_invoice": pos_invoice_name}])
	merge_log.save(ignore_permissions=True)
	merge_log.submit()