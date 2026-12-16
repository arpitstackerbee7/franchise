import frappe
#from frappe.utils import flt, cint
from frappe.utils import flt, cstr, cint

# @frappe.whitelist()
# def calculate_sis_values(customer, rate):
#     # ---------------- BASIC CHECK ----------------
#     if not customer or not rate:
#         return None

#     user_type = frappe.db.get_value(
#         "User", frappe.session.user, "user_type"
#     )
#     if user_type == "Website User":
#         return None

#     # ---------------- CUSTOMER → COMPANY ----------------
#     company = frappe.db.get_value(
#         "Customer", customer, "represents_company"
#     )
#     if not company:
#         return None

#     # ---------------- SIS CONFIG ----------------
#     c = frappe.get_value(
#         "SIS Configuration",
#         {"company": company},
#         [
#             "output_gst_min_net_rate",
#             "output_gst_max_net_rate",
#             "fresh_margin",
#         ],
#         as_dict=True,
#     )

#     if not c:
#         return None

#     rate = flt(rate)

#     # ---------------- OUTPUT GST SLAB ----------------
#     if rate <= flt(c.output_gst_min_net_rate):
#         gst_percent = 5
#     elif rate >= flt(c.output_gst_max_net_rate):
#         gst_percent = 18
#     else:
#         gst_percent = 12

#     # ---------------- GST INCLUSIVE SPLIT ----------------
#     net_sale_value = flt((rate * 100) / (100 + gst_percent), 2)
#     gst_value = flt(rate - net_sale_value, 2)

#     # ---------------- MARGIN (ON MRP) ----------------
#     margin_percent = flt(c.fresh_margin)
#     margin_amount = flt((rate * margin_percent) / 100, 2)

#     # ---------------- FINAL TAXABLE VALUE ----------------
#     taxable_value = flt(net_sale_value - margin_amount, 2)

#     return {
#         "gst_percent": gst_percent,
#         "output_gst_value": gst_value,
#         "margin_percent": margin_percent,
#         "margin_amount": margin_amount,
#         "net_sale_value": net_sale_value,
#         "taxable_value": taxable_value,
#     }


# def apply_sis_pricing(doc, method=None):

#     # if doc.is_return:
#     #     return
    
#     if not doc.customer or not doc.items:
#         return

#     # ❌ Product Bundle case skip
#     if doc.get("packed_items"):
#         return

#     for item in doc.items:

#         # Already calculated → skip
#         if item.custom_sis_calculated:
#             continue

#         # Rate must exist
#         if not item.rate or item.rate <= 0:
#             continue

#         # Product bundle line skip
#         if item.custom_product_bundle:
#             continue

#         d = calculate_sis_values(doc.customer, item.rate)
#         if not d:
#             continue

#         # -------- DISPLAY FIELDS --------
#         item.custom_output_gst_ = d["gst_percent"]
#         item.custom_output_gst_value = d["output_gst_value"]
#         item.custom_net_sale_value = d["net_sale_value"]
#         item.custom_margins_ = d["margin_percent"]
#         item.custom_margin_amount = d["margin_amount"]
#         item.custom_total_invoice_amount = d["taxable_value"]

#         # -------- FINAL RATE --------
#         item.rate = d["taxable_value"]

#         # -------- TAX TEMPLATE --------
#         item.item_tax_template = get_item_tax_template(
#             d["gst_percent"]
#         )

#         item.custom_sis_calculated = 1

#     doc.calculate_taxes_and_totals()


# def get_item_tax_template(gst_percent):
#     if gst_percent == 5:
#         return "GST 5%"
#     elif gst_percent == 18:
#         return "GST 18%"
#     elif gst_percent == 12:
#         return "GST 12%"
#     else:
#         return "GST 0%"


import frappe

from frappe.utils import flt, cstr


@frappe.whitelist()
def calculate_sis_values(customer, rate):

    # ==================================================
    # BASIC CHECK
    # ==================================================

    if not customer or not rate:
        return None

    if frappe.session.user == "Guest":
        return None

    user_type = frappe.db.get_value(
        "User",
        frappe.session.user,
        "user_type"
    )

    if user_type == "Website User":
        return None

    # ==================================================
    # CUSTOMER → COMPANY
    # ==================================================

    company = frappe.db.get_value(
        "Customer",
        customer,
        "represents_company"
    )

    if not company:
        return None

    # ==================================================
    # SIS CONFIG
    # ==================================================

    c = frappe.db.get_value(
        "SIS Configuration",
        {"company": company},
        [
            "output_gst_min_net_rate",
            "output_gst_max_net_rate",
            "fresh_margin",
        ],
        as_dict=True,
    )

    if not c:
        return None

    # ALWAYS POSITIVE FOR CALCULATION

    rate = abs(flt(rate))

    # ==================================================
    # GST SLAB
    # ==================================================

    if rate <= flt(c.output_gst_min_net_rate):

        gst_percent = 5

    elif rate >= flt(c.output_gst_max_net_rate):

        gst_percent = 18

    else:

        gst_percent = 12

    # ==================================================
    # GST SPLIT
    # ==================================================

    net_sale_value = flt(
        (rate * 100) / (100 + gst_percent),
        2
    )

    gst_value = flt(
        rate - net_sale_value,
        2
    )

    # ==================================================
    # MARGIN
    # ==================================================

    margin_percent = flt(c.fresh_margin)

    margin_amount = flt(
        (rate * margin_percent) / 100,
        2
    )

    # ==================================================
    # FINAL TAXABLE
    # ==================================================

    taxable_value = flt(
        net_sale_value - margin_amount,
        2
    )

    return {
        "gst_percent": gst_percent,
        "output_gst_value": gst_value,
        "margin_percent": margin_percent,
        "margin_amount": margin_amount,
        "net_sale_value": net_sale_value,
        "taxable_value": taxable_value,
    }


def apply_sis_pricing(doc, method=None):

    # Consolidated POS invoices are already priced; skip (also avoids set_missing_values wiping payments)
    if doc.flags.get("is_consolidated"):
        return
    if is_consolidated(doc):
        return   

    if not doc.customer:
        return

    if not doc.items:
        return

    # ==================================================
    # PRODUCT BUNDLE SKIP
    # ==================================================

    if doc.get("packed_items"):
        return

    for item in doc.items:

        if not item.item_code:
            continue

        if abs(flt(item.rate)) <= 0:
            continue

        if item.get("custom_product_bundle"):
            continue


        # ==========================================
        # SKIP IF MARGIN ALREADY APPLIED ON DELIVERY NOTE
        # ==========================================

        if item.dn_detail:
            margin_done = frappe.db.get_value(
                "Delivery Note Item",
                item.dn_detail,
                "custom_sis_calculated"
            )

            if margin_done:
                continue
        # ==================================================
        # RUN ONLY FIRST TIME
        # RUN AGAIN ONLY IF SERIAL NO CHANGED
        # ==================================================

        current_serial = cstr(
            item.serial_no
        ).strip()

        old_serial = cstr(
            item.get("custom_last_serial_no")
        ).strip()

        if (
            item.get("custom_sis_done_calculated")
            and current_serial == old_serial
        ):
            continue

        # SAVE CURRENT SERIAL

        item.custom_last_serial_no = current_serial

        # ==================================================
        # ORIGINAL RATE
        # ==================================================

        original_rate = abs(
            flt(item.price_list_rate or item.rate)
        )

        d = calculate_sis_values(
            doc.customer,
            original_rate
        )

        if not d:
            continue

        # ==================================================
        # DISPLAY FIELDS
        # ==================================================

        item.custom_output_gst_ = d["gst_percent"]

        item.custom_output_gst_value = d["output_gst_value"]

        item.custom_net_sale_value = d["net_sale_value"]

        item.custom_margins_ = d["margin_percent"]

        item.custom_margin_amount = d["margin_amount"]

        item.custom_total_invoice_amount = d["taxable_value"]

        # ==================================================
        # FINAL RATE
        # ==================================================

        final_rate = d["taxable_value"]

        # RETURN INVOICE
        # ONLY RATE NEGATIVE
        # DO NOT TOUCH DISCOUNT FIELDS
        # ERPNext handles remaining calculation

        if doc.get("is_return"):

            item.rate = final_rate

        else:

            item.rate = final_rate

        # ==================================================
        # IMPORTANT
        # ==================================================

        item.discount_percentage = 0
        item.discount_amount = 0

        # ==================================================
        # AMOUNT
        # ==================================================

        item.amount = flt(
            item.qty * item.rate,
            item.precision("amount")
        )

        # ==================================================
        # TAX TEMPLATE
        # ==================================================

        template = get_item_tax_template(
            d["gst_percent"]
        )

        if template:
            item.item_tax_template = template

        # ==================================================
        # FLAGS
        # ==================================================

        item.custom_sis_calculated = 1

        item.custom_sis_done_calculated = 1

    # ==================================================
    # IMPORTANT FOR V15
    # ==================================================

    doc.flags.ignore_validate_update_after_submit = True

    doc.set_missing_values()

    doc.calculate_taxes_and_totals()


def get_item_tax_template(gst_percent):

    gst_percent = flt(gst_percent)

    template_map = {
        5: "GST 5%",
        12: "GST 12%",
        18: "GST 18%"
    }

    template = template_map.get(gst_percent)

    if not template:
        return ""

    if frappe.db.exists(
        "Item Tax Template",
        template
    ):
        return template

    frappe.log_error(
        f"Missing Item Tax Template: {template}",
        "SIS TAX TEMPLATE ERROR"
    )

    return ""



def update_packed_items_serial_no(doc, method):
    for item in doc.items:
        product_bundle = frappe.get_value("Product Bundle", {"new_item_code": item.item_code}, "name")
        
        if product_bundle:
            product_bundle_items = frappe.get_all(
                "Product Bundle Item",
                filters={"parent": product_bundle},
                fields=["item_code", "custom_serial_no"],
                order_by="idx asc"  # Ensure the order is maintained
            )

            # Assign serial numbers row by row
            for packed_item, bundle_item in zip(doc.packed_items, product_bundle_items):
                packed_item.serial_no = bundle_item["custom_serial_no"]

frappe.whitelist()(update_packed_items_serial_no)

def validate_item_from_so(doc, method=None):

    # 🔹 Skip if no row is linked to Sales Order
    if not any(row.sales_order for row in doc.items):
        return

    for row in doc.items:

        # 🔴 SO Item mandatory
        if not row.so_detail:
            frappe.throw(
                f"Row {row.idx}: Item <b>{row.item_code}</b> is not linked to Sales Order"
            )

        # 🔹 Get Sales Order Item Qty
        so_item = frappe.db.get_value(
            "Sales Order Item",
            row.so_detail,
            "qty"
        )

        if not so_item:
            frappe.throw(f"Row {row.idx}: Invalid Sales Order Item reference")

        so_qty = flt(so_item)

        # 🔹 Get TOTAL invoiced qty (Draft + Submitted, excluding current doc)
        invoiced_qty = frappe.db.sql("""
            SELECT COALESCE(SUM(sii.qty), 0)
            FROM `tabSales Invoice Item` sii
            JOIN `tabSales Invoice` si ON si.name = sii.parent
            WHERE
                sii.so_detail = %s
                AND si.name != %s
                AND si.docstatus IN (1)
        """, (row.so_detail, doc.name))[0][0]

        invoiced_qty = flt(invoiced_qty)

        remaining_qty = so_qty - invoiced_qty

        # 🔴 Validation
        if flt(row.qty) > remaining_qty:
            frappe.throw(
                f"Row {row.idx}: Entered Qty <b>{row.qty}</b> exceeds "
                f"remaining Sales Order Qty <b>{remaining_qty}</b>"
            )


#arpit


import frappe

# =========================================================
# ITEM TAX TEMPLATE
# =========================================================
def get_item_tax_template1(company, price_list_rate):
    if not company or not price_list_rate:
        return None

    company_abbr = frappe.get_value("Company", company, "abbr")
    if not company_abbr:
        return None

    if price_list_rate <= 2500:
        template = f"GST 5% - {company_abbr}"
    else:
        template = f"GST 18% - {company_abbr}"

    return template if frappe.db.exists("Item Tax Template", template) else None


# =========================================================
# PURCHASE TAX TEMPLATE – STATE BASED (🔥 CORE LOGIC)
# =========================================================
def get_purchase_tax_template(company, supplier):

    company_address = frappe.db.get_value(
        "Dynamic Link",
        {"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
        "parent"
    )

    supplier_address = frappe.db.get_value(
        "Dynamic Link",
        {"link_doctype": "Supplier", "link_name": supplier, "parenttype": "Address"},
        "parent"
    )

    if not company_address or not supplier_address:
        frappe.throw("Company or Supplier Address missing")

    company_state = frappe.get_value("Address", company_address, "state")
    supplier_state = frappe.get_value("Address", supplier_address, "state")

    if not company_state or not supplier_state:
        frappe.throw("Company or Supplier State missing")

    company_abbr = frappe.get_value("Company", company, "abbr")
    if not company_abbr:
        frappe.throw("Company abbreviation missing")

    # 🔥 PURE STATE BASED DECISION
    if company_state == supplier_state:
        template = f"Input GST In-state - {company_abbr}"
    else:
        template = f"Input GST Out-state - {company_abbr}"

    if not frappe.db.exists("Purchase Taxes and Charges Template", template):
        frappe.throw(f"Purchase GST Template missing: {template}")

    return template


# =========================================================
# MAIN – INTER COMPANY PURCHASE RECEIPT
# =========================================================

import frappe
from frappe import _

@frappe.whitelist()
def create_inter_company_purchase_receipt(sales_invoice):

    # =====================================================
    # 🚫 DUPLICATE GRN CHECK
    # =====================================================
    existing_pr = frappe.get_value(
        "Purchase Receipt",
        {
            "custom_source_sales_invoice": sales_invoice,
            "docstatus": ["!=", 2]  # ignore cancelled PR
        },
        "name"
    )

    if existing_pr:
        frappe.throw(
            _("Inter Company GRN already created against this Sales Invoice: {0}")
            .format(existing_pr)
        )

    # =====================================================
    # SALES INVOICE
    # =====================================================
    si = frappe.get_doc("Sales Invoice", sales_invoice)

    # =====================================================
    # INTERNAL SUPPLIER
    # =====================================================
    supplier = frappe.get_value(
        "Supplier",
        {"represents_company": si.company},
        "name"
    )
    if not supplier:
        frappe.throw(_("Internal Supplier not found"))

    # =====================================================
    # CREATE PURCHASE RECEIPT
    # =====================================================
    pr = frappe.new_doc("Purchase Receipt")
    pr.company = si.represents_company
    pr.supplier = supplier

    # 🔥 IGNORE SUPPLIER TAX CATEGORY
    pr.tax_category = None

    pr.custom_source_sales_invoice = si.name
    pr.posting_date = si.posting_date
    pr.set_posting_time = 1
    pr.posting_time = si.posting_time

    # =====================================================
    # COMPANY ADDRESS
    # =====================================================
    company_address = frappe.db.get_value(
        "Dynamic Link",
        {
            "link_doctype": "Company",
            "link_name": pr.company,
            "parenttype": "Address"
        },
        "parent"
    )
    pr.company_address = company_address
    pr.company_gstin = frappe.get_value("Address", company_address, "gstin")

    # =====================================================
    # SUPPLIER ADDRESS
    # =====================================================
    supplier_address = frappe.db.get_value(
        "Dynamic Link",
        {
            "link_doctype": "Supplier",
            "link_name": supplier,
            "parenttype": "Address"
        },
        "parent"
    )
    pr.supplier_address = supplier_address

    # =====================================================
    # WAREHOUSE
    # =====================================================
    # warehouse = frappe.get_value(
    #     "Warehouse",
    #     {
    #         "company": pr.company,
    #         "is_group": 0
    #     },
    #     "name"
    # )


    # if not warehouse:
    #     frappe.throw(_("No warehouse found for company {0}").format(pr.company))

    # =====================================================
# WAREHOUSE (FROM SIS CONFIGURATION)
# =====================================================

    warehouse = frappe.get_value(
        "SIS Configuration",
        {"name": pr.company},
        "warehouse"
    )

    if not warehouse:
        frappe.throw(
            _("Default Warehouse not set in SIS Configuration for company {0}")
            .format(pr.company)
        )

    # ✅ SET IN PARENT FIELD ALSO
    pr.set_warehouse = warehouse
    # =====================================================
    # ITEMS (COPY SERIAL NO ALSO)
    # =====================================================
    for item in si.items:
        rate = item.net_rate or item.rate

        pr_item = {
            "item_code": item.item_code,
            "item_name": item.item_name,
            "qty": item.qty,
            "uom": item.uom,
            "rate": rate,
            "price_list_rate": item.price_list_rate,
            "warehouse": warehouse
        }

        # 🔥 COPY SERIAL NUMBERS FROM SALES INVOICE
        if item.serial_no:
            pr_item["serial_no"] = item.serial_no

        pr.append("items", pr_item)

    # =====================================================
    # FIRST SAVE
    # =====================================================
    pr.run_method("set_missing_values")
    pr.save(ignore_permissions=True)

    # =====================================================
    # ITEM TAX TEMPLATE (ROW WISE)
    # =====================================================
    for row in pr.items:
        item_tax_template = get_item_tax_template1(
            pr.company,
            row.rate
        )
        row.item_tax_template = item_tax_template

    # =====================================================
    # PURCHASE GST TEMPLATE
    # =====================================================
    purchase_tax_template = get_purchase_tax_template(
        pr.company,
        supplier
    )

    if not purchase_tax_template:
        frappe.throw(_("Purchase GST Tax Template not found"))

    # 🔥 FORCE APPLY – IGNORE ERPNext AUTO LOGIC
    pr.taxes = []
    pr.taxes_and_charges = purchase_tax_template
    pr.tax_category = None

    # =====================================================
    # FINAL CALCULATION
    # =====================================================
    pr.run_method("calculate_taxes_and_totals")
    pr.save(ignore_permissions=True)

    # =====================================================
    # ✅ UPDATE SALES INVOICE FLAG
    # =====================================================
    frappe.db.set_value(
        "Sales Invoice",
        si.name,
        "custom_is_draft_grn",
        1
    )
    frappe.db.commit()
    return pr.name

# @frappe.whitelist()
# def create_inter_company_purchase_receipt(sales_invoice):

#     si = frappe.get_doc("Sales Invoice", sales_invoice)

#     # -------------------------------------------------
#     # Internal Supplier
#     # -------------------------------------------------
#     supplier = frappe.get_value(
#         "Supplier",
#         {"represents_company": si.company},
#         "name"
#     )
#     if not supplier:
#         frappe.throw("Internal Supplier not found")

#     # -------------------------------------------------
#     # Purchase Receipt
#     # -------------------------------------------------
#     pr = frappe.new_doc("Purchase Receipt")
#     pr.company = si.represents_company
#     pr.supplier = supplier
#     pr.custom_source_sales_invoice = si.name
#     pr.posting_date = si.posting_date
#     pr.set_posting_time = 1
#     pr.posting_time = si.posting_time

#     # -------------------------------------------------
#     # Company Address + GSTIN
#     # -------------------------------------------------
#     company_address = frappe.db.get_value(
#         "Dynamic Link",
#         {
#             "link_doctype": "Company",
#             "link_name": pr.company,
#             "parenttype": "Address"
#         },
#         "parent"
#     )
#     pr.company_address = company_address
#     pr.company_gstin = frappe.get_value("Address", company_address, "gstin")

#     # -------------------------------------------------
#     # Supplier Address + GSTIN (MOST IMPORTANT)
#     # -------------------------------------------------
#     supplier_address = frappe.db.get_value(
#         "Dynamic Link",
#         {
#             "link_doctype": "Supplier",
#             "link_name": supplier,
#             "parenttype": "Address"
#         },
#         "parent"
#     )
#     pr.supplier_address = supplier_address
#     pr.supplier_gstin = frappe.get_value("Address", supplier_address, "gstin")

#     # -------------------------------------------------
#     # Tax Category
#     # -------------------------------------------------
#     pr.tax_category = "GST"

#     # -------------------------------------------------
#     # Warehouse
#     # -------------------------------------------------
#     warehouse = frappe.get_value(
#         "Warehouse",
#         {"company": pr.company, "is_group": 0},
#         "name"
#     )

#     # -------------------------------------------------
#     # Items
#     # -------------------------------------------------
#     for si_item in si.items:
#         pr.append("items", {
#             "item_code": si_item.item_code,
#             "qty": si_item.qty,
#             "uom": si_item.uom,
#             "rate": flt(si_item.net_rate or si_item.rate),
#             "warehouse": warehouse
#         })

#     # -------------------------------------------------
#     # 🔥 LET ERP DO EVERYTHING
#     # -------------------------------------------------
#     pr.run_method("set_missing_values")
#     pr.run_method("calculate_taxes_and_totals")

#     pr.save(ignore_permissions=True)
#     frappe.db.commit()

#     return pr.name

# for si_item in si.items:
    #     create_standard_buying_item_price(
    #         item_code=si_item.item_code,
    #         source_price_list=si.selling_price_list
    #     )

@frappe.whitelist()
def create_standard_buying_item_price(item_code, source_price_list):
    """
    Create OR Update Standard Buying Item Price
    using rate from given source price list
    """

    # ----------------------------------
    # Get Standard Buying Price List
    # ----------------------------------
    target_price_list = frappe.db.get_value(
        "Buying Settings", None, "buying_price_list"
    )

    if not target_price_list:
        frappe.throw("Standard Buying Price List not configured")

    # ----------------------------------
    # Fetch source Item Price
    # ----------------------------------
    source_ip = frappe.get_all(
        "Item Price",
        filters={
            "item_code": item_code,
            "price_list": source_price_list
        },
        fields=[
            "price_list_rate",
            "currency",
            "uom",
            "valid_from",
            "valid_upto"
        ],
        order_by="modified desc",
        limit=1
    )

    if not source_ip:
        frappe.throw(
            f"Item Price not found in <b>{source_price_list}</b>"
        )

    source_ip = source_ip[0]

    # ----------------------------------
    # Check existing Standard Buying
    # ----------------------------------
    existing_ip = frappe.get_all(
        "Item Price",
        filters={
            "item_code": item_code,
            "price_list": target_price_list,
            "buying": 1,
            "currency": source_ip.currency,
            "uom": source_ip.uom
        },
        fields=["name"],
        limit=1
    )

    # ----------------------------------
    # UPDATE if exists
    # ----------------------------------
    if existing_ip:
        ip = frappe.get_doc("Item Price", existing_ip[0].name)

        ip.price_list_rate = source_ip.price_list_rate
        ip.valid_from = source_ip.valid_from
        ip.valid_upto = source_ip.valid_upto

        ip.save(ignore_permissions=True)

        frappe.msgprint(
            f"Standard Buying Item Price <b>updated</b> for {item_code}",
            alert=True
        )

        return ip.name

    # ----------------------------------
    # CREATE if not exists
    # ----------------------------------
    ip = frappe.new_doc("Item Price")
    ip.item_code = item_code
    ip.price_list = target_price_list
    ip.price_list_rate = source_ip.price_list_rate
    ip.currency = source_ip.currency
    ip.uom = source_ip.uom
    ip.valid_from = source_ip.valid_from
    ip.valid_upto = source_ip.valid_upto

    ip.buying = 1
    ip.selling = 0

    ip.insert(ignore_permissions=True)

    frappe.msgprint(
        f"Standard Buying Item Price <b>created</b> for {item_code}",
        alert=True
    )

    return ip.name



#end

# import frappe
# from frappe.utils import getdate, today

# def validate_overdue_invoice(doc, method):
#     # Only for new Sales Invoice
#     if doc.is_new() and doc.customer:
#         overdue_invoice = frappe.db.exists(
#             "Sales Invoice",
#             {
#                 "customer": doc.customer,
#                 "status": "Overdue",
#                 "due_date": ("<", getdate(today())),
#                 "docstatus": 1
#             }
#         )

#         if overdue_invoice:
#             frappe.throw(
#                 title="Overdue Invoice Exists",
#                 msg="Please clear your previous overdue invoice before creating a new Sales Invoice."
#             )

# import frappe
# from frappe.utils import getdate, today, flt

# def validate_overdue_invoice(doc, method):
#     if not doc.customer or doc.docstatus != 0:
#         return

#     credit_days = frappe.db.get_value(
#         "Customer",
#         doc.customer,
#         "custom_credit_days"
#     ) or 0

#     if not credit_days:
#         return

#     invoices = frappe.db.sql("""
#         SELECT
#             name,
#             due_date,
#             status,
#             grand_total,
#             paid_amount
#         FROM `tabSales Invoice`
#         WHERE customer = %s
#           AND docstatus = 1
#           AND status = 'Overdue'
#     """, doc.customer, as_dict=True)

#     for inv in invoices:
#         if not inv.due_date:
#             continue

#         outstanding = flt(inv.grand_total) - flt(inv.paid_amount)
#         if outstanding <= 0:
#             continue

#         overdue_days = (getdate(today()) - getdate(inv.due_date)).days

#         # 🧠 SAFETY: negative / zero overdue ignore
#         if overdue_days <= 0:
#             continue

#         # 🔴 ONLY real violation
#         if overdue_days > credit_days:
#             frappe.throw(
#                 title="Credit Days Exceeded",
#                 msg=(
#                     "Please clear your previous overdue invoice before creating a new Sales Invoice."
#                     f"<br><br><b>Invoice:</b> {inv.name}"
#                     f"<br><b>Overdue Days:</b> {overdue_days}"
#                     f"<br><b>Allowed Credit Days:</b> {credit_days}"
#                 )
#             )
# import frappe
# from frappe.utils import getdate, today, flt

# def validate_overdue_invoice(doc, method):
#     if not doc.customer or doc.docstatus != 0:
#         return

#     today_date = getdate(today())

#     # =========================================================
#     # CUSTOMER SETTINGS
#     # =========================================================
#     credit_days = frappe.db.get_value(
#         "Customer",
#         doc.customer,
#         "custom_credit_days"
#     ) or 0

#     credit_limit = frappe.db.get_value(
#         "Customer Credit Limit",
#         {
#             "parent": doc.customer,
#             "company": doc.company
#         },
#         "credit_limit"
#     ) or 0

#     # =========================================================
#     # FETCH OVERDUE SALES INVOICES
#     # =========================================================
#     invoices = frappe.db.sql("""
#         SELECT
#             name,
#             due_date,
#             grand_total,
#             paid_amount
#         FROM `tabSales Invoice`
#         WHERE customer = %s
#           AND docstatus = 1
#           AND status = 'Overdue'
#     """, doc.customer, as_dict=True)

#     total_overdue_outstanding = 0
#     credit_days_failed = False

#     for inv in invoices:
#         outstanding = flt(inv.grand_total) - flt(inv.paid_amount)

#         if outstanding <= 0:
#             continue

#         # SUM of all overdue outstanding
#         total_overdue_outstanding += outstanding

#         # -------------------------------
#         # CREDIT DAYS CHECK
#         # -------------------------------
#         if credit_days and inv.due_date:
#             overdue_days = (today_date - getdate(inv.due_date)).days
#             if overdue_days > credit_days:
#                 credit_days_failed = True

#     # =========================================================
#     # CREDIT LIMIT CHECK (SUM + NEW INVOICE)
#     # =========================================================
#     credit_limit_failed = False
#     if credit_limit > 0:
#         total_after_new_invoice = (
#             total_overdue_outstanding + flt(doc.grand_total)
#         )
#         if total_after_new_invoice > flt(credit_limit):
#             credit_limit_failed = True

#     # =========================================================
#     # FINAL OR CONDITION
#     # =========================================================
#     if credit_days_failed or credit_limit_failed:
#         frappe.throw(
#             title="Credit Validation Failed",
#             msg="Please clear your previous overdue invoice before creating a new Sales Invoice."
#         )




import frappe
from frappe.utils import getdate, today, flt

# def validate_overdue_invoice(doc, method):
#     if doc.is_return:
#         return
#     if not doc.customer or doc.docstatus != 0:
#         return

#     today_date = getdate(today())

#     # =========================================================
#     # CUSTOMER SETTINGS
#     # =========================================================
#     credit_days = frappe.db.get_value(
#         "Customer",
#         doc.customer,
#         "custom_credit_days"
#     ) or 0

#     credit_limit = frappe.db.get_value(
#         "Customer Credit Limit",
#         {
#             "parent": doc.customer,
#             "company": doc.company
#         },
#         "credit_limit"
#     ) or 0

#     # =========================================================
#     # FETCH OVERDUE SALES INVOICES
#     # =========================================================
#     invoices = frappe.db.sql("""
#         SELECT
#             name,
#             due_date,
#             grand_total,
#             paid_amount
#         FROM `tabSales Invoice`
#         WHERE customer = %s
#           AND docstatus = 1
#           AND status = 'Overdue'
#     """, doc.customer, as_dict=True)

#     total_overdue_outstanding = 0
#     credit_days_failed = False
#     max_overdue_days = 0

#     for inv in invoices:
#         outstanding = flt(inv.grand_total) - flt(inv.paid_amount)

#         if outstanding <= 0:
#             continue

#         total_overdue_outstanding += outstanding

#         if credit_days and inv.due_date:
#             overdue_days = (today_date - getdate(inv.due_date)).days
#             max_overdue_days = max(max_overdue_days, overdue_days)

#             if overdue_days > credit_days:
#                 credit_days_failed = True

#     # =========================================================
#     # CREDIT LIMIT CHECK
#     # =========================================================
#     credit_limit_failed = False
#     total_after_new_invoice = total_overdue_outstanding + flt(doc.grand_total)

#     if credit_limit > 0 and total_after_new_invoice > flt(credit_limit):
#         credit_limit_failed = True

#     # =========================================================
#     # BUILD ERROR MESSAGE
#     # =========================================================
#     messages = []

#     if credit_days_failed:
#         messages.append(
#             f"Credit Days Exceeded: Maximum allowed is {credit_days} days, "
#             f"but customer has overdue of {max_overdue_days} days."
#         )

#     if credit_limit_failed:
#         messages.append(
#             f"Credit Limit Exceeded: Credit Limit is ₹{flt(credit_limit):,.2f}, "
#             f"but total outstanding including this invoice will be "
#             f"₹{total_after_new_invoice:,.2f}."
#         )

#     # =========================================================
#     # FINAL THROW
#     # =========================================================
#     if messages:
#         frappe.throw(
#             title="Credit Validation Failed",
#             msg="<br>".join(messages)
#         )
def validate_overdue_invoice(doc, method):

    if doc.flags.get("is_consolidated"):
        return
    if is_consolidated(doc):
        return

    # 🔥 ERPNext bypass
    if doc.flags.get("ignore_credit_limit"):
        return

    # 🔥 Role based bypass
    if "Credit Controller" in frappe.get_roles(frappe.session.user):
        return
    
    # 🔥 Disable ERPNext default validation (IMPORTANT)
    doc.ignore_credit_limit = True
    doc.flags.ignore_credit_limit = True
    doc.flags.ignore_credit_limit_check = True

    # Skip conditions
    if doc.is_return or not doc.customer:
        return

    today_date = getdate(today())

    # ===============================
    # CUSTOMER SETTINGS
    # ===============================
    credit_days = frappe.db.get_value(
        "Customer", doc.customer, "custom_credit_days"
    ) or 0

    credit_limit = frappe.db.get_value(
        "Customer Credit Limit",
        {"parent": doc.customer, "company": doc.company},
        "credit_limit"
    ) or 0

    # ===============================
    # OUTSTANDING (GL BASED - CORRECT)
    # ===============================
    outstanding = frappe.db.sql("""
        SELECT COALESCE(SUM(debit - credit), 0)
        FROM `tabGL Entry`
        WHERE party_type = 'Customer'
        AND party = %s
        AND company = %s
        AND is_cancelled = 0
        AND posting_date <= %s
        AND account IN (
            SELECT name FROM `tabAccount`
            WHERE account_type = 'Receivable'
            AND company = %s
        )
    """, (doc.customer, doc.company, doc.posting_date, doc.company))[0][0]

    # ===============================
    # CREDIT DAYS CHECK
    # ===============================
    invoices = frappe.db.sql("""
        SELECT due_date
        FROM `tabSales Invoice`
        WHERE customer = %s
        AND docstatus = 1
        AND outstanding_amount > 0
    """, doc.customer, as_dict=True)

    credit_days_failed = False
    max_overdue_days = 0

    for inv in invoices:
        if inv.due_date:
            overdue_days = (today_date - getdate(inv.due_date)).days

            if overdue_days > 0:
                max_overdue_days = max(max_overdue_days, overdue_days)

                if credit_days and overdue_days > credit_days:
                    credit_days_failed = True

    # ===============================
    # CREDIT LIMIT CHECK (FINAL LOGIC)
    # ===============================
    # total_exposure = flt(outstanding) + flt(doc.rounded_total)
    invoice_amount = round(flt(doc.rounded_total))
    total_exposure = round(flt(outstanding)) + invoice_amount

    credit_limit_failed = False
    # if credit_limit > 0 and total_exposure > flt(credit_limit):
    if credit_limit > 0 and total_exposure > round(flt(credit_limit)):
        credit_limit_failed = True

    # ===============================
    # ERROR MESSAGE
    # ===============================
    messages = []

    if credit_days_failed:
        messages.append(
            f"Credit Days Exceeded: Allowed {credit_days} days, "
            f"Max overdue {max_overdue_days} days"
        )

    if credit_limit_failed:
        remaining_credit = flt(credit_limit) - flt(outstanding)

        messages.append(
            f"Credit Limit Exceeded:<br>"
            f"Credit Limit: ₹{flt(credit_limit):,.2f}<br>"
            f"Outstanding: ₹{flt(outstanding):,.2f}<br>"
            f"Remaining Credit: ₹{remaining_credit:,.2f}<br>"
            f"Invoice Amount: ₹{flt(doc.rounded_total):,.2f}<br>"
            f"Total Exposure After Invoice: ₹{total_exposure:,.2f}"
        )

    if messages:
        frappe.throw(
            title="Credit Validation Failed",
            msg="<br>".join(messages)
        )



# def apply_sales_term(doc, method):

#     # =========================================
#     # APPLY ONLY FOR EXTERNAL CUSTOMER
#     # =========================================
#     if doc.is_internal_customer:
#         return

#     if not doc.custom_sales_term or not doc.items:
#         return

#     term = frappe.get_doc(
#         "Sales Term Template",
#         doc.custom_sales_term
#     )

#     total_discount = 0.0
#     total_freight = 0.0
#     freight_account = None

#     # =========================================
#     # 1️⃣ RESET OLD VALUES
#     # =========================================
#     doc.discount_amount = 0
#     doc.additional_discount_percentage = 0
#     doc.apply_discount_on = ""

#     # reset old item discounts
#     for item in doc.items:

#         item.discount_amount = 0
#         item.distributed_discount_amount = 0

#     # =========================================
#     # 2️⃣ REMOVE OLD FREIGHT ROWS
#     # =========================================
#     doc.taxes = [
#         t for t in doc.taxes
#         if t.description != "Freight as per Sales Term"
#     ]

#     # =========================================
#     # 3️⃣ ITEM LEVEL DISCOUNT
#     # =========================================
#     for item in doc.items:

#         base_amount = item.qty * item.rate

#         item_discount = 0.0

#         for row in term.sales_term_charges:

#             if row.charge_type != "Discount":
#                 continue

#             # -----------------------------
#             # PERCENTAGE DISCOUNT
#             # -----------------------------
#             if row.value_type == "Percentage":

#                 item_discount += (
#                     base_amount * row.value
#                 ) / 100

#             # -----------------------------
#             # FIXED AMOUNT DISCOUNT
#             # -----------------------------
#             elif row.value_type == "Amount":

#                 item_discount += (
#                     row.value / len(doc.items)
#                 )

#         # -----------------------------
#         # APPLY ITEM DISCOUNT
#         # -----------------------------
#         item.discount_amount = item_discount

#         # IMPORTANT
#         item.distributed_discount_amount = item_discount

#         total_discount += item_discount

#     # =========================================
#     # 4️⃣ FREIGHT CALCULATION
#     # =========================================
#     for row in term.sales_term_charges:

#         if row.charge_type != "Freight":
#             continue

#         freight_account = row.freight_account

#         # -----------------------------
#         # FIXED FREIGHT
#         # -----------------------------
#         if row.value_type == "Amount":

#             total_freight += row.value

#         # -----------------------------
#         # PERCENTAGE FREIGHT
#         # -----------------------------
#         elif row.value_type == "Percentage":

#             total_freight += (
#                 doc.net_total * row.value
#             ) / 100

#     # =========================================
#     # 5️⃣ ADD FREIGHT TAX ROW
#     # =========================================
#     if total_freight > 0 and freight_account:

#         cost_center = (
#             doc.cost_center
#             or (
#                 doc.items[0].cost_center
#                 if doc.items else None
#             )
#             or frappe.db.get_value(
#                 "Company",
#                 doc.company,
#                 "cost_center"
#             )
#         )

#         doc.append("taxes", {
#             "charge_type": "Actual",
#             "account_head": freight_account,
#             "tax_amount": total_freight,
#             "description": "Freight as per Sales Term",
#             "cost_center": cost_center
#         })

#     # =========================================
#     # 6️⃣ APPLY HEADER DISCOUNT
#     # =========================================
#     if total_discount > 0:

#         doc.apply_discount_on = "Net Total"

#         doc.discount_amount = total_discount

#         doc.additional_discount_percentage = 0

#     # =========================================
#     # 7️⃣ FINAL RECALCULATION
#     # =========================================
#     doc.calculate_taxes_and_totals()


import frappe
from frappe.utils import flt


def apply_sales_term(doc, method):

    # =========================================
    # ONLY EXTERNAL CUSTOMER
    # =========================================
    if doc.flags.get("is_consolidated"):
        return
    if is_consolidated(doc):
        return
    if doc.is_internal_customer:
        return

    if not doc.custom_sales_term or not doc.items:
        return

    term = frappe.get_doc(
        "Sales Term Template",
        doc.custom_sales_term
    )

    # =========================================
    # CHECK RETURN / CREDIT NOTE
    # =========================================
    is_return = cint(doc.is_return)

    total_discount = 0.0
    total_freight = 0.0
    freight_account = None
    master_flags = {} 

    # =========================================
    # 1. RESET OLD VALUES
    # =========================================
    doc.discount_amount = 0
    doc.additional_discount_percentage = 0
    doc.apply_discount_on = ""

    for item in doc.items:

        item.discount_amount = 0
        item.distributed_discount_amount = 0

    # =========================================
    # 2. REMOVE OLD FREIGHT ROWS
    # =========================================
    doc.taxes = [
        t for t in doc.taxes
        if t.description != "Freight as per Sales Term"
    ]
    if doc.taxes_and_charges:
        master_template = frappe.get_doc(
            "Sales Taxes and Charges Template",
            doc.taxes_and_charges
        )
        master_flags = {
            row.account_head: row.included_in_print_rate
            for row in master_template.taxes
        }
        for t in doc.taxes:
            if t.account_head in master_flags:
                t.included_in_print_rate = master_flags[t.account_head]
    # =========================================
    # 3. ITEM LEVEL DISCOUNT
    # =========================================
    for item in doc.items:

        # Always calculate discount on positive base amount
        base_amount = abs(
            flt(item.qty) * flt(item.rate)
        )

        item_discount = 0.0

        for row in term.sales_term_charges:

            if row.charge_type != "Discount":
                continue

            # ---------------------------------
            # PERCENTAGE DISCOUNT
            # ---------------------------------
            if row.value_type == "Percentage":

                item_discount += (
                    base_amount * flt(row.value)
                ) / 100

            # ---------------------------------
            # FIXED AMOUNT DISCOUNT
            # ---------------------------------
            elif row.value_type == "Amount":

                item_discount += (
                    flt(row.value) / len(doc.items)
                )

        # ---------------------------------
        # RETURN = NEGATIVE DISCOUNT
        # ---------------------------------
        if is_return:
            item_discount = -abs(item_discount)
        else:
            item_discount = abs(item_discount)

        item.discount_amount = item_discount
        item.distributed_discount_amount = item_discount

        total_discount += item_discount

    # =========================================
    # 4. FREIGHT CALCULATION
    # =========================================
    for row in term.sales_term_charges:

        if row.charge_type != "Freight":
            continue

        freight_account = row.freight_account

        # ---------------------------------
        # FIXED FREIGHT
        # ---------------------------------
        if row.value_type == "Amount":

            total_freight += abs(flt(row.value))

        # ---------------------------------
        # PERCENTAGE FREIGHT
        # ---------------------------------
        elif row.value_type == "Percentage":

            total_freight += (
                abs(flt(doc.net_total)) * flt(row.value)
            ) / 100

    # -----------------------------------------
    # RETURN FREIGHT SHOULD BE NEGATIVE
    # -----------------------------------------
    if is_return:
        total_freight = -abs(total_freight)
    else:
        total_freight = abs(total_freight)

    # =========================================
    # 5. ADD FREIGHT TAX ROW
    # =========================================
    if total_freight != 0 and freight_account:

        cost_center = (
            doc.cost_center
            or (
                doc.items[0].cost_center
                if doc.items else None
            )
            or frappe.db.get_value(
                "Company",
                doc.company,
                "cost_center"
            )
        )

        doc.append("taxes", {
            "charge_type": "Actual",
            "account_head": freight_account,
            "tax_amount": total_freight,
            "description": "Freight as per Sales Term",
            "cost_center": cost_center,
            "included_in_print_rate": master_flags.get(freight_account, 0)
        })

    # =========================================
    # 6. APPLY HEADER DISCOUNT
    # =========================================
    if total_discount != 0:

        doc.apply_discount_on = "Net Total"

        doc.discount_amount = total_discount

        doc.additional_discount_percentage = 0

    # =========================================
    # 7. FINAL RECALCULATION
    # =========================================
    doc.calculate_taxes_and_totals()
    
@frappe.whitelist()
def get_sales_invoice_city(sales_invoice):
    si = frappe.get_doc("Sales Invoice", sales_invoice)

    # 1️⃣ Shipping Address priority
    if getattr(si, "shipping_address_name", None):
        city = frappe.db.get_value(
            "Address",
            si.shipping_address_name,
            "custom_citytown"
        )
        if city:
            return city

    # 2️⃣ Billing Address fallback
    if getattr(si, "customer_address", None):
        city = frappe.db.get_value(
            "Address",
            si.customer_address,
            "custom_citytown"
        )
        if city:
            return city

    return None



import frappe

# @frappe.whitelist()
# def get_sales_invoice_by_serial(serial):

#     if not serial:
#         return []

#     serial = serial.strip()

#     invoices = frappe.db.sql("""
#         SELECT DISTINCT parent
#         FROM `tabSales Invoice Item`
#         WHERE FIND_IN_SET(%s, REPLACE(serial_no, '\n', ','))
#         OR serial_no LIKE %s
#     """, (serial, "%" + serial + "%"), as_dict=True)

#     return [d.parent for d in invoices]

import frappe

@frappe.whitelist()
def get_sales_invoice_by_serial(serial):

    if not serial:
        return []

    invoices = frappe.db.sql("""
        SELECT DISTINCT parent
        FROM `tabSales Invoice Item`
        WHERE serial_no LIKE %s
    """, ("%" + serial + "%"))

    return [d[0] for d in invoices]



import frappe
from frappe import _

def validate_gate_entry_qty_on_sales_return(doc, method):

    if not doc.is_return:
        return

    gate_entry = doc.custom_gate_entry
    if not gate_entry:
        return

    # 1️⃣ Gate Entry Qty (Positive)
    invoice_qty = frappe.db.get_value(
        "Gate Entry",
        gate_entry,
        "quantity_as_per_invoice"
    ) or 0

    # 2️⃣ Current doc qty (convert to positive)
    current_qty = abs(sum([item.qty for item in doc.items]))

    # 3️⃣ Already used qty (IMPORTANT FIX 🔥)
    used_qty = frappe.db.sql("""
        SELECT IFNULL(SUM(ABS(si.total_qty)), 0)
        FROM `tabSales Invoice` si
        WHERE si.custom_gate_entry = %s
        AND si.is_return = 1
        AND si.docstatus = 1
        AND si.name != %s
    """, (gate_entry, doc.name))[0][0] or 0

    remaining_qty = invoice_qty - used_qty

    # 🚨 FULLY USED
    if remaining_qty <= 0:
        frappe.throw(
            _("Gate Entry {0} already fully used. Remaining qty is 0.")
            .format(gate_entry)
        )

    # 🚨 OVER USE
    if current_qty > remaining_qty:
        frappe.throw(
            _("Only {0} qty allowed for Gate Entry {1}")
            .format(remaining_qty, gate_entry)
        )
        
@frappe.whitelist()
def get_available_gate_entries_sales(doctype, txt, searchfield, start, page_len, filters):

    return frappe.db.sql("""
        SELECT ge.name
        FROM `tabGate Entry` ge

        LEFT JOIN (
            SELECT si.custom_gate_entry, SUM(sii.qty) as used_qty
            FROM `tabSales Invoice Item` sii
            JOIN `tabSales Invoice` si ON si.name = sii.parent
            WHERE si.docstatus = 1
            AND si.is_return = 1
            GROUP BY si.custom_gate_entry
        ) used ON used.custom_gate_entry = ge.name

        WHERE ge.docstatus = 1
        AND (
            ge.quantity_as_per_invoice - IFNULL(used.used_qty, 0)
        ) > 0

        AND ge.name LIKE %s

        LIMIT %s, %s
    """, ("%{}%".format(txt), start, page_len))


# Is Delivery Note Required for Sales Invoice Creation?

import frappe

# def validate_sales_invoice(doc, method):

#     def has_delivery_note(item_row):
#         return item_row.delivery_note or item_row.dn_detail

#     def is_service_item(item_code):
#         return not frappe.db.get_value("Item", item_code, "is_stock_item")

#     invalid_items = []

#     for item in doc.items:

#         # ✅ Service item → allow
#         if is_service_item(item.item_code):
#             continue

#         # ✅ Delivery Note linked → allow
#         if has_delivery_note(item):
#             continue

#         # ✅ Return + Update Stock → allow
#         if doc.is_return and doc.update_stock:
#             continue

#         # ❌ Update Stock without DN → block
#         if doc.update_stock:
#             invalid_items.append(item.item_code)

#     if invalid_items:
#         frappe.throw(
#             "Delivery Note is mandatory for Item(s): " + ", ".join(invalid_items)
#         )


import frappe

def validate_sales_invoice(doc, method):

    if is_consolidated(doc):
        return

    dn_required = frappe.db.get_single_value("Selling Settings", "dn_required")

    # ✅ SAFE CHECK
    if str(dn_required) in ["0", "None", "False", "No", ""]:
        return

    # -----------------------------

    def has_delivery_note(item_row):
        return item_row.delivery_note or item_row.dn_detail

    def is_service_item(item_code):
        return not frappe.db.get_value("Item", item_code, "is_stock_item")

    invalid_items = []

    for item in doc.items:

        if is_service_item(item.item_code):
            continue

        if has_delivery_note(item):
            continue

        if doc.is_return and doc.update_stock:
            continue

        if doc.update_stock:
            invalid_items.append(item.item_code)

    if invalid_items:
        frappe.throw(
            "Delivery Note is mandatory for Item(s): " + ", ".join(invalid_items)
        )

import frappe

from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice

from franchise_erp.custom.sales_invoice_return import (
    create_return_delivery_notes_for_sales_invoice,
)


class CustomSalesInvoice(SalesInvoice):

    def set_pos_fields(self, for_validate=False):
        # Consolidated invoices come from submitted POS Invoices; never reset payments/items from POS Profile
        if self.flags.get("is_consolidated"):
            return
        if is_consolidated(self):
            return
        return super().set_pos_fields(for_validate)

    def validate(self):
        if self.is_return:
            for item in self.items:
                item.qty = -abs(item.qty or 0)
                item.stock_qty = item.qty * (item.conversion_factor or 1)

        super().validate()

    def on_submit(self):
        super().on_submit()

        if self.is_return:
            create_return_delivery_notes_for_sales_invoice(self)

def update_serial_no_mrp(doc, method=None):
    """
    After Sales Invoice Submit:
    Update Serial No custom_mrp field
    from Sales Invoice Item rate
    """

    for item in doc.items:

        # Skip if no serial no
        if not item.serial_no:
            continue

        # Split serial numbers
        serial_nos = []

        if "\n" in item.serial_no:
            serial_nos = item.serial_no.split("\n")
        elif "," in item.serial_no:
            serial_nos = item.serial_no.split(",")
        else:
            serial_nos = [item.serial_no]

        # Clean spaces
        serial_nos = [sn.strip() for sn in serial_nos if sn.strip()]

        # Update each serial no
        for serial_no in serial_nos:

            if frappe.db.exists("Serial No", serial_no):

                frappe.db.set_value(
                    "Serial No",
                    serial_no,
                    "custom_mrp",
                    item.rate
                )

    frappe.db.commit()



@frappe.whitelist()
def calculate_sis_values_for_stock_take(
    customer,
    rate,
    stock_taking=None
):

    # ==================================================
    # BASIC CHECK
    # ==================================================

    if not customer or not rate:
        return None

    # ==================================================
    # GUEST USER CHECK
    # ==================================================

    if frappe.session.user == "Guest":
        return None

    # ==================================================
    # WEBSITE USER CHECK
    # ==================================================

    user_type = frappe.db.get_value(
        "User",
        frappe.session.user,
        "user_type"
    )

    if user_type == "Website User":
        return None

    # ==================================================
    # STOCK TAKING REQUIRED
    # ==================================================

    if not stock_taking:
        return None

    # ==================================================
    # STOCK TAKING → COMPANY
    # ==================================================

    company = frappe.db.get_value(
        "Stock Taking",
        stock_taking,
        "company"
    )

    if not company:
        return None

    # ==================================================
    # SIS CONFIGURATION
    # ==================================================

    config = frappe.db.get_value(
        "SIS Configuration",
        {
            "company": company
        },
        [
            "output_gst_min_net_rate",
            "output_gst_max_net_rate",
            "fresh_margin",
        ],
        as_dict=True
    )

    if not config:
        return None

    # ==================================================
    # ALWAYS POSITIVE RATE
    # ==================================================

    rate = abs(
        flt(rate)
    )

    if rate <= 0:
        return None

    # ==================================================
    # GST SLAB
    # ==================================================

    if rate <= flt(
        config.output_gst_min_net_rate
    ):

        gst_percent = 5

    elif rate >= flt(
        config.output_gst_max_net_rate
    ):

        gst_percent = 18

    else:

        gst_percent = 12

    # ==================================================
    # GST SPLIT
    # ==================================================

    net_sale_value = flt(
        (
            rate * 100
        )
        /
        (
            100 + gst_percent
        ),
        2
    )

    gst_value = flt(
        rate - net_sale_value,
        2
    )

    # ==================================================
    # MARGIN
    # ==================================================

    margin_percent = flt(
        config.fresh_margin
    )

    margin_amount = flt(
        (
            rate * margin_percent
        )
        /
        100,
        2
    )

    # ==================================================
    # FINAL TAXABLE VALUE
    # ==================================================

    taxable_value = flt(
        net_sale_value - margin_amount,
        2
    )

    # ==================================================
    # RETURN
    # ==================================================

    return {
        "gst_percent": gst_percent,
        "output_gst_value": gst_value,
        "margin_percent": margin_percent,
        "margin_amount": margin_amount,
        "net_sale_value": net_sale_value,
        "taxable_value": taxable_value,
        "company": company,
    }
    
    
def _pos_linked_templates(company):
    return set(frappe.get_all(
        "POS Profile",
        filters={"company": company, "disabled": 0, "taxes_and_charges": ["is", "set"]},
        pluck="taxes_and_charges",
    ))


def enforce_sales_tax_template(doc, method=None):
    from frappe.utils import cint
    from erpnext.controllers.accounts_controller import get_taxes_and_charges

    TAX_DT = "Sales Taxes and Charges Template"
    if not doc.company or cint(doc.get("is_consolidated")) or cint(doc.get("is_pos")) or doc.get("pos_profile"):
        return

    blocked = _pos_linked_templates(doc.company)
    target = doc.taxes_and_charges
    if not target or target in blocked:
        target = frappe.db.get_value(TAX_DT, {"company": doc.company, "is_default": 1, "disabled": 0}) or target

    if target and target != doc.taxes_and_charges:
        doc.taxes_and_charges = target
        doc.set("taxes", [])
        for row in get_taxes_and_charges(TAX_DT, target) or []:
            doc.append("taxes", row)

    if doc.taxes_and_charges and doc.taxes:
        flags = {
            r.account_head: r.included_in_print_rate
            for r in frappe.get_all(
                "Sales Taxes and Charges",
                filters={"parent": doc.taxes_and_charges, "parenttype": TAX_DT},
                fields=["account_head", "included_in_print_rate"],
            )
        }
        for t in doc.taxes:
            if t.account_head in flags and t.description != "Freight as per Sales Term":
                t.included_in_print_rate = flags[t.account_head]
                
# def enforce_pos_invoice_tax(doc, method=None):
#     """POS Invoice: har GST tax row inclusive (Net Total par), Freight/Actual rows jaisi hain waisi."""
#     if not doc.get("taxes"):
#         return

#     for t in doc.taxes:
#         head = (t.account_head or "").upper()
#         is_gst = any(k in head for k in ("CGST", "SGST", "IGST", "CESS"))

#         if is_gst:
#             t.charge_type = "On Net Total"
#             t.row_id = None
#             t.included_in_print_rate = 1
#         else:
#             # Freight etc. (Actual) inclusive nahi ho sakta
#             t.included_in_print_rate = 0

def enforce_pos_invoice_tax(doc, method=None):
    """POS Invoice: har GST tax row inclusive (Net Total par); payments grand total se sync (return me bhi)."""
    from frappe.utils import flt

    if not doc.get("taxes"):
        return

    for t in doc.taxes:
        head = (t.account_head or "").upper()
        is_gst = any(k in head for k in ("CGST", "SGST", "IGST", "CESS"))
        if is_gst:
            t.charge_type = "On Net Total"
            t.row_id = None
            t.included_in_print_rate = 1
        else:
            t.included_in_print_rate = 0

    # Totals dobara nikalo, phir payment sync karo
    doc.calculate_taxes_and_totals()

    payments = doc.get("payments") or []
    if len(payments) == 1:
        total = flt(doc.rounded_total or doc.grand_total)  # return me negative aayega
        payments[0].amount = total
        payments[0].base_amount = total * flt(doc.conversion_rate or 1)
        doc.paid_amount = total
        doc.base_paid_amount = payments[0].base_amount

def is_consolidated(doc):
    return bool(doc.flags.get("is_consolidated") or cint(doc.get("is_consolidated")))