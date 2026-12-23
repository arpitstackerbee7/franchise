# Copyright (c) 2026, Franchise Erp and contributors
# For license information, please see license.txt

# import frappe


# Copyright (c) 2026, Franchise Erp and contributors
# For license information, please see license.txt

import re
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import cstr, escape_html, flt, formatdate, getdate
from frappe.utils.pdf import get_pdf
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from franchise_erp.franchise_erp.doctype.sis_debit_note_log.sis_debit_note_log import (
	fetch_invoices,
)

REPORT_NAME = "Custom SIS Consolidated Debit Note Report"

# (fieldname, label, fieldtype, width)
FIELDS = [
	("name", "Invoice", "Link", 170),
	("posting_date", "Date", "Date", 95),
	("customer", "Customer", "Data", 150),
	("item_code", "Item Code", "Data", 130),
	("item_name", "Item", "Data", 150),
	("qty", "Qty", "Float", 70),
	("price_list_rate", "MRP", "Float", 90),
	("total_amount", "Total", "Float", 95),
	("discount_percentage", "Discount%", "Float", 85),
	("net_amount", "Realized Sale", "Float", 105),
	("gst_percent", "Output GST%", "Float", 95),
	("gst_amount", "Output GST Value", "Float", 115),
	("net_sale_value", "Taxable Value", "Float", 110),
	("margin_percent", "Margin%", "Float", 80),
	("margin_amount", "Margin Value", "Float", 105),
	("inv_base_value", "INV Base Value", "Float", 115),
	("in_put_gst_value", "Input GST Value", "Float", 115),
	("invoice_value", "Collectable", "Float", 105),
	("debit_note", "CD/DN", "Float", 95),
	("serial_no", "Serial No", "Data", 140),
]

# Same columns that the SIS Debit Note Log totals (except the sum of Discount %)
TOTAL_FIELDS = [
	"qty", "price_list_rate", "total_amount", "net_amount", "net_sale_value",
	"margin_amount", "inv_base_value", "invoice_value", "debit_note",
]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = []
	grand = dict.fromkeys(TOTAL_FIELDS, 0.0)

	for party in get_party_data(filters):
		for row in party["rows"]:
			data.append(dict(row, company=party["company"]))

		data.append(dict(party["totals"], company=party["company"], customer=_("Total"), bold=1))

		for field in TOTAL_FIELDS:
			grand[field] += party["totals"][field]

	if data:
		data.append(dict(grand, customer=_("Grand Total"), bold=1))

	return columns, data


def get_columns():
	columns = [{
		"fieldname": "company", "label": _("SIS Counter"),
		"fieldtype": "Link", "options": "Company", "width": 200,
	}]

	for fieldname, label, fieldtype, width in FIELDS:
		column = {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width}
		if fieldname == "name":
			column["options"] = "Delivery Note"
		if fieldtype == "Float":
			column["precision"] = 2
		columns.append(column)

	return columns


def get_counters(filters):
	"""SIS counters = companies with a SIS Configuration that the user can access."""
	configured = set(frappe.get_all(
		"SIS Configuration",
		filters={"docstatus": ["<", 2], "sis_debit_note_creation_period": ["is", "set"]},
		pluck="company",
	))
	allowed = set(frappe.get_list("Company", pluck="name", limit_page_length=0))
	counters = configured & allowed

	selected = frappe.parse_json(filters.get("company") or "[]")
	if selected:
		counters &= set(selected)

	return sorted(c for c in counters if c)


def match_discount(row, discount_filter):
	discount = flt(row.get("discount_percentage"))
	if discount_filter == "<= 10%":
		return discount <= 10
	if discount_filter == "> 10%":
		return discount > 10
	return True


def get_party_data(filters):
	if not filters.get("from_date") or not filters.get("to_date"):
		frappe.throw(_("Please select From Date and To Date"))

	if getdate(filters.from_date) > getdate(filters.to_date):
		frappe.throw(_("From Date cannot be greater than To Date"))

	parties = []

	for company in get_counters(filters):
		result = fetch_invoices(company, filters.from_date, filters.to_date)
		rows = [
			r for r in result["invoice_list"]
			if match_discount(r, filters.get("discount"))
		]
		if not rows:
			continue

		totals = {f: flt(sum(flt(r.get(f)) for r in rows), 2) for f in TOTAL_FIELDS}
		parties.append({"company": company, "rows": rows, "totals": totals})

	return parties


def format_value(row, fieldname, fieldtype):
	value = row.get(fieldname)
	if fieldtype == "Float":
		return "{:.2f}".format(flt(value))
	if fieldtype == "Date" and value:
		return formatdate(value)
	return cstr(value)


def period_text(filters):
	return "Invoice Report {0} to {1}".format(
		formatdate(filters.from_date), formatdate(filters.to_date)
	)


# ------------------------------------------------------------------
# Party-wise export
# ------------------------------------------------------------------

@frappe.whitelist()
def download(filters, file_format):
	if not frappe.get_doc("Report", REPORT_NAME).is_permitted():
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	filters = frappe._dict(frappe.parse_json(filters))
	parties = get_party_data(filters)

	if not parties:
		frappe.throw(_("No data found for the selected filters"))

	if file_format == "PDF":
		content, extension = build_pdf(parties, filters), "pdf"
	else:
		content, extension = build_excel(parties, filters), "xlsx"

	frappe.response["filename"] = "SIS_Debit_Note_{0}_to_{1}.{2}".format(
		filters.from_date, filters.to_date, extension
	)
	frappe.response["filecontent"] = content
	frappe.response["type"] = "binary"


def build_pdf(parties, filters):
	# PDF drops Item Code to keep the page readable (same columns as the Log print)
	fields = [f for f in FIELDS if f[0] != "item_code"]
	head = "".join("<th>{0}</th>".format(f[1]) for f in fields)
	pages = []

	for index, party in enumerate(parties):
		body = []
		for row in party["rows"]:
			cells = []
			for fieldname, label, fieldtype, width in fields:
				value = escape_html(format_value(row, fieldname, fieldtype))
				cells.append("<td>{0}</td>".format(value.replace("\n", "<br>")))
			body.append("<tr>{0}</tr>".format("".join(cells)))

		total_cells = []
		for fieldname, label, fieldtype, width in fields:
			if fieldname == "name":
				value = "Total"
			elif fieldname in TOTAL_FIELDS:
				value = "{:.2f}".format(party["totals"][fieldname])
			else:
				value = ""
			total_cells.append("<td>{0}</td>".format(value))
		body.append("<tr class='total'>{0}</tr>".format("".join(total_cells)))

		page_break = "page-break-before: always;" if index else ""
		pages.append(
			"<div style='{0}'><h2>{1}</h2><h3>{2}</h3>"
			"<table><thead><tr>{3}</tr></thead><tbody>{4}</tbody></table></div>".format(
				page_break, escape_html(party["company"]), period_text(filters),
				head, "".join(body),
			)
		)

	html = """<html><head><meta charset="utf-8"><style>
		h2, h3 {{ text-align: center; margin: 4px 0; }}
		table {{ width: 100%; border-collapse: collapse; }}
		th, td {{ border: 1px solid #000; padding: 2px; font-size: 7px; word-wrap: break-word; }}
		thead {{ display: table-header-group; }}
		tr {{ page-break-inside: avoid; }}
		tr.total td {{ font-weight: bold; }}
	</style></head><body>{0}</body></html>""".format("".join(pages))

	return get_pdf(html, {
		"orientation": "Landscape",
		"page-size": "A4",
		"margin-left": "5mm",
		"margin-right": "5mm",
	})


def sheet_title(name, used):
	base = re.sub(r"[\[\]:*?/\\]", " ", name).strip()[:31] or "Counter"
	title, n = base, 1
	while title.lower() in used:
		n += 1
		suffix = " ({0})".format(n)
		title = base[:31 - len(suffix)] + suffix
	used.add(title.lower())
	return title


def build_excel(parties, filters):
	"""One sheet per counter, so each party also prints on its own page."""
	wb = Workbook()
	wb.remove(wb.active)
	used = set()

	bold = Font(bold=True)
	fill = PatternFill("solid", fgColor="D9D9D9")
	side = Side(style="thin")
	border = Border(left=side, right=side, top=side, bottom=side)
	center = Alignment(horizontal="center")
	wrap = Alignment(wrap_text=True, vertical="top")

	for party in parties:
		ws = wb.create_sheet(sheet_title(party["company"], used))

		for line, text in enumerate([party["company"], period_text(filters)], start=1):
			ws.merge_cells(start_row=line, start_column=1, end_row=line, end_column=len(FIELDS))
			cell = ws.cell(row=line, column=1, value=text)
			cell.font = Font(bold=True, size=14 if line == 1 else 11)
			cell.alignment = center

		for col, (fieldname, label, fieldtype, width) in enumerate(FIELDS, start=1):
			cell = ws.cell(row=4, column=col, value=label)
			cell.font, cell.fill, cell.border, cell.alignment = bold, fill, border, wrap
			ws.column_dimensions[cell.column_letter].width = width / 7

		rows = list(party["rows"]) + [dict(party["totals"], name="Total", is_total=1)]

		for line, row in enumerate(rows, start=5):
			for col, (fieldname, label, fieldtype, width) in enumerate(FIELDS, start=1):
				value = row.get(fieldname)
				if row.get("is_total") and fieldname != "name" and fieldname not in TOTAL_FIELDS:
					value = None
				elif fieldtype == "Float":
					value = flt(value, 2)

				cell = ws.cell(row=line, column=col, value=value)
				cell.border, cell.alignment = border, wrap

				if fieldtype == "Float":
					cell.number_format = "0.00"
				elif fieldtype == "Date":
					cell.number_format = "DD-MM-YYYY"
				else:
					# keep text as text, never as a formula
					if isinstance(value, str):
						cell.data_type = "s"

				if row.get("is_total"):
					cell.font = bold

		ws.freeze_panes = "A5"
		ws.print_title_rows = "1:4"
		ws.page_setup.orientation = "landscape"
		ws.page_setup.paperSize = ws.PAPERSIZE_A4
		ws.sheet_properties.pageSetUpPr.fitToPage = True
		ws.page_setup.fitToWidth = 1
		ws.page_setup.fitToHeight = 0

	output = BytesIO()
	wb.save(output)
	return output.getvalue()