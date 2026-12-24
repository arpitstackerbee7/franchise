import frappe
from frappe import _
from frappe.utils import get_link_to_form

from erpnext.accounts.doctype.pos_invoice.pos_invoice import POSInvoice


class CustomPOSInvoice(POSInvoice):
	"""Allow cancelling auto-consolidated POS Invoices while respecting POS Closing Entry locks."""

	def before_cancel(self):
		pos_closing_entries = frappe.get_all(
			"POS Invoice Reference",
			ignore_permissions=True,
			filters={
				"pos_invoice": self.name,
				"parenttype": "POS Closing Entry",
				"docstatus": 1,
			},
			pluck="parent",
			limit=1,
		)
		if pos_closing_entries:
			frappe.throw(
				_("You need to cancel POS Closing Entry {0} to be able to cancel this document.").format(
					get_link_to_form("POS Closing Entry", pos_closing_entries[0])
				),
				title=_("Not Allowed"),
			)

		# If consolidated automatically on POS Invoice submit (without a Closing Entry),
		# cancel the linked POS Invoice Merge Log(s) so the consolidated Sales Invoice
		# and its Stock/GL/Serial No entries are reversed cleanly.
		merge_logs = frappe.get_all(
			"POS Invoice Reference",
			ignore_permissions=True,
			filters={
				"pos_invoice": self.name,
				"parenttype": "POS Invoice Merge Log",
				"docstatus": 1,
			},
			pluck="parent",
		)

		if merge_logs:
			for log_name in dict.fromkeys(merge_logs):
				merge_log = frappe.get_doc("POS Invoice Merge Log", log_name)
				if merge_log.docstatus == 1:
					merge_log.flags.ignore_permissions = True
					merge_log.cancel()

			# Reload after merge_log.cancel() updates consolidated_invoice, status,
			# modified timestamp, and re-attaches Serial and Batch Bundles.
			self.reload()
			return

		# Fallback: if consolidated_invoice is still set and submitted without a merge log
		if (
			self.consolidated_invoice
			and frappe.db.get_value("Sales Invoice", self.consolidated_invoice, "docstatus") == 1
		):
			frappe.throw(
				_("Cannot cancel POS Invoice {0} while consolidated Sales Invoice {1} is submitted.").format(
					self.name, get_link_to_form("Sales Invoice", self.consolidated_invoice)
				),
				title=_("Not Allowed"),
			)

	def delink_serial_and_batch_bundle(self):
		for row in self.items:
			if row.serial_and_batch_bundle:
				bundle_name = row.serial_and_batch_bundle
				if not self.consolidated_invoice:
					frappe.db.set_value(
						"Serial and Batch Bundle",
						bundle_name,
						{"is_cancelled": 1, "voucher_no": ""},
					)

				row.db_set("serial_and_batch_bundle", None)
				bundle_doc = frappe.get_doc("Serial and Batch Bundle", bundle_name)
				if bundle_doc.docstatus == 1:
					bundle_doc.flags.ignore_links = True
					bundle_doc.cancel()
