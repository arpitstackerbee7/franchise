# import frappe
# from frappe import _
# from frappe.utils import get_datetime

# from erpnext.accounts.doctype.pos_closing_entry import pos_closing_entry as core
# from erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry import POSClosingEntry


# def get_session_invoices(start, end, pos_profile, user):
# 	"""Same as core, but also returns already consolidated invoices (needed for reconciliation)."""
# 	data = frappe.db.sql(
# 		"""
# 		select name, timestamp(posting_date, posting_time) as "timestamp"
# 		from `tabPOS Invoice`
# 		where owner = %s and docstatus = 1 and pos_profile = %s
# 		order by timestamp
# 		""",
# 		(user, pos_profile),
# 		as_dict=1,
# 	)
# 	return [d for d in data if get_datetime(start) <= get_datetime(d.timestamp) <= get_datetime(end)]


# def apply_patch(*args, **kwargs):
# 	"""Idempotent. Called from before_request / before_job hooks so every worker is patched.

# 	Core functions (get_pos_invoices, make_closing_entry_from_opening,
# 	validate_session_invoices_are_included) look up get_session_invoices
# 	from the module globals at call time, so replacing it here is enough.
# 	"""
# 	core.get_session_invoices = get_session_invoices


# # Also patch on import (covers bench console / bench execute)
# apply_patch()


# class CustomPOSClosingEntry(POSClosingEntry):
# 	def validate_pos_invoices(self):
# 		# Same as core, minus the "already consolidated" check
# 		invalid_rows = []
# 		for d in self.pos_transactions:
# 			invalid_row = {"idx": d.idx}
# 			pos_invoice = frappe.db.get_values(
# 				"POS Invoice",
# 				d.pos_invoice,
# 				["pos_profile", "docstatus", "owner"],
# 				as_dict=1,
# 			)[0]
# 			if pos_invoice.pos_profile != self.pos_profile:
# 				invalid_row.setdefault("msg", []).append(
# 					_("POS Profile doesn't match {}").format(frappe.bold(self.pos_profile))
# 				)
# 			if pos_invoice.docstatus != 1:
# 				invalid_row.setdefault("msg", []).append(_("POS Invoice is not submitted"))
# 			if pos_invoice.owner != self.user:
# 				invalid_row.setdefault("msg", []).append(
# 					_("POS Invoice isn't created by user {}").format(frappe.bold(self.owner))
# 				)
# 			if invalid_row.get("msg"):
# 				invalid_rows.append(invalid_row)

# 		if not invalid_rows:
# 			return

# 		error_list = []
# 		for row in invalid_rows:
# 			for msg in row.get("msg"):
# 				error_list.append(_("Row #{}: {}").format(row.get("idx"), msg))

# 		frappe.throw(error_list, title=_("Invalid POS Invoices"), as_list=True)

# 	def on_submit(self):
# 		# Invoices are already consolidated at POS Invoice submit, so only close the session
# 		self.set_status(update=True, status="Submitted")
# 		self.db_set("error_message", "")
# 		self.update_opening_entry()
# 		frappe.publish_realtime(
# 			f"poe_{self.pos_opening_entry}_closed",
# 			self,
# 			docname=f"POS Opening Entry/{self.pos_opening_entry}",
# 		)

# 	def on_cancel(self):
# 		# Merge logs are not linked to this closing entry, so do not touch them.
# 		# Mirror what core does after cancelling: mark cancelled and unlink opening entry.
# 		self.set_status(update=True, status="Cancelled")
# 		self.db_set("error_message", "")
# 		self.update_opening_entry(for_cancel=True)