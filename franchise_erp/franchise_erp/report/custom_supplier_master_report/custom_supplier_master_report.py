# Copyright (c) 2026, Franchise Erp and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "supplier", "label": _("Supplier ID"), "fieldtype": "Link", "options": "Supplier", "width": 150},
		{"fieldname": "supplier_name", "label": _("Supplier Name"), "fieldtype": "Data", "width": 200},
		{"fieldname": "supplier_group", "label": _("Supplier Group"), "fieldtype": "Link", "options": "Supplier Group", "width": 150},
		{"fieldname": "supplier_type", "label": _("Supplier Type"), "fieldtype": "Data", "width": 130},
		{"fieldname": "primary_address", "label": _("Primary Address"), "fieldtype": "Data", "width": 300},
		{"fieldname": "billing_address", "label": _("Billing Address"), "fieldtype": "Data", "width": 300},
		{"fieldname": "city", "label": _("City"), "fieldtype": "Data", "width": 150},
		{"fieldname": "state", "label": _("State"), "fieldtype": "Data", "width": 130},
		{"fieldname": "pincode", "label": _("Pincode"), "fieldtype": "Data", "width": 90},
		{"fieldname": "country", "label": _("Country"), "fieldtype": "Link", "options": "Country", "width": 130},
		{"fieldname": "tax_id", "label": _("Tax ID"), "fieldtype": "Data", "width": 150},
		{"fieldname": "default_currency", "label": _("Default Currency"), "fieldtype": "Link", "options": "Currency", "width": 120},
		{"fieldname": "payment_terms", "label": _("Payment Terms"), "fieldtype": "Link", "options": "Payment Terms Template", "width": 180},
		{"fieldname": "website", "label": _("Website"), "fieldtype": "Data", "width": 180},
		{"fieldname": "email_id", "label": _("Email"), "fieldtype": "Data", "width": 180},
		{"fieldname": "mobile_no", "label": _("Mobile No"), "fieldtype": "Data", "width": 140},
		{"fieldname": "disabled", "label": _("Disabled"), "fieldtype": "Check", "width": 90},
		{"fieldname": "creation", "label": _("Created On"), "fieldtype": "Datetime", "width": 150},
	]

def full_address(alias):
	fields = ("address_line1", "address_line2", "city", "state", "pincode", "country")
	parts = ", ".join(f"NULLIF({alias}.{field}, '')" for field in fields)
	return f"NULLIF(CONCAT_WS(', ', {parts}), '')"


def linked_address(condition):
	return f"""(
		SELECT {full_address("a")}
		FROM `tabAddress` a
		INNER JOIN `tabDynamic Link` l
			ON l.parent = a.name
			AND l.parenttype = 'Address'
			AND l.parentfield = 'links'
		WHERE l.link_doctype = 'Supplier'
			AND l.link_name = s.name
			AND IFNULL(a.disabled, 0) = 0
			AND {condition}
		ORDER BY a.is_primary_address DESC, a.modified DESC
		LIMIT 1
	)"""

def get_data(filters):
	conditions = []
	values = {}

	if filters.get("supplier"):
		conditions.append("s.name = %(supplier)s")
		values["supplier"] = filters.supplier

	if filters.get("supplier_group"):
		conditions.append("s.supplier_group = %(supplier_group)s")
		values["supplier_group"] = filters.supplier_group

	if filters.get("supplier_type"):
		conditions.append("s.supplier_type = %(supplier_type)s")
		values["supplier_type"] = filters.supplier_type

	if filters.get("country"):
		conditions.append("s.country = %(country)s")
		values["country"] = filters.country

	if filters.get("city"):
		conditions.append("addr.city LIKE %(city)s")
		values["city"] = f"%{filters.city}%"

	# Works with both Check (1/0) and Select (Yes/No) filter types
	if filters.get("disabled") in (1, "1", "Yes"):
		conditions.append("s.disabled = 1")
	elif filters.get("disabled") == "No":
		conditions.append("s.disabled = 0")

	where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

	return frappe.db.sql(
		f"""
		SELECT
			s.name AS supplier,
			s.supplier_name,
			s.supplier_group,
			s.supplier_type,
			COALESCE(
    {full_address("pa")},
    {linked_address("a.is_primary_address = 1")},
    ''
) AS primary_address,
COALESCE(
    {linked_address("a.address_type = 'Billing'")},
    ''
) AS billing_address,
			GROUP_CONCAT(DISTINCT addr.city SEPARATOR ', ') AS city,
			GROUP_CONCAT(DISTINCT addr.state SEPARATOR ', ') AS state,
			GROUP_CONCAT(DISTINCT addr.pincode SEPARATOR ', ') AS pincode,
			s.country,
			s.tax_id,
			s.default_currency,
			s.payment_terms,
			s.website,
			COALESCE(
				NULLIF(s.email_id, ''),
				NULLIF(pc.email_id, ''),
				(SELECT ce.email_id FROM `tabContact Email` ce
					WHERE ce.parent = dlc.parent
					ORDER BY ce.is_primary DESC, ce.idx ASC LIMIT 1),
				NULLIF(pa.email_id, ''),
				(SELECT a2.email_id FROM `tabAddress` a2
					INNER JOIN `tabDynamic Link` dl2
						ON dl2.parent = a2.name
						AND dl2.parenttype = 'Address'
						AND dl2.parentfield = 'links'
					WHERE dl2.link_doctype = 'Supplier'
						AND dl2.link_name = s.name
						AND IFNULL(a2.disabled, 0) = 0
						AND IFNULL(a2.email_id, '') != ''
					ORDER BY a2.is_primary_address DESC, a2.modified DESC LIMIT 1)
			) AS email_id,
			COALESCE(
				NULLIF(s.mobile_no, ''),
				NULLIF(pc.mobile_no, ''),
				(SELECT cp.phone FROM `tabContact Phone` cp
					WHERE cp.parent = dlc.parent
					ORDER BY cp.is_primary_mobile_no DESC, cp.idx ASC LIMIT 1),
				NULLIF(pa.phone, ''),
				(SELECT a3.phone FROM `tabAddress` a3
					INNER JOIN `tabDynamic Link` dl3
						ON dl3.parent = a3.name
						AND dl3.parenttype = 'Address'
						AND dl3.parentfield = 'links'
					WHERE dl3.link_doctype = 'Supplier'
						AND dl3.link_name = s.name
						AND IFNULL(a3.disabled, 0) = 0
						AND IFNULL(a3.phone, '') != ''
					ORDER BY a3.is_primary_address DESC, a3.modified DESC LIMIT 1)
			) AS mobile_no,
			s.disabled,
			s.creation
		FROM `tabSupplier` s
		LEFT JOIN `tabDynamic Link` dl
			ON dl.link_doctype = 'Supplier'
			AND dl.link_name = s.name
			AND dl.parenttype = 'Address'
			AND dl.parentfield = 'links'
		LEFT JOIN `tabAddress` addr
			ON addr.name = dl.parent
			AND IFNULL(addr.disabled, 0) = 0
		LEFT JOIN `tabAddress` pa
			ON pa.name = s.supplier_primary_address
		LEFT JOIN `tabContact` pc
			ON pc.name = s.supplier_primary_contact
		LEFT JOIN `tabDynamic Link` dlc
			ON dlc.link_doctype = 'Supplier'
			AND dlc.link_name = s.name
			AND dlc.parenttype = 'Contact'
			AND dlc.parentfield = 'links'
		{where_clause}
		GROUP BY s.name
		ORDER BY s.supplier_name ASC
		""",
		values,
		as_dict=True,
	)