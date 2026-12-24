import json
import frappe


def execute():
	"""Remove legacy van_* Custom Fields and clean Delivery Note field_order."""
	for doctype in ("Delivery Note", "Sales Invoice", "Sales Order"):
		fields = frappe.get_all(
			"Custom Field",
			filters={"dt": doctype, "fieldname": ["like", "van_%"]},
			pluck="name",
		)
		for field in fields:
			frappe.delete_doc("Custom Field", field, ignore_missing=True, force=True)

	ps_name = "Delivery Note-main-field_order"
	if frappe.db.exists("Property Setter", ps_name):
		val = frappe.db.get_value("Property Setter", ps_name, "value")
		if val and "van_" in val:
			try:
				items = json.loads(val)
				cleaned = [x for x in items if not str(x).startswith("van_")]
				frappe.db.set_value("Property Setter", ps_name, "value", json.dumps(cleaned))
			except Exception:
				pass

	frappe.db.commit()
