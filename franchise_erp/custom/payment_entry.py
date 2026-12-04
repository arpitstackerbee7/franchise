import frappe
#from frappe.utils import getdate
from frappe.utils import add_days, cint, getdate
from frappe.utils import today
from frappe import _

# def apply_early_payment_discount(doc, method):
#     if doc.party_type != "Supplier":
#         return

#     for ref in doc.references:
#         if ref.reference_doctype != "Purchase Invoice":
#             continue

#         pi = frappe.get_doc("Purchase Invoice", ref.reference_name)

#         # Decide last eligible discount date
#         discount_upto_date = (
#             pi.custom_buffer_due_date or pi.due_date
#         )

#         if getdate(doc.posting_date) > getdate(discount_upto_date):
#             continue

#         supplier = frappe.db.get_value(
#             "Supplier",
#             pi.supplier,
#             ["custom_allow_cash_discount_", "custom_applied_on"],
#             as_dict=True
#         )

#         if not supplier or not supplier.custom_allow_cash_discount_:
#             continue

#         discount_percent = supplier.custom_allow_cash_discount_

#         # Decide discount base
#         if supplier.custom_applied_on == "Taxable Amount":
#             invoice_base = pi.net_total
#         elif supplier.custom_applied_on == "Grand Total":
#             invoice_base = pi.grand_total
#         else:
#             continue

#         # Maximum discount allowed
#         max_discount = invoice_base * discount_percent / 100

#         already_used = pi.custom_cash_discount_applied or 0
#         remaining = max_discount - already_used

#         if remaining <= 0:
#             continue

#         # Discount on current payment
#         eligible_base = ref.allocated_amount
#         discount_on_payment = eligible_base * discount_percent / 100

#         discount = min(discount_on_payment, remaining)

#         if discount <= 0:
#             continue

#         # Update PI
#         pi.db_set(
#             "custom_cash_discount_applied",
#             already_used + discount,
#             update_modified=False
#         )

#         # Create Discount Journal Entry
#         create_discount_debit_note(pi, discount, pi.company, doc)

#         # Store original values
#         original_invoice_total = doc.total_allocated_amount or 0
#         original_paid_amount = doc.paid_amount or 0
#         original_base_paid_amount = doc.base_paid_amount or 0

#         # Store original invoice amount
#         doc.db_set(
#             "custom_invoice_total",
#             original_invoice_total,
#             update_modified=False
#         )

#         # Store discount amount
#         doc.db_set(
#             "custom_discount_amount",
#             discount,
#             update_modified=False
#         )

#         # Update Total Allocated Amount
#         doc.db_set(
#             "total_allocated_amount",
#             original_invoice_total - discount,
#             update_modified=False
#         )

#         # Update Paid Amount
#         doc.db_set(
#             "paid_amount",
#             original_paid_amount - discount,
#             update_modified=False
#         )

#         # Update Base Paid Amount
#         doc.db_set(
#             "base_paid_amount",
#             original_base_paid_amount - discount,
#             update_modified=False
#         )
def get_discount_upto_date(pi):
    """Supplier buffer days > Supplier invoice due date days > old PI fallback."""
    supplier = frappe.db.get_value(
        "Supplier",
        pi.supplier,
        [
            "custom_buffer_allowed_time",
            "custom_invoice_due_date_days",
            "custom_invoice_due_date_based_on",
        ],
        as_dict=True,
    ) or {}

    days = cint(supplier.get("custom_buffer_allowed_time")) or cint(
        supplier.get("custom_invoice_due_date_days")
    )

    if days:
        if supplier.get("custom_invoice_due_date_based_on") == "Posting Date":
            base_date = pi.posting_date
        else:
            base_date = pi.bill_date or pi.posting_date
        return add_days(getdate(base_date), days)

    # Old fallback when supplier has neither buffer nor due days
    return pi.custom_buffer_due_date or pi.due_date


def apply_early_payment_discount(doc, method):
    if doc.party_type != "Supplier":
        return

    # Original values captured once, before the loop
    original_invoice_total = doc.total_allocated_amount or 0
    original_paid_amount = doc.paid_amount or 0
    original_base_paid_amount = doc.base_paid_amount or 0

    total_discount = 0

    for ref in doc.references:
        if ref.reference_doctype != "Purchase Invoice":
            continue

        pi = frappe.get_doc("Purchase Invoice", ref.reference_name)

        # Decide last eligible discount date
        # Decide last eligible discount date (buffer > due days > old fallback)
        discount_upto_date = get_discount_upto_date(pi)

        if not discount_upto_date or getdate(doc.posting_date) > getdate(discount_upto_date):
            continue

        supplier = frappe.db.get_value(
            "Supplier",
            pi.supplier,
            ["custom_allow_cash_discount_", "custom_applied_on"],
            as_dict=True
        )

        if not supplier or not supplier.custom_allow_cash_discount_:
            continue

        discount_percent = supplier.custom_allow_cash_discount_

        # Decide discount base
        if supplier.custom_applied_on == "Taxable Amount":
            invoice_base = pi.net_total
        elif supplier.custom_applied_on == "Grand Total":
            invoice_base = pi.grand_total
        else:
            continue

        # Maximum discount allowed
        max_discount = invoice_base * discount_percent / 100

        already_used = pi.custom_cash_discount_applied or 0
        remaining = max_discount - already_used

        if remaining <= 0:
            continue

        # Discount on current payment
        discount_on_payment = (ref.allocated_amount or 0) * discount_percent / 100
        discount = min(discount_on_payment, remaining)

        if discount <= 0:
            continue

        # Update PI
        pi.db_set(
            "custom_cash_discount_applied",
            already_used + discount,
            update_modified=False
        )

        # Create Discount Journal Entry (one per PI)
        create_discount_debit_note(pi, discount, pi.company, doc)

        total_discount += discount

    if total_discount <= 0:
        return

    # Set Payment Entry fields once, with the cumulative discount
    doc.db_set("custom_invoice_total", original_invoice_total, update_modified=False)
    doc.db_set("custom_discount_amount", total_discount, update_modified=False)
    doc.db_set("total_allocated_amount", original_invoice_total - total_discount, update_modified=False)
    doc.db_set("paid_amount", original_paid_amount - total_discount, update_modified=False)
    doc.db_set("base_paid_amount", original_base_paid_amount - total_discount, update_modified=False)

def set_invoice_total(doc, method=None):
    if not doc.custom_invoice_total:
        doc.custom_invoice_total = doc.total_allocated_amount

def create_discount_debit_note(pi, discount_amount, company, payment_entry):
    frappe.msgprint(f"Payment Entry: {payment_entry.name}")

    template_name = frappe.db.get_value(
        "Journal Entry Template",
        {
            "voucher_type": "Debit Note",
            "company": company
        },
        "name"
    )

    if not template_name:
        frappe.throw("No Journal Entry Template found with Voucher Type = Debit Note")

    template = frappe.get_doc("Journal Entry Template", template_name)

    je = frappe.new_doc("Journal Entry")
    je.custom_payment_entry = payment_entry.name
    je.voucher_type = "Debit Note"
    je.posting_date = today()

    supplier_line_found = False

    for row in template.accounts:
        acc = {
            "account": row.account
        }

        if row.account == pi.credit_to:
            supplier_line_found = True
            acc.update({
                "debit_in_account_currency": discount_amount,
                "party_type": "Supplier",
                "party": pi.supplier,
                "reference_type": "Purchase Invoice",
                "reference_name": pi.name
            })

        else:
            acc.update({
                "credit_in_account_currency": discount_amount
            })

        je.append("accounts", acc)

    if not supplier_line_found:
        frappe.throw(
            f"Debit Note template must contain supplier payable account: {pi.credit_to}"
        )

    je.insert()
    je.submit()


    return je.name


# by mayuri
# def validate_duplicate_cheque_no(doc, method=None):
#     """
#     Validation to prevent duplicate Cheque/Reference No for 'Pay' type Payment Entries.
#     Checks against Draft (0) and Submitted (1) documents.
#     """
#     if doc.payment_type == "Pay" and doc.reference_no:
#         duplicate = frappe.db.get_value("Payment Entry", {
#             "reference_no": doc.reference_no,
#             "payment_type": "Pay",
#             "company": doc.company,
#             "name": ["!=", doc.name],
#             "docstatus": ["<", 2]  # 0 = Draft, 1 = Submitted
#         }, "name")

#         if duplicate:
#             msg = _("The Cheque/Reference No {0} is already used in Payment Entry {1}. "
#                     "Duplicate entries are not allowed for 'Pay' type unless the existing entry is cancelled.")
#             frappe.throw(msg.format(frappe.bold(doc.reference_no), frappe.bold(duplicate)))

import frappe
from frappe import _
from frappe.utils import cstr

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
            "paid_from": doc.paid_from,   # ✅ same bank account only
            "name": ["!=", doc.name],
            "docstatus": ["<", 2]
        }

        duplicate = frappe.db.get_value(
            "Payment Entry",
            duplicate_filters,
            "name"
        )

        if duplicate:
            frappe.throw(_(
                "Cheque/Reference No {0} is already used in Payment Entry {1} "
                "for the same Bank Account. Duplicate cheque no is not allowed "
                "within the same bank account unless the existing entry is cancelled."
            ).format(
                frappe.bold(doc.reference_no),
                frappe.bold(duplicate)
            ))
            
            
from erpnext.accounts.doctype.payment_entry.payment_entry import PaymentEntry


class CustomPaymentEntry(PaymentEntry):

    def validate(self):
        super().validate()

        # -----------------------------------------
        # YOUR EXISTING CUSTOM VALIDATION CODE
        # -----------------------------------------

        # jo bhi aapka existing code hai,
        # wo yahin rahega


    def validate_transaction_reference(self):
        # RTGS + specific ICICI account
        # Reference No and Reference Date not mandatory

        if (
            self.mode_of_payment == "RTGS"
            and self.paid_from == "ICICI BANK RTGS (TZULPL) - TZUPL"
        ):
            return

        # Other cases -> ERPNext core validation
        super().validate_transaction_reference()