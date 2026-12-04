import frappe
from frappe import _
from frappe.utils import add_days, cint, cstr, flt, getdate, today

from erpnext.accounts.doctype.payment_entry.payment_entry import PaymentEntry

# All configurable values live here.
# Optional per-site override: site_config.json -> "cash_discount_config" (shallow merge).
DEFAULT_CONFIG = {
    "party_type": "Supplier",
    "reference_doctype": "Purchase Invoice",
    # Supplier fieldnames
    "supplier_buffer_days": "custom_buffer_time_allowed",
    "supplier_due_days": "custom_invoice_due_date_days",
    "supplier_based_on": "custom_invoice_due_date_based_on",
    "supplier_discount_percent": "custom_allow_cash_discount_",
    "supplier_applied_on": "custom_applied_on",
    # Supplier option value -> Purchase Invoice fieldname
    "based_on_map": {"Posting Date": "posting_date", "Supplier Invoice Date": "bill_date"},
    "applied_on_map": {"Taxable Amount": "net_total", "Grand Total": "grand_total"},
    # Used when based_on value is empty or not in based_on_map (first non-empty wins)
    "fallback_date_fields": ["bill_date", "posting_date"],
    # Purchase Invoice custom fields
    "pi_buffer_due_date": "custom_buffer_due_date",
    "pi_discount_applied": "custom_cash_discount_applied",
    # Payment Entry custom fields
    "pe_invoice_total": "custom_invoice_total",
    "pe_discount_amount": "custom_discount_amount",
    # Journal Entry
    "je_payment_entry_field": "custom_payment_entry",
    "je_voucher_type": "Debit Note",
    # Discount only when the payment fully settles the invoice.
    # Allowed shortfall (in currency) between outstanding and allocated amount.
    "full_settlement_tolerance": 1,
    # Payment Entries where Reference No / Date is not mandatory
    "no_reference_rules": [
        {"mode_of_payment": "RTGS", "paid_from": "ICICI BANK RTGS (TZULPL) - TZUPL"}
    ],
}


def get_config():
    config = dict(DEFAULT_CONFIG)
    config.update(frappe.conf.get("cash_discount_config") or {})
    return config


def get_supplier_settings(supplier, config):
    keys = [
        "supplier_buffer_days",
        "supplier_due_days",
        "supplier_based_on",
        "supplier_discount_percent",
        "supplier_applied_on",
    ]
    fieldnames = [config[k] for k in keys]
    values = frappe.db.get_value("Supplier", supplier, fieldnames, as_dict=True) or {}
    return {k: values.get(config[k]) for k in keys}


def get_discount_upto_date(pi, config=None, supplier_settings=None):
    """
    Last date up to which cash discount is allowed for an invoice.
    Priority: supplier buffer days > supplier due days > invoice fallback date.
    """
    config = config or get_config()
    s = supplier_settings or get_supplier_settings(pi.supplier, config)

    days = cint(s["supplier_buffer_days"]) or cint(s["supplier_due_days"])

    if days:
        date_field = config["based_on_map"].get(s["supplier_based_on"])
        base_date = pi.get(date_field) if date_field else None

        if not base_date:
            for fieldname in config["fallback_date_fields"]:
                if pi.get(fieldname):
                    base_date = pi.get(fieldname)
                    break

        if base_date:
            return add_days(getdate(base_date), days)

    # Old fallback when supplier has neither buffer nor due days
    return pi.get(config["pi_buffer_due_date"]) or pi.due_date


def apply_early_payment_discount(doc, method):
    config = get_config()

    if doc.party_type != config["party_type"]:
        return

    # Original values captured once, before the loop
    original_invoice_total = doc.total_allocated_amount or 0
    original_paid_amount = doc.paid_amount or 0
    original_base_paid_amount = doc.base_paid_amount or 0

    total_discount = 0

    for ref in doc.references:
        if ref.reference_doctype != config["reference_doctype"]:
            continue

        # Partial payment: no discount unless this payment fully settles the invoice
        shortfall = flt(ref.outstanding_amount) - flt(ref.allocated_amount)
        if shortfall > flt(config["full_settlement_tolerance"]):
            continue

        pi = frappe.get_doc(ref.reference_doctype, ref.reference_name)
        s = get_supplier_settings(pi.supplier, config)

        discount_percent = flt(s["supplier_discount_percent"])
        if not discount_percent:
            continue

        # Last eligible discount date (buffer days > invoice due date days)
        discount_upto_date = get_discount_upto_date(pi, config, s)
        if not discount_upto_date or getdate(doc.posting_date) > getdate(discount_upto_date):
            continue

        # Discount base comes from the supplier's "Applied On" option (net_total for Taxable Amount)
        base_field = config["applied_on_map"].get(s["supplier_applied_on"])
        if not base_field:
            continue
        invoice_base = flt(pi.get(base_field))

        # Discount on the invoice base, only once per invoice
        max_discount = invoice_base * discount_percent / 100
        already_used = flt(pi.get(config["pi_discount_applied"]))
        remaining = max_discount - already_used
        if remaining <= 0:
            continue

        # Safety: discount can never exceed what is being paid against this invoice
        discount = min(remaining, flt(ref.allocated_amount))
        if discount <= 0:
            continue

        # Update invoice
        pi.db_set(config["pi_discount_applied"], already_used + discount, update_modified=False)

        # Create Discount Journal Entry (one per invoice)
        create_discount_debit_note(pi, discount, pi.company, doc, config)

        total_discount += discount

    if total_discount <= 0:
        return

    # Set Payment Entry fields once, with the cumulative discount
    doc.db_set(config["pe_invoice_total"], original_invoice_total, update_modified=False)
    doc.db_set(config["pe_discount_amount"], total_discount, update_modified=False)
    doc.db_set("total_allocated_amount", original_invoice_total - total_discount, update_modified=False)
    doc.db_set("paid_amount", original_paid_amount - total_discount, update_modified=False)
    doc.db_set("base_paid_amount", original_base_paid_amount - total_discount, update_modified=False)


def set_invoice_total(doc, method=None):
    field = get_config()["pe_invoice_total"]
    if not doc.get(field):
        doc.set(field, doc.total_allocated_amount)


def create_discount_debit_note(pi, discount_amount, company, payment_entry, config=None):
    config = config or get_config()

    template_name = frappe.db.get_value(
        "Journal Entry Template",
        {"voucher_type": config["je_voucher_type"], "company": company},
        "name",
    )

    if not template_name:
        frappe.throw(
            _("No Journal Entry Template found with Voucher Type = {0} for company {1}").format(
                config["je_voucher_type"], company
            )
        )

    template = frappe.get_doc("Journal Entry Template", template_name)

    je = frappe.new_doc("Journal Entry")
    je.set(config["je_payment_entry_field"], payment_entry.name)
    je.voucher_type = config["je_voucher_type"]
    je.posting_date = today()

    supplier_line_found = False

    for row in template.accounts:
        acc = {"account": row.account}

        if row.account == pi.credit_to:
            supplier_line_found = True
            acc.update({
                "debit_in_account_currency": discount_amount,
                "party_type": config["party_type"],
                "party": pi.supplier,
                "reference_type": pi.doctype,
                "reference_name": pi.name,
            })
        else:
            acc.update({"credit_in_account_currency": discount_amount})

        je.append("accounts", acc)

    if not supplier_line_found:
        frappe.throw(
            _("{0} template must contain supplier payable account: {1}").format(
                config["je_voucher_type"], pi.credit_to
            )
        )

    je.insert()
    je.submit()

    return je.name


def validate_duplicate_cheque_no(doc, method=None):
    """
    Prevent duplicate cheque/reference no for same bank account.
    Same cheque no allowed in different banks.
    """
    if doc.payment_type == "Pay" and doc.reference_no:
        duplicate_filters = {
            "reference_no": cstr(doc.reference_no).strip(),
            "payment_type": "Pay",
            "company": doc.company,
            "paid_from": doc.paid_from,  # same bank account only
            "name": ["!=", doc.name],
            "docstatus": ["<", 2],
        }

        duplicate = frappe.db.get_value("Payment Entry", duplicate_filters, "name")

        if duplicate:
            frappe.throw(_(
                "Cheque/Reference No {0} is already used in Payment Entry {1} "
                "for the same Bank Account. Duplicate cheque no is not allowed "
                "within the same bank account unless the existing entry is cancelled."
            ).format(
                frappe.bold(doc.reference_no),
                frappe.bold(duplicate),
            ))


class CustomPaymentEntry(PaymentEntry):

    def validate(self):
        super().validate()

    def validate_transaction_reference(self):
        # Reference No / Date not mandatory for rules defined in config
        for rule in get_config()["no_reference_rules"]:
            if all(self.get(key) == value for key, value in rule.items()):
                return

        # Other cases -> ERPNext core validation
        super().validate_transaction_reference()