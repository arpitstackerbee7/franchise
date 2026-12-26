import re

import frappe
from frappe import _
from frappe.utils import flt

from erpnext.stock.serial_batch_bundle import SerialBatchCreation
from erpnext.stock.stock_ledger import make_sl_entries


@frappe.whitelist()
def backfill_serial_ledger(sales_invoice, dry_run=1):
	"""Backfill missing Inward SLE/SBB entries in Serial No Ledger for a Return Sales Invoice.

	- dry_run=1 (default): preview only, zero database writes.
	- dry_run=0: inserts historical Inward Serial and Batch Bundle + Stock Ledger Entry
	  at the Return SI's exact posting_date/posting_time and preserves the current Serial No
	  state if the serial already moved/delivered after the return date.
	"""
	frappe.only_for("System Manager")
	frappe.has_permission("Sales Invoice", "write", throw=True)
	is_dry_run = bool(frappe.utils.cint(dry_run))

	if not is_dry_run:
		frappe.db.sql(
			"SELECT name FROM `tabSales Invoice` WHERE name = %s FOR UPDATE",
			sales_invoice,
		)

	doc = frappe.get_doc("Sales Invoice", sales_invoice)
	doc.check_permission("write")

	if doc.docstatus != 1:
		frappe.throw(_("Sales Invoice must be submitted."))
	if not doc.is_return:
		frappe.throw(_("Only Return Sales Invoice is allowed."))

	posting_date = doc.posting_date
	posting_time = doc.posting_time or "00:00:00"
	return_posting_dt = f"{posting_date} {posting_time}"

	si_recovered, dn_recovered = _get_existing_inward_serials(doc)

	plans = []
	skipped = []
	errors = []
	records = []
	seen_serials = set()
	skipped_counts = {}

	def add_skip(serial, item_code, warehouse, reason_key, detail, sn_doc=None):
		skipped_counts[reason_key] = skipped_counts.get(reason_key, 0) + 1
		skipped.append(f"{serial}: {detail}")
		records.append(
			{
				"sales_invoice": doc.name,
				"posting_date": str(posting_date),
				"item_code": item_code or "",
				"warehouse": warehouse or "",
				"serial_no": serial,
				"action": "SKIPPED",
				"preserve_current_status": "",
				"current_status": (sn_doc.status if sn_doc else ""),
				"current_warehouse": (sn_doc.warehouse if sn_doc else ""),
				"current_company": (sn_doc.company if sn_doc else ""),
				"valuation_rate": "",
				"reason": f"{reason_key}: {detail}",
			}
		)

	for row in doc.items:
		item = frappe.get_cached_value(
			"Item",
			row.item_code,
			["has_serial_no", "has_batch_no", "is_stock_item"],
			as_dict=True,
		)
		if not item or not item.is_stock_item or not item.has_serial_no:
			continue
		if item.has_batch_no:
			errors.append(f"{row.item_code}: Serial + Batch item is not supported.")
			continue
		if flt(row.qty) >= 0:
			continue

		warehouse = row.warehouse
		if not warehouse:
			errors.append(f"{row.item_code}: Warehouse is missing.")
			continue

		wh_company = frappe.db.get_value("Warehouse", warehouse, "company")
		if wh_company != doc.company:
			errors.append(f"{row.item_code}: Warehouse company does not match {doc.company}.")
			continue

		serials = [sn.strip() for sn in re.split(r"[,;\n]+", row.serial_no or "") if sn.strip()]
		if not serials:
			errors.append(f"{row.item_code}: Serial Number is missing.")
			continue

		pending_serials = []
		for serial in serials:
			serial_key = serial.upper()
			if serial_key in seen_serials:
				add_skip(serial, row.item_code, warehouse, "duplicate_in_invoice", "Duplicate serial in invoice rows.")
				continue
			seen_serials.add(serial_key)

			if serial_key in si_recovered:
				add_skip(serial, row.item_code, warehouse, "already_in_si_ledger", "Inward entry already exists on this SI.")
				continue
			if serial_key in dn_recovered:
				add_skip(serial, row.item_code, warehouse, "already_in_dret_ledger", "Inward entry already exists on Return DN.")
				continue

			sn_doc = frappe.db.get_value(
				"Serial No",
				serial,
				["name", "item_code", "status", "warehouse", "company"],
				as_dict=True,
			)
			if not sn_doc:
				errors.append(f"{serial}: Serial Number does not exist.")
				records.append(
					{
						"sales_invoice": doc.name,
						"posting_date": str(posting_date),
						"item_code": row.item_code,
						"warehouse": warehouse,
						"serial_no": serial,
						"action": "ERROR",
						"preserve_current_status": "",
						"current_status": "",
						"current_warehouse": "",
						"current_company": "",
						"valuation_rate": "",
						"reason": "Serial Number does not exist.",
					}
				)
				continue
			if sn_doc.item_code != row.item_code:
				errors.append(f"{serial}: Item mismatch ({sn_doc.item_code} != {row.item_code}).")
				records.append(
					{
						"sales_invoice": doc.name,
						"posting_date": str(posting_date),
						"item_code": row.item_code,
						"warehouse": warehouse,
						"serial_no": serial,
						"action": "ERROR",
						"preserve_current_status": "",
						"current_status": sn_doc.status,
						"current_warehouse": sn_doc.warehouse or "",
						"current_company": sn_doc.company or "",
						"valuation_rate": "",
						"reason": f"Item mismatch ({sn_doc.item_code} != {row.item_code}).",
					}
				)
				continue

			# Safety check: if the serial has NO customer outward/PRT before this return
			# and is still held by (or was delivered out by) another company after return date, skip it.
			pre_entry = _get_latest_sle_before(serial, return_posting_dt)
			if pre_entry and pre_entry.company != doc.company and pre_entry.type_of_transaction == "Inward":
				post_customer_outward = _get_post_return_sle(
					serial, return_posting_dt, doc.name, exclude_company=doc.company
				)
				if not post_customer_outward or post_customer_outward.voucher_type in ("Delivery Note", "Sales Invoice"):
					add_skip(
						serial,
						row.item_code,
						warehouse,
						"no_prt_from_customer",
						f"No PRT/Outward from {pre_entry.company} before return date.",
						sn_doc=sn_doc,
					)
					continue

			# Find original outward SLE in doc.company (supports both Sales Invoice & Delivery Note).
			orig = _get_original_outward(doc.company, row.item_code, warehouse, serial, return_posting_dt)
			if not orig:
				add_skip(
					serial,
					row.item_code,
					warehouse,
					"original_outward_not_found",
					f"No original Outward SLE found in {doc.company}/{warehouse} before {return_posting_dt}.",
					sn_doc=sn_doc,
				)
				continue

			rate = flt(orig.incoming_rate)
			if rate < 0:
				errors.append(f"{serial}: Original valuation rate is negative ({rate}).")
				records.append(
					{
						"sales_invoice": doc.name,
						"posting_date": str(posting_date),
						"item_code": row.item_code,
						"warehouse": warehouse,
						"serial_no": serial,
						"action": "ERROR",
						"preserve_current_status": "",
						"current_status": sn_doc.status,
						"current_warehouse": sn_doc.warehouse or "",
						"current_company": sn_doc.company or "",
						"valuation_rate": rate,
						"reason": f"Original valuation rate is negative ({rate}).",
					}
				)
				continue

			has_later_sle = bool(_get_post_return_sle(serial, return_posting_dt, doc.name))
			pending_serials.append(
				{
					"serial_no": serial,
					"rate": rate,
					"snapshot": sn_doc,
					"preserve_snapshot": has_later_sle,
				}
			)
			records.append(
				{
					"sales_invoice": doc.name,
					"posting_date": str(posting_date),
					"item_code": row.item_code,
					"warehouse": warehouse,
					"serial_no": serial,
					"action": "WILL_INSERT" if is_dry_run else "INSERTED",
					"preserve_current_status": "YES" if has_later_sle else "NO",
					"current_status": sn_doc.status,
					"current_warehouse": sn_doc.warehouse or "",
					"current_company": sn_doc.company or "",
					"valuation_rate": rate,
					"reason": (
						"Historical Inward SLE/SBB; current status preserved (moved/delivered later)"
						if has_later_sle
						else "Missing Inward SLE/SBB"
					),
				}
			)

		if not pending_serials:
			continue

		# Group by rate so each Serial and Batch Bundle keeps exact valuation.
		by_rate = {}
		for entry in pending_serials:
			key = round(entry["rate"], 6)
			by_rate.setdefault(key, []).append(entry)

		for rate, entries in by_rate.items():
			plans.append(
				{
					"row": row,
					"item_code": row.item_code,
					"warehouse": warehouse,
					"rate": rate,
					"entries": entries,
				}
			)

	to_insert_serials = [e["serial_no"] for p in plans for e in p["entries"]]
	preserve_count = sum(1 for p in plans for e in p["entries"] if e["preserve_snapshot"])

	if is_dry_run:
		return {
			"sales_invoice": doc.name,
			"dry_run": 1,
			"to_insert_count": len(to_insert_serials),
			"preserve_status_count": preserve_count,
			"skipped_count": len(skipped),
			"skipped_breakdown": skipped_counts,
			"error_count": len(errors),
			"to_insert_sample": to_insert_serials[:20],
			"skipped_sample": skipped[:20],
			"errors_sample": errors[:20],
			"records": records,
		}

	if errors:
		frappe.throw(
			_(
				"Serial Ledger Backfill stopped because of validation errors:"
				"<br><br>{0}"
			).format("<br>".join(errors[:30]))
		)

	inserted = []
	prev_flag = frappe.flags.get("in_serial_ledger_backfill")
	frappe.flags.in_serial_ledger_backfill = True
	try:
		for plan in plans:
			row = plan["row"]
			serial_names = [e["serial_no"] for e in plan["entries"]]
			qty = len(serial_names)
			rate = plan["rate"]

			bundle = SerialBatchCreation(
				{
					"item_code": plan["item_code"],
					"warehouse": plan["warehouse"],
					"posting_date": posting_date,
					"posting_time": posting_time,
					"voucher_type": "Sales Invoice",
					"voucher_no": doc.name,
					"voucher_detail_no": row.name,
					"qty": qty,
					"actual_qty": qty,
					"avg_rate": rate,
					"incoming_rate": rate,
					"total_amount": qty * rate,
					"type_of_transaction": "Inward",
					"company": doc.company,
					"serial_nos": serial_names,
					"use_serial_batch_fields": 1,
					"make_bundle_from_sle": 1,
					"do_not_submit": 1,
					"custom_is_return_stock_recovery": 1,
				}
			).make_serial_and_batch_bundle(serial_nos=serial_names)

			if not bundle or not bundle.name:
				frappe.throw(_("Could not create Serial and Batch Bundle for {0}.").format(plan["item_code"]))

			make_sl_entries(
				[
					frappe._dict(
						{
							"item_code": plan["item_code"],
							"warehouse": plan["warehouse"],
							"company": doc.company,
							"posting_date": posting_date,
							"posting_time": posting_time,
							"voucher_type": "Sales Invoice",
							"voucher_no": doc.name,
							"voucher_detail_no": row.name,
							"actual_qty": qty,
							"incoming_rate": rate,
							"stock_uom": row.stock_uom,
							"serial_and_batch_bundle": bundle.name,
							"has_serial_no": 1,
							"has_batch_no": 0,
							"is_cancelled": 0,
							"project": row.project,
							"cost_center": row.cost_center,
						}
					)
				]
			)

			# Restore latest Serial No master state for serials that already had later SLEs.
			for entry in plan["entries"]:
				if entry["preserve_snapshot"]:
					snap = entry["snapshot"]
					frappe.db.set_value(
						"Serial No",
						entry["serial_no"],
						{
							"status": snap.status,
							"warehouse": snap.warehouse,
							"company": snap.company,
						},
						update_modified=False,
					)

			inserted.extend(serial_names)
	finally:
		frappe.flags.in_serial_ledger_backfill = prev_flag

	return {
		"sales_invoice": doc.name,
		"dry_run": 0,
		"inserted_count": len(inserted),
		"preserve_status_count": preserve_count,
		"skipped_count": len(skipped),
		"skipped_breakdown": skipped_counts,
		"error_count": 0,
		"records": records,
	}


@frappe.whitelist()
def backfill_all_bulk_sales_returns(dry_run=1, enqueue=0):
	"""Scan or backfill all submitted Bulk Sales Return invoices with missing ledger entries.

	Usage from bench console / execute:
	  bench --site <site> execute franchise_erp.serial_ledger_backfill.backfill_all_bulk_sales_returns --kwargs '{"dry_run": 1}'
	  bench --site <site> execute franchise_erp.serial_ledger_backfill.backfill_all_bulk_sales_returns --kwargs '{"dry_run": 0, "enqueue": 1}'
	"""
	frappe.only_for("System Manager")
	is_dry_run = bool(frappe.utils.cint(dry_run))
	should_enqueue = bool(frappe.utils.cint(enqueue))

	if not is_dry_run and should_enqueue:
		frappe.enqueue(
			"franchise_erp.serial_ledger_backfill._run_bulk_backfill_job",
			queue="long",
			timeout=3600,
			job_name="Bulk Serial Ledger Backfill",
			enqueue_after_commit=True,
		)
		return {"status": "Queued", "message": "Bulk Serial Ledger Backfill queued in background."}

	return _run_bulk_backfill(is_dry_run=is_dry_run)


def _run_bulk_backfill_job():
	return _run_bulk_backfill(is_dry_run=False)


def _run_bulk_backfill(is_dry_run=True):
	invoices = frappe.get_all(
		"Sales Invoice",
		filters={
			"docstatus": 1,
			"is_return": 1,
			"custom_bulk_sales_return": ["is", "set"],
		},
		pluck="name",
		order_by="posting_date asc, posting_time asc, creation asc",
	)

	summary = []
	total_insert = 0
	total_errors = 0

	for si_name in invoices:
		try:
			res = backfill_serial_ledger(si_name, dry_run=1 if is_dry_run else 0)
			cnt = res.get("to_insert_count") if is_dry_run else res.get("inserted_count")
			if cnt or res.get("error_count"):
				summary.append(
					{
						"sales_invoice": si_name,
						"count": cnt,
						"preserved": res.get("preserve_status_count", 0),
						"skipped": res.get("skipped_count", 0),
						"errors": res.get("error_count", 0),
					}
				)
				total_insert += cnt or 0
				total_errors += res.get("error_count", 0)
			if not is_dry_run and cnt:
				frappe.db.commit()
		except Exception:
			total_errors += 1
			if not is_dry_run:
				frappe.db.rollback()
			frappe.log_error(
				title=f"Serial Ledger Backfill Failed - {si_name}",
				message=frappe.get_traceback(),
			)

	return {
		"dry_run": 1 if is_dry_run else 0,
		"scanned_invoices": len(invoices),
		"affected_invoices": len(summary),
		"total_serials": total_insert,
		"total_errors": total_errors,
		"details": summary,
	}


def _get_existing_inward_serials(doc):
	"""Return (si_serials, dn_serials) that already have valid Inward SLE/SBB entries."""
	base = """
		SELECT DISTINCT sbe.serial_no
		FROM `tabStock Ledger Entry` sle
		INNER JOIN `tabSerial and Batch Bundle` sbb ON sbb.name = sle.serial_and_batch_bundle
		INNER JOIN `tabSerial and Batch Entry` sbe ON sbe.parent = sbb.name
		{join_clause}
		WHERE {where_clause}
			AND sle.actual_qty > 0
			AND sle.is_cancelled = 0
			AND sbb.docstatus = 1
			AND sbb.is_cancelled = 0
			AND sbb.type_of_transaction = 'Inward'
			AND sbe.docstatus = 1
			AND sbe.is_outward = 0
			AND sbe.serial_no IS NOT NULL
	"""

	si_serials = {
		s.upper()
		for s in frappe.db.sql(
			base.format(
				join_clause="",
				where_clause="sle.voucher_type = 'Sales Invoice' AND sle.voucher_no = %s",
			),
			doc.name,
			pluck=True,
		)
		if s
	}

	dn_serials = set()
	bulk_return = doc.get("custom_bulk_sales_return")
	if bulk_return:
		dn_serials = {
			s.upper()
			for s in frappe.db.sql(
				base.format(
					join_clause="INNER JOIN `tabDelivery Note` dn ON dn.name = sle.voucher_no",
					where_clause=(
						"sle.voucher_type = 'Delivery Note' "
						"AND dn.custom_bulk_sales_return = %s "
						"AND dn.is_return = 1 "
						"AND dn.docstatus = 1"
					),
				),
				bulk_return,
				pluck=True,
			)
			if s
		}

	return si_serials, dn_serials


def _get_latest_sle_before(serial, posting_dt):
	rows = frappe.db.sql(
		"""
		SELECT sle.company, sle.voucher_type, sle.voucher_no, sbb.type_of_transaction
		FROM `tabStock Ledger Entry` sle
		INNER JOIN `tabSerial and Batch Bundle` sbb ON sbb.name = sle.serial_and_batch_bundle
		INNER JOIN `tabSerial and Batch Entry` sbe ON sbe.parent = sbb.name
		WHERE sbe.serial_no = %s
			AND sle.is_cancelled = 0
			AND sbb.docstatus = 1
			AND sbb.is_cancelled = 0
			AND sle.posting_datetime < %s
		ORDER BY sle.posting_datetime DESC, sle.creation DESC
		LIMIT 1
		""",
		(serial, posting_dt),
		as_dict=True,
	)
	return rows[0] if rows else None


def _get_post_return_sle(serial, posting_dt, exclude_voucher_no, exclude_company=None):
	company_cond = "AND sle.company != %s" if exclude_company else ""
	params = [serial, posting_dt, exclude_voucher_no]
	if exclude_company:
		params.append(exclude_company)

	rows = frappe.db.sql(
		f"""
		SELECT sle.company, sle.voucher_type, sle.voucher_no, sbb.type_of_transaction
		FROM `tabStock Ledger Entry` sle
		INNER JOIN `tabSerial and Batch Bundle` sbb ON sbb.name = sle.serial_and_batch_bundle
		INNER JOIN `tabSerial and Batch Entry` sbe ON sbe.parent = sbb.name
		WHERE sbe.serial_no = %s
			AND sle.is_cancelled = 0
			AND sbb.docstatus = 1
			AND sbb.is_cancelled = 0
			AND sle.posting_datetime > %s
			AND sle.voucher_no != %s
			{company_cond}
		ORDER BY sle.posting_datetime DESC, sle.creation DESC
		LIMIT 1
		""",
		params,
		as_dict=True,
	)
	return rows[0] if rows else None


def _get_original_outward(company, item_code, warehouse, serial, posting_dt):
	rows = frappe.db.sql(
		"""
		SELECT
			sle.voucher_type,
			sle.voucher_no,
			sbe.incoming_rate
		FROM `tabStock Ledger Entry` sle
		INNER JOIN `tabSerial and Batch Bundle` sbb ON sbb.name = sle.serial_and_batch_bundle
		INNER JOIN `tabSerial and Batch Entry` sbe ON sbe.parent = sbb.name
		WHERE sle.company = %s
			AND sle.item_code = %s
			AND sle.warehouse = %s
			AND sle.actual_qty < 0
			AND sle.is_cancelled = 0
			AND sle.voucher_type IN ('Sales Invoice', 'Delivery Note')
			AND sbb.docstatus = 1
			AND sbb.is_cancelled = 0
			AND sbb.type_of_transaction = 'Outward'
			AND sbe.docstatus = 1
			AND sbe.is_outward = 1
			AND sbe.serial_no = %s
			AND sle.posting_datetime < %s
		ORDER BY sle.posting_datetime DESC, sle.creation DESC
		LIMIT 1
		""",
		(company, item_code, warehouse, serial, posting_dt),
		as_dict=True,
	)
	return rows[0] if rows else None
