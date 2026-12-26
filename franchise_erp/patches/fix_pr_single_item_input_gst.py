import frappe


def execute():
	"""Fix custom_single_item_input_gst_amount on submitted Purchase Receipt Items
	using each item's own GST amount (cgst + sgst + igst) instead of the blended
	PR-level proportional distribution.

	Uses direct SQL UPDATE so `modified` and `modified_by` are NOT changed on
	either Purchase Receipt Item or parent Purchase Receipt.
	"""
	rows = frappe.db.sql(
		"""
		SELECT
			pri.name AS pri_name,
			pri.qty,
			pri.net_amount,
			pri.cgst_rate,
			pri.sgst_rate,
			pri.igst_rate,
			pri.cgst_amount,
			pri.sgst_amount,
			pri.igst_amount,
			pri.custom_single_item_input_gst_amount
		FROM `tabPurchase Receipt` pr
		JOIN `tabPurchase Receipt Item` pri ON pri.parent = pr.name
		WHERE pr.docstatus = 1
			AND pr.custom_source_sales_invoice IS NOT NULL
			AND pr.custom_source_sales_invoice != ''
		""",
		as_dict=True,
	)

	updates = []
	for r in rows:
		qty = abs(r.qty or 0)
		if not qty:
			continue

		item_gst = abs(
			(r.cgst_amount or 0)
			+ (r.sgst_amount or 0)
			+ (r.igst_amount or 0)
		)
		if not item_gst:
			gst_rate = (r.cgst_rate or 0) + (r.sgst_rate or 0) + (r.igst_rate or 0)
			if gst_rate:
				item_gst = abs(r.net_amount or 0) * gst_rate / 100.0

		if not item_gst:
			continue

		correct_gst = round(item_gst / qty, 2)
		old_gst = round(r.custom_single_item_input_gst_amount or 0, 2)

		if abs(correct_gst - old_gst) >= 0.02:
			updates.append((correct_gst, r.pri_name))

	for i in range(0, len(updates), 500):
		chunk = updates[i : i + 500]
		for correct_gst, pri_name in chunk:
			frappe.db.sql(
				"""
				UPDATE `tabPurchase Receipt Item`
				SET custom_single_item_input_gst_amount = %s
				WHERE name = %s
				""",
				(correct_gst, pri_name),
			)
		frappe.db.commit()

	print(f"fix_pr_single_item_input_gst: Updated {len(updates)} Purchase Receipt Item rows.")
