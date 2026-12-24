import frappe
from frappe import _
from frappe.utils import get_datetime

from erpnext.accounts.doctype.pos_closing_entry import pos_closing_entry as core
from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import POSClosingEntry
from erpnext.accounts.doctype.pos_invoice_merge_log.pos_invoice_merge_log import (
	consolidate_pos_invoices,
	unconsolidate_pos_invoices,
)


@frappe.whitelist()
def get_pos_invoices(start, end, pos_profile, user):
	"""Return all submitted POS Invoices in the session, including already-consolidated ones."""
	data = frappe.db.sql(
		"""
		select name, timestamp(posting_date, posting_time) as "timestamp"
		from `tabPOS Invoice`
		where owner = %s and docstatus = 1 and pos_profile = %s
		order by timestamp
		""",
		(user, pos_profile),
		as_dict=1,
	)
	data = [d for d in data if get_datetime(start) <= get_datetime(d.timestamp) <= get_datetime(end)]
	return [frappe.get_doc("POS Invoice", d.name).as_dict() for d in data]


def apply_patch(*args, **kwargs):
	"""Patch core.get_pos_invoices idempotently so closing entry includes consolidated invoices."""
	core.get_pos_invoices = get_pos_invoices


# Also patch on import (covers bench console / bench execute)
apply_patch()


class CustomPOSClosingEntry(POSClosingEntry):
	"""Support POS Closing Entry when POS Invoices are already consolidated on submit."""

	def validate_pos_invoices(self):
		invalid_rows = []
		for d in self.pos_transactions:
			invalid_row = {"idx": d.idx}
			pos_invoice = frappe.db.get_values(
				"POS Invoice",
				d.pos_invoice,
				["pos_profile", "docstatus", "owner"],
				as_dict=1,
			)[0]
			if pos_invoice.pos_profile != self.pos_profile:
				invalid_row.setdefault("msg", []).append(
					_("POS Profile doesn't match {}").format(frappe.bold(self.pos_profile))
				)
			if pos_invoice.docstatus != 1:
				invalid_row.setdefault("msg", []).append(_("POS Invoice is not submitted"))
			if pos_invoice.owner != self.user:
				invalid_row.setdefault("msg", []).append(
					_("POS Invoice isn't created by user {}").format(frappe.bold(self.owner))
				)
			if invalid_row.get("msg"):
				invalid_rows.append(invalid_row)

		if not invalid_rows:
			return

		error_list = []
		for row in invalid_rows:
			for msg in row.get("msg"):
				error_list.append(_("Row #{}: {}").format(row.get("idx"), msg))

		frappe.throw(error_list, title=_("Invalid POS Invoices"), as_list=True)

	def on_submit(self):
		# Only consolidate any POS Invoices that were not already consolidated on submit.
		unconsolidated = [
			d
			for d in self.pos_transactions
			if not frappe.db.get_value("POS Invoice", d.pos_invoice, "consolidated_invoice")
		]
		if unconsolidated:
			consolidate_pos_invoices(pos_invoices=unconsolidated, closing_entry=self)
		else:
			self.set_status(update=True, status="Submitted")
			self.db_set("error_message", "")
			self.update_opening_entry()

		frappe.publish_realtime(
			f"poe_{self.pos_opening_entry}_closed",
			self,
			docname=f"POS Opening Entry/{self.pos_opening_entry}",
		)

	def on_cancel(self):
		# Only unconsolidate merge logs created by this closing entry (pos_closing_entry = self.name).
		# Instant-consolidated merge logs have pos_closing_entry = None and stay untouched.
		has_closing_merge_logs = frappe.db.exists(
			"POS Invoice Merge Log",
			{"pos_closing_entry": self.name, "docstatus": ["in", [0, 1]]},
		)
		if has_closing_merge_logs:
			unconsolidate_pos_invoices(closing_entry=self)
		else:
			self.set_status(update=True, status="Cancelled")
			self.db_set("error_message", "")
			self.update_opening_entry(for_cancel=True)
