


import frappe
from frappe.utils import flt
from sqlalchemy import label


# ------------------------------------------------
# ROUNDING (Sirf WSP ke liye use hoga)
# ------------------------------------------------
def round_to_nearest_9(rate):
    rate = int(round(rate))
    last = rate % 10

    if last == 9:
        return rate
    if last <= 5:
        return rate - last - 1
    return rate + (9 - last)


# ------------------------------------------------
# TAX CALCULATION
# ------------------------------------------------
def get_item_tax_amount(row):
    return (
        (row.igst_amount or 0) +
        (row.cgst_amount or 0) +
        (row.sgst_amount or 0) +
        (row.cess_amount or 0) +
        (row.cess_non_advol_amount or 0)
    )


# ------------------------------------------------
# COST CALCULATION
# ------------------------------------------------
# def calculate_cost(row, cost_type, tax_mode):
#     """
#     cost_type : Basic Cost / Effective Cost
#     tax_mode  : Inclusive / Exclusive

#     Effective Cost:
#         Net Rate + Tax
#     Basic Cost:
#         Basic Purchase Rate
#     """

#     item_tax = get_item_tax_amount(row)

#     # Effective Cost
#     if cost_type == "Effective Cost":
#         base_cost = flt(row.net_rate)
#         if tax_mode == "Exclusive":
#             return base_cost + item_tax
#         return base_cost

#     # Basic Cost
#     base_cost = flt(row.price_list_rate)
#     if tax_mode == "Exclusive":
#         return base_cost + item_tax
#     return base_cost

# def calculate_cost(row, cost_type, tax_mode):
#     """
#     cost_type : Basic Cost / Effective Cost
#     tax_mode  : Inclusive / Exclusive

#     Exclusive → Tax INCLUDED
#     Inclusive   → Tax EXCLUDED
#     """

#     # ---- Per Unit Tax (SAFE) ----
#     total_tax = flt(row.item_tax_amount or 0)
#     qty = flt(row.qty or 1)
#     per_unit_tax = total_tax / qty if qty else 0

#     # ---------------- Effective Cost ----------------
#     if cost_type == "Effective Cost":
#         # net_rate is ALWAYS tax exclusive
#         base_cost = flt(row.net_rate or 0)

#         if tax_mode == "Exclusive":
#             # include tax
#             return base_cost + per_unit_tax

#         # Inclusive
#         return base_cost

#     # ---------------- Basic Cost ----------------
#     # price_list_rate / basic_rate is also tax exclusive
#     base_cost = flt(row.price_list_rate or 0)

#     if tax_mode == "Exclusive":
#         return base_cost + per_unit_tax

#     # Inclusive
#     return base_cost
from frappe.utils import flt

def calculate_cost(row, cost_type, tax_mode):
    """
    cost_type : Basic Cost / Effective Cost
    tax_mode  : Inclusive / Exclusive

    Exclusive → ADD tax
    Inclusive → DO NOT add tax
    """

    # ---- Per Unit Tax (SAFE) ----
    total_tax = flt(row.item_tax_amount or 0)
    qty = flt(row.qty or 1)
    per_unit_tax = total_tax / qty if qty else 0

    # ---------------- Effective Cost ----------------
    if cost_type == "Effective Cost":
        # net_rate is ALWAYS tax exclusive
        base_cost = flt(row.net_rate or 0)

        if tax_mode == "Exclusive":
            return base_cost + per_unit_tax

        return base_cost  # Inclusive

    # ---------------- Basic Cost ----------------
    # price_list_rate / basic_rate is ALSO tax exclusive
    base_cost = flt(row.price_list_rate or 0)

    if tax_mode == "Exclusive":
        return base_cost + per_unit_tax

    return base_cost  # Inclusive

# ------------------------------------------------
# CREATE ITEM PRICE (Generic)
# ------------------------------------------------
def create_item_price(
    item_code,
    price_list,
    cost,
    margin_type,
    margin_value,
    valid_from,
    apply_rounding=False
):
    """
    - Item Price ek baar banega (overwrite nahi hoga)
    - apply_rounding=True  → WSP
    - apply_rounding=False → MRP / RSP
    """

    if frappe.db.exists("Item Price", {
        "item_code": item_code,
        "price_list": price_list
    }):
        return

    # Margin calculation
    if margin_type == "Percentage":
        margin_amount = cost * margin_value / 100
    else:
        margin_amount = margin_value

    final_price = flt(cost + margin_amount)

    # Sirf WSP me rounding
    if apply_rounding:
        final_price = round_to_nearest_9(final_price)

    doc = frappe.get_doc({
        "doctype": "Item Price",
        "item_code": item_code,
        "price_list": price_list,
        "price_list_rate": round(final_price, 2),
        "valid_from": valid_from,
        "selling": 1
    })
    doc.insert(ignore_permissions=True)


# ------------------------------------------------
# MAIN FUNCTION (PO SUBMIT HOOK)
# ------------------------------------------------
# def create_selling_price_from_po(doc, method):
#     """
#     MRP / RSP aur WSP dono ke liye alag-alag config chalegi.

#     MRP / RSP:
#         - Apni cost base
#         - Apna tax mode
#         - Apna margin
#         - Exact value (jaise 109.72)

#     WSP:
#         - Alag cost base
#         - Alag tax mode
#         - Alag margin
#         - Rounding to nearest 9
#     """

#     pricing_rule = frappe.db.get_value(
#         "Pricing Rule",
#         {"disable": 0},
#         [
#             # ---------- MRP / RSP ----------
#             "custom_cost_will_be_taken_as",
#             "custom_consider_tax_in_margin",
#             "custom_mrp_will_be_taken_as",
#             "custom_margin_typee",
#             "custom_minimum_margin",

#             # ---------- WSP (double underscore fields) ----------
#             "custom_cost__will_be_taken_as",
#             "custom_consider__tax_in_margin",
#             "custom_wsp_margin_type",
#             "custom_wsp_minimum_margin"
#         ],
#         as_dict=True
#     )

#     if not pricing_rule:
#         frappe.throw("No active Pricing Rule found")

#     # ---------------- MRP / RSP CONFIG ----------------
#     mrp_cost_type = pricing_rule.custom_cost_will_be_taken_as or "Effective Cost"
#     mrp_tax_mode = pricing_rule.custom_consider_tax_in_margin or "Exclusive"
#     selling_price_list = pricing_rule.custom_mrp_will_be_taken_as or "MRP"
#     mrp_margin_type = pricing_rule.custom_margin_typee or "Percentage"
#     mrp_margin_value = flt(pricing_rule.custom_minimum_margin or 0)

#     # ---------------- WSP CONFIG (Double underscore) ----------------
#     wsp_cost_type = pricing_rule.custom_cost__will_be_taken_as or "Effective Cost"
#     wsp_tax_mode = pricing_rule.custom_consider__tax_in_margin or "Inclusive"
#     wsp_margin_type = pricing_rule.custom_wsp_margin_type or "Percentage"
#     wsp_margin_value = flt(pricing_rule.custom_wsp_minimum_margin or 0)

#     # ---------------- PROCESS ITEMS ----------------
#     for row in doc.items:
#         if not row.item_code:
#             continue

#         # ===== MRP / RSP PRICE =====
#         cost_mrp = calculate_cost(row, mrp_cost_type, mrp_tax_mode)

#         create_item_price(
#             item_code=row.item_code,
#             price_list=selling_price_list,   # MRP or RSP
#             cost=cost_mrp,
#             margin_type=mrp_margin_type,
#             margin_value=mrp_margin_value,
#             valid_from=doc.transaction_date,
#             apply_rounding=False              # MRP/RSP exact price
#         )

#         # ===== WSP PRICE =====
#         cost_wsp = calculate_cost(row, wsp_cost_type, wsp_tax_mode)

#         create_item_price(
#             item_code=row.item_code,
#             price_list="WSP",
#             cost=cost_wsp,
#             margin_type=wsp_margin_type,
#             margin_value=wsp_margin_value,
#             valid_from=doc.transaction_date,
#             apply_rounding=False               # WSP rounding to 9
#         )



#     frappe.db.commit()
#     return "success"




import frappe
from frappe.utils import flt, cint

def is_price_list_enabled(price_list):
    return cint(frappe.db.get_value("Price List", price_list, "enabled"))

def create_selling_price_from_po(doc, method):
    # Run only if enabled in TZU Setting
    if not frappe.db.get_single_value("TZU Setting", "enable_pricing_rule"):
        return
    
    mrp_enabled = is_price_list_enabled("MRP")
    rsp_enabled = is_price_list_enabled("RSP")
    wsp_enabled = is_price_list_enabled("WSP")
    pricing_rule = frappe.db.get_value(
        "Pricing Rule",
        {"disable": 0},
        [
            # -------- COMMON --------
            "supplier",

            # -------- MRP --------
            "custom_cost_will_be_taken_as",
            "custom_consider_tax_in_margin",
            "custom_margin_typee",
            "custom_minimum_margin",

            # -------- RSP --------
            "custom_cost___will_be_taken_as",
            "custom_consider___tax_in_margin",
            "custom_rsp_margin_type",
            "custom_rsp_minimum_margin",

            # -------- WSP --------
            "custom_cost__will_be_taken_as",
            "custom_consider__tax_in_margin",
            "custom_wsp_margin_type",
            "custom_wsp_minimum_margin",
        ],
        as_dict=True
    )

    # ------------------------------------------------
    # 1️⃣ NO PRICING RULE → ERP DEFAULT
    # ------------------------------------------------
    if not pricing_rule:
        return  # 👈 silently exit, no error

    # ------------------------------------------------
    # 2️⃣ SUPPLIER CHECK
    # ------------------------------------------------
    if pricing_rule.supplier:
        if doc.supplier != pricing_rule.supplier:
            return  # 👈 supplier mismatch → ERP default

    # ---------------- MRP CONFIG ----------------
    mrp_cost_type   = pricing_rule.custom_cost_will_be_taken_as or "Effective Cost"
    mrp_tax_mode    = pricing_rule.custom_consider_tax_in_margin or "Exclusive"
    mrp_margin_type = pricing_rule.custom_margin_typee or "Percentage"
    mrp_margin_val  = flt(pricing_rule.custom_minimum_margin or 0)

    # ---------------- RSP CONFIG ----------------
    rsp_cost_type   = pricing_rule.custom_cost___will_be_taken_as or "Effective Cost"
    rsp_tax_mode    = pricing_rule.custom_consider___tax_in_margin or "Exclusive"
    rsp_margin_type = pricing_rule.custom_rsp_margin_type or "Percentage"
    rsp_margin_val  = flt(pricing_rule.custom_rsp_minimum_margin or 0)

    # ---------------- WSP CONFIG ----------------
    wsp_cost_type   = pricing_rule.custom_cost__will_be_taken_as or "Effective Cost"
    wsp_tax_mode    = pricing_rule.custom_consider__tax_in_margin or "Exclusive"
    wsp_margin_type = pricing_rule.custom_wsp_margin_type or "Percentage"
    wsp_margin_val  = flt(pricing_rule.custom_wsp_minimum_margin or 0)

    # ---------------- PROCESS ITEMS ----------------
    for row in doc.items:
        if not row.item_code:
            continue

        # ===== MRP =====
        if mrp_enabled:
            mrp_cost = calculate_cost(row, mrp_cost_type, mrp_tax_mode)

            create_item_price(
                item_code=row.item_code,
                price_list="MRP",
                cost=mrp_cost,
                margin_type=mrp_margin_type,
                margin_value=mrp_margin_val,
                valid_from=doc.transaction_date,
                apply_rounding=False
            )

        # ===== RSP =====
        if rsp_enabled:
            rsp_cost = calculate_cost(row, rsp_cost_type, rsp_tax_mode)

            create_item_price(
                item_code=row.item_code,
                price_list="RSP",
                cost=rsp_cost,
                margin_type=rsp_margin_type,
                margin_value=rsp_margin_val,
                valid_from=doc.transaction_date,
                apply_rounding=False
            )

        # ===== WSP =====
        if wsp_enabled:
            wsp_cost = calculate_cost(row, wsp_cost_type, wsp_tax_mode)

            create_item_price(
                item_code=row.item_code,
                price_list="WSP",
                cost=wsp_cost,
                margin_type=wsp_margin_type,
                margin_value=wsp_margin_val,
                valid_from=doc.transaction_date,
                apply_rounding=False
            )

    frappe.db.commit()










import frappe
import io
import base64
import barcode
from barcode.writer import ImageWriter
import frappe

@frappe.whitelist()
def generate_custom_barcode(data):
    writer = ImageWriter()
    writer.set_options({
        "module_width": 0.6,     
        "module_height": 30,      
        "font_size": 14,         
        "text_distance": 5,
        "quiet_zone": 10,     
        "dpi": 800,          
        "write_text": True,
        "anti_alias": False 
    })

    code128 = barcode.get_barcode_class("code128")
    code = code128(data, writer=writer)

    buffer = io.BytesIO()
    code.write(buffer, {"format": "PNG"})

    img_str = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return "data:image/png;base64," + img_str






import frappe
from frappe import _
from datetime import date

@frappe.whitelist()
def get_item_price(item_code, price_list):
    price = frappe.get_all(
        "Item Price",
        filters={
            "item_code": item_code,
            "price_list": price_list
        },
        fields=["price_list_rate", "valid_from", "valid_upto"],
        order_by="valid_from desc",
        limit=1
    )

    if price:
        return {
            "rate": price[0]["price_list_rate"],
            "valid_from": price[0]["valid_from"],
            "valid_upto": price[0]["valid_upto"]
        }

    return None







# import frappe
# from frappe.utils.background_jobs import enqueue

# def fix_gstin(doc, method=None):

#     if not doc.gstin:
#         return

#     gst = doc.gstin
#     company = doc.name

#     # run AFTER all gst validations complete
#     enqueue(
#         _update_gstin,
#         queue="short",
#         company=company,
#         gst=gst,
#         delay=2
#     )


# def _update_gstin(company, gst):

#     frappe.db.set_value(
#         "Company",
#         company,
#         "gstin",
#         gst,
#         update_modified=False
#     )

#     frappe.db.commit()








#     # custom_app/api.py

# import frappe

# @frappe.whitelist()
# def scan_barcode_custom(barcode):
    
#     item = frappe.db.sql("""
#         SELECT parent
#         FROM `tabItem Barcode`
#         WHERE barcode = %s
#         LIMIT 1
#     """, (barcode,), as_dict=1)

#     if not item:
#         return None

#     item_code = item[0].parent

#     # get available serial
#     serial = frappe.db.sql("""
#         SELECT name
#         FROM `tabSerial No`
#         WHERE item_code = %s
#         AND status = 'Active'
#         LIMIT 1
#     """, (item_code,), as_dict=1)

#     return {
#         "item_code": item_code,
#         "serial_no": serial[0].name if serial else None
#     }





# import frappe
# import pandas as pd


# @frappe.whitelist()
# def upload_serial_excel(file_url, supplier):

#     file_doc = frappe.get_doc("File", {"file_url": file_url})
#     file_path = file_doc.get_full_path()

#     df = pd.read_excel(file_path)

#     serial_list = (
#         df.iloc[:, 0]
#         .dropna()
#         .astype(str)
#         .str.strip()
#         .tolist()
#     )

#     final_items = []
#     errors = []

#     for serial in serial_list:

#         found = False

#         # -------------------------
#         # STEP 1 → check Unused Serials table
#         # -------------------------
#         unused = frappe.db.get_value(
#             "Unused Serials",
#             {"serial_no": serial},
#             ["serial_no", "item_code", "purchase_order"],
#             as_dict=1
#         )

#         if unused:

#             po_doc = frappe.get_doc("Purchase Order", unused.purchase_order)

#             if po_doc.supplier != supplier:
#                 errors.append(f"{serial} supplier mismatch")
#                 continue

#             for po_item in po_doc.items:

#                 if po_item.item_code == unused.item_code:

#                     pending = po_item.qty - po_item.received_qty

#                     if pending <= 0:
#                         errors.append(f"{serial} exceeds qty for {po_item.item_code}")
#                         break

#                     final_items.append({
#                         "item_code": po_item.item_code,
#                         "item_name": po_item.item_name,
#                         "description": po_item.description,

#                         "qty": 1,
#                         "received_qty": 1,

#                         "uom": po_item.uom,
#                         "stock_uom": po_item.uom,
#                         "conversion_factor": 1,

#                         "rate": po_item.rate,
#                         "base_rate": po_item.rate,
#                         "amount": po_item.rate,
#                         "base_amount": po_item.rate,

#                         "purchase_order": po_doc.name,
#                         "purchase_order_item": po_item.name,

#                         "serial_no": serial,

#                         "warehouse": po_item.warehouse,

#                         "use_serial_batch_fields": 1
#                     })

#                     found = True
#                     break


#         # -------------------------
#         # STEP 2 → if not found → check Generated Serials in PO
#         # -------------------------
#         if not found:

#             po_list = frappe.get_all(
#                 "Purchase Order",
#                 filters={"supplier": supplier, "docstatus": 1},
#                 pluck="name"
#             )

#             for po_name in po_list:

#                 po_doc = frappe.get_doc("Purchase Order", po_name)

#                 for po_item in po_doc.items:

#                     if not po_item.custom_generated_serials:
#                         continue

#                     generated_serials = [
#                         s.strip()
#                         for s in po_item.custom_generated_serials.split("\n")
#                         if s.strip()
#                     ]

#                     if serial in generated_serials:

#                         pending = po_item.qty - po_item.received_qty

#                         if pending <= 0:
#                             errors.append(
#                                 f"{serial} exceeds qty for {po_item.item_code}"
#                             )
#                             found = True
#                             break

#                         final_items.append({
#                             "item_code": po_item.item_code,
#                             "item_name": po_item.item_name,
#                             "description": po_item.description,

#                             "qty": 1,
#                             "received_qty": 1,

#                             "uom": po_item.uom,
#                             "stock_uom": po_item.uom,
#                             "conversion_factor": 1,

#                             "rate": po_item.rate,
#                             "base_rate": po_item.rate,
#                             "amount": po_item.rate,
#                             "base_amount": po_item.rate,

#                             "purchase_order": po_doc.name,
#                             "purchase_order_item": po_item.name,

#                             "serial_no": serial,

#                             "warehouse": po_item.warehouse,

#                             "use_serial_batch_fields": 1
#                         })

#                         found = True
#                         break

#                 if found:
#                     break


#         # -------------------------
#         # not found anywhere
#         # -------------------------
#         if not found:
#             errors.append(f"{serial} not found")


#     return {
#         "items": final_items,
#         "errors": errors
#     }



# import frappe
# import pandas as pd


# @frappe.whitelist()
# def upload_serial_excel(file_url, supplier):

#     file_doc = frappe.get_doc("File", {"file_url": file_url})
#     file_path = file_doc.get_full_path()

#     df = pd.read_excel(file_path)

#     serial_list = (
#         df.iloc[:, 0]
#         .dropna()
#         .astype(str)
#         .str.strip()
#         .tolist()
#     )


#     po_list = frappe.get_all(
#         "Purchase Order",
#         filters={"supplier": supplier, "docstatus": 1},
#         pluck="name"
#     )

#     po_docs = {po: frappe.get_doc("Purchase Order", po) for po in po_list}


#     # incoming logistic map
#     incoming_map = {}

#     for po in po_list:

#         il = frappe.db.get_value(
#             "Incoming Logistic",
#             {"purchase_order": po},
#             ["name", "gate_entry_no"],
#             as_dict=1
#         )

#         if il:
#             incoming_map[po] = il


#     final_items = []
#     errors = []


#     for serial in serial_list:

#         found = False


#         for po in po_docs.values():

#             for item in po.items:


#                 # -----------------------
#                 # unused serial check
#                 # -----------------------
#                 if item.custom_unused_serials:

#                     unused_list = [
#                         s.strip()
#                         for s in item.custom_unused_serials.split("\n")
#                         if s.strip()
#                     ]

#                     if serial in unused_list:

#                         pending = item.qty - item.received_qty

#                         if pending <= 0:

#                             errors.append(
#                                 f"{serial} over qty {item.item_code}"
#                             )

#                             found = True
#                             break


#                         il = incoming_map.get(po.name)


#                         final_items.append({

#                             "item_code": item.item_code,

#                             "qty": 1,

#                             "uom": item.uom,

#                             "stock_uom": item.uom,

#                             "rate": item.rate,

#                             "purchase_order": po.name,

#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_incoming_logistic":
#                                 il.name if il else None,

#                             "custom_bulk_gate_entry":
#                                 il.gate_entry_no if il else None,

#                             "use_serial_batch_fields": 1
#                         })


#                         # move serial unused -> used

#                         unused_list.remove(serial)

#                         used_list = []

#                         if item.custom_used_serials:

#                             used_list = [
#                                 s.strip()
#                                 for s in item.custom_used_serials.split("\n")
#                                 if s.strip()
#                             ]


#                         used_list.append(serial)


#                         item.custom_unused_serials = "\n".join(unused_list)

#                         item.custom_used_serials = "\n".join(used_list)


#                         found = True

#                         break



#                 # -----------------------
#                 # generated serial check
#                 # -----------------------
#                 if item.custom_generated_serials:

#                     gen_list = [
#                         s.strip()
#                         for s in item.custom_generated_serials.split("\n")
#                         if s.strip()
#                     ]


#                     if serial in gen_list:

#                         pending = item.qty - item.received_qty

#                         if pending <= 0:

#                             errors.append(
#                                 f"{serial} over qty {item.item_code}"
#                             )

#                             found = True
#                             break


#                         il = incoming_map.get(po.name)


#                         final_items.append({

#                             "item_code": item.item_code,

#                             "qty": 1,

#                             "uom": item.uom,

#                             "stock_uom": item.uom,

#                             "rate": item.rate,

#                             "purchase_order": po.name,

#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_incoming_logistic":
#                                 il.name if il else None,

#                             "custom_bulk_gate_entry":
#                                 il.gate_entry_no if il else None,

#                             "use_serial_batch_fields": 1
#                         })


#                         found = True

#                         break


#             if found:

#                 po.save(ignore_permissions=True)

#                 break


#         if not found:

#             errors.append(f"{serial} not found")



#     return {

#         "items": final_items,

#         "errors": errors

#     }






# import frappe
# import pandas as pd


# @frappe.whitelist()
# def upload_serial_excel(file_url, supplier):

#     # read excel
#     file_doc = frappe.get_doc("File", {"file_url": file_url})
#     file_path = file_doc.get_full_path()

#     df = pd.read_excel(file_path)

#     serial_list = (
#         df.iloc[:, 0]
#         .dropna()
#         .astype(str)
#         .str.strip()
#         .tolist()
#     )

#     if not serial_list:
#         return {
#             "items": [],
#             "errors": ["Excel file empty"]
#         }


#     # -----------------------------
#     # get Purchase Orders
#     # -----------------------------
#     po_list = frappe.get_all(
#         "Purchase Order",
#         filters={
#             "supplier": supplier,
#             "docstatus": 1
#         },
#         pluck="name"
#     )

#     po_docs = {
#         po: frappe.get_doc("Purchase Order", po)
#         for po in po_list
#     }


#     # -----------------------------
#     # incoming logistic map
#     # -----------------------------
#     incoming_map = {}

#     for po in po_list:

#         il = frappe.db.get_value(
#             "Incoming Logistic",
#             {"purchase_order": po},
#             ["name", "gate_entry_no"],
#             as_dict=1
#         )

#         if il:
#             incoming_map[po] = il


#     # -----------------------------
#     # process serials
#     # -----------------------------
#     final_items = []
#     errors = []

#     for serial in serial_list:

#         found = False


#         for po in po_docs.values():

#             for item in po.items:


#                 # ==================================================
#                 # 1. UNUSED SERIAL
#                 # ==================================================
#                 if item.custom_unused_serials:

#                     unused_list = [
#                         s.strip()
#                         for s in item.custom_unused_serials.split("\n")
#                         if s.strip()
#                     ]

#                     if serial in unused_list:

#                         pending_qty = item.qty - item.received_qty

#                         if pending_qty <= 0:

#                             errors.append(
#                                 f"{serial} over qty for {item.item_code}"
#                             )

#                             found = True
#                             break


#                         il = incoming_map.get(po.name)


#                         final_items.append({

#                             "item_code": item.item_code,
#                             "item_name": item.item_name,
#                             "description": item.description,

#                             "qty": 1,
#                             "received_qty": 1,

#                             "uom": item.uom,
#                             "stock_uom": item.uom,

#                             "conversion_factor": 1,

#                             "rate": item.rate,
#                             "base_rate": item.rate,

#                             "purchase_order": po.name,
#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_incoming_logistic":
#                                 il.name if il else None,

#                             "custom_bulk_gate_entry":
#                                 il.gate_entry_no if il else None,

#                             "use_serial_batch_fields": 1
#                         })


#                         # move serial unused -> used
#                         unused_list.remove(serial)

#                         used_list = []

#                         if item.custom_used_serials:

#                             used_list = [
#                                 s.strip()
#                                 for s in item.custom_used_serials.split("\n")
#                                 if s.strip()
#                             ]


#                         used_list.append(serial)


#                         item.custom_unused_serials = "\n".join(unused_list)

#                         item.custom_used_serials = "\n".join(used_list)


#                         found = True
#                         break



#                 # ==================================================
#                 # 2. GENERATED SERIAL
#                 # ==================================================
#                 if item.custom_generated_serials:

#                     generated_list = [
#                         s.strip()
#                         for s in item.custom_generated_serials.split("\n")
#                         if s.strip()
#                     ]


#                     if serial in generated_list:

#                         pending_qty = item.qty - item.received_qty

#                         if pending_qty <= 0:

#                             errors.append(
#                                 f"{serial} over qty for {item.item_code}"
#                             )

#                             found = True
#                             break


#                         il = incoming_map.get(po.name)


#                         final_items.append({

#                             "item_code": item.item_code,
#                             "item_name": item.item_name,
#                             "description": item.description,

#                             "qty": 1,
#                             "received_qty": 1,

#                             "uom": item.uom,
#                             "stock_uom": item.uom,

#                             "conversion_factor": 1,

#                             "rate": item.rate,
#                             "base_rate": item.rate,

#                             "purchase_order": po.name,
#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_incoming_logistic":
#                                 il.name if il else None,

#                             "custom_bulk_gate_entry":
#                                 il.gate_entry_no if il else None,

#                             "use_serial_batch_fields": 1
#                         })


#                         found = True
#                         break



#             # save PO if serial moved unused -> used
#             if found:

#                 po.save(ignore_permissions=True)

#                 break


#         if not found:

#             errors.append(f"{serial} not found")


#     # -----------------------------
#     # return data to JS
#     # -----------------------------
#     return {

#         "items": final_items,

#         "errors": errors

#     }



# import frappe
# import pandas as pd


# @frappe.whitelist()
# def upload_serial_excel(file_url, supplier):

#     frappe.errprint("========== START SERIAL UPLOAD ==========")

#     # ------------------------------------------------
#     # READ EXCEL
#     # ------------------------------------------------

#     file_doc = frappe.get_doc("File", {"file_url": file_url})
#     file_path = file_doc.get_full_path()

#     df = pd.read_excel(file_path)

#     serial_list = (
#         df.iloc[:, 0]
#         .dropna()
#         .astype(str)
#         .str.strip()
#         .tolist()
#     )

#     serial_list = list(dict.fromkeys(serial_list))

#     frappe.errprint({
#         "TOTAL SERIAL FROM EXCEL": len(serial_list),
#         "SERIAL SAMPLE": serial_list[:10]
#     })

#     if not serial_list:

#         return {
#             "items": [],
#             "errors": ["Excel file empty"],
#             "gate_entry_list": []
#         }

#     # ------------------------------------------------
#     # GET PURCHASE ORDERS
#     # ------------------------------------------------

#     po_list = frappe.get_all(
#         "Purchase Order",
#         filters={
#             "supplier": supplier,
#             "docstatus": 1
#         },
#         pluck="name"
#     )

#     frappe.errprint({
#         "SUPPLIER": supplier,
#         "PO FOUND": po_list
#     })

#     po_docs = {
#         po: frappe.get_doc("Purchase Order", po)
#         for po in po_list
#     }

#     # ------------------------------------------------
#     # PROCESS SERIALS
#     # ------------------------------------------------

#     final_items = []
#     errors = []
#     gate_entries = set()

#     for serial in serial_list:

#         found = False

#         frappe.errprint(" ")
#         frappe.errprint("---- CHECK SERIAL ----")
#         frappe.errprint(serial)

#         for po in po_docs.values():

#             frappe.errprint({
#                 "CHECK PO": po.name
#             })

#             for item in po.items:

#                 frappe.errprint({
#                     "ITEM": item.item_code,
#                     "PO ITEM ROW": item.name,
#                     "IL LINK": item.custom_incoming_logistic
#                 })

#                 pending_qty = item.qty - item.received_qty

#                 # ------------------------------------------------
#                 # FETCH INCOMING LOGISTIC FROM PO ITEM
#                 # ------------------------------------------------

#                 il_name = item.custom_incoming_logistic

#                 il_doc = None
#                 gate_no = None

#                 if il_name:

#                     il_doc = frappe.db.get_value(

#                         "Incoming Logistic",

#                         il_name,

#                         ["name", "gate_entry_no"],

#                         as_dict=1

#                     )

#                     frappe.errprint({
#                         "IL DOC": il_doc
#                     })

#                     if il_doc:

#                         gate_no = il_doc.get("gate_entry_no")

#                         frappe.errprint({
#                             "GATE ENTRY FOUND": gate_no
#                         })

#                 else:

#                     frappe.errprint({
#                         "IL STATUS": "NOT LINKED"
#                     })


#                 # =====================================================
#                 # 1️⃣ UNUSED SERIAL
#                 # =====================================================

#                 if item.custom_unused_serials:

#                     unused_list = [

#                         x.strip()

#                         for x in item.custom_unused_serials.split("\n")

#                         if x.strip()

#                     ]

#                     if serial in unused_list:

#                         frappe.errprint({
#                             "MATCH TYPE": "UNUSED",
#                             "SERIAL": serial,
#                             "ITEM": item.item_code,
#                             "PENDING": pending_qty
#                         })

#                         if pending_qty <= 0:

#                             errors.append(
#                                 f"{serial} over qty for {item.item_code}"
#                             )

#                             found = True
#                             break


#                         final_items.append({

#                             "item_code": item.item_code,

#                             "item_name": item.item_name,

#                             "description": item.description,

#                             "qty": 1,

#                             "received_qty": 1,

#                             "uom": item.uom,

#                             "stock_uom": item.uom,

#                             "conversion_factor": 1,

#                             "rate": item.rate,

#                             "base_rate": item.rate,

#                             "purchase_order": po.name,

#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_incoming_logistic": il_name,

#                             "custom_bulk_gate_entry": gate_no,

#                             "use_serial_batch_fields": 1

#                         })

#                         # move serial unused → used

#                         unused_list.remove(serial)

#                         used_list = []

#                         if item.custom_used_serials:

#                             used_list = [

#                                 x.strip()

#                                 for x in item.custom_used_serials.split("\n")

#                                 if x.strip()

#                             ]

#                         used_list.append(serial)

#                         item.custom_unused_serials = "\n".join(unused_list)

#                         item.custom_used_serials = "\n".join(used_list)

#                         if gate_no:
#                             gate_entries.add(gate_no)

#                         frappe.errprint({
#                             "SERIAL MOVED UNUSED → USED": serial
#                         })

#                         found = True
#                         break


#                 # =====================================================
#                 # 2️⃣ GENERATED SERIAL
#                 # =====================================================

#                 if item.custom_generated_serials:

#                     gen_list = [

#                         x.strip()

#                         for x in item.custom_generated_serials.split("\n")

#                         if x.strip()

#                     ]

#                     if serial in gen_list:

#                         frappe.errprint({
#                             "MATCH TYPE": "GENERATED",
#                             "SERIAL": serial,
#                             "ITEM": item.item_code,
#                             "PENDING": pending_qty
#                         })

#                         if pending_qty <= 0:

#                             errors.append(
#                                 f"{serial} over qty for {item.item_code}"
#                             )

#                             found = True
#                             break


#                         final_items.append({

#                             "item_code": item.item_code,

#                             "item_name": item.item_name,

#                             "description": item.description,

#                             "qty": 1,

#                             "received_qty": 1,

#                             "uom": item.uom,

#                             "stock_uom": item.uom,

#                             "conversion_factor": 1,

#                             "rate": item.rate,

#                             "base_rate": item.rate,

#                             "purchase_order": po.name,

#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_incoming_logistic": il_name,

#                             "custom_bulk_gate_entry": gate_no,

#                             "use_serial_batch_fields": 1

#                         })

#                         if gate_no:
#                             gate_entries.add(gate_no)

#                         frappe.errprint({
#                             "SERIAL USED FROM GENERATED": serial
#                         })

#                         found = True
#                         break


#             if found:

#                 po.save(ignore_permissions=True)
#                 break


#         if not found:

#             errors.append(f"{serial} not found")

#             frappe.errprint({
#                 "NOT FOUND": serial
#             })


#     # ------------------------------------------------
#     # FINAL DEBUG
#     # ------------------------------------------------

#     frappe.errprint(" ")
#     frappe.errprint("===== FINAL RESULT =====")

#     frappe.errprint({

#         "TOTAL ITEMS": len(final_items),

#         "TOTAL ERRORS": len(errors),

#         "GATE ENTRY LIST": list(gate_entries)

#     })

#     frappe.errprint("========== END SERIAL UPLOAD ==========")


#     return {

#         "items": final_items,

#         "errors": errors,

#         "gate_entry_list": list(gate_entries)

#     }







# import frappe
# import pandas as pd


# @frappe.whitelist()
# def upload_serial_excel(file_url, supplier):

#     frappe.errprint("===== START SERIAL UPLOAD =====")

#     # -----------------------------
#     # READ EXCEL
#     # -----------------------------

#     file_doc = frappe.get_doc("File", {"file_url": file_url})
#     file_path = file_doc.get_full_path()

#     df = pd.read_excel(file_path)

#     serial_list = (
#         df.iloc[:, 0]
#         .dropna()
#         .astype(str)
#         .str.strip()
#         .tolist()
#     )

#     serial_list = list(dict.fromkeys(serial_list))

#     frappe.errprint({
#         "TOTAL SERIAL": len(serial_list),
#         "SERIAL SAMPLE": serial_list[:5]
#     })


#     # -----------------------------
#     # GET PURCHASE ORDERS
#     # -----------------------------

#     po_list = frappe.get_all(

#         "Purchase Order",

#         filters={

#             "supplier": supplier,

#             "docstatus": 1

#         },

#         pluck="name"

#     )

#     frappe.errprint({

#         "SUPPLIER": supplier,

#         "PO LIST": po_list

#     })


#     po_docs = {

#         po: frappe.get_doc("Purchase Order", po)

#         for po in po_list

#     }


#     final_items = []
#     errors = []
#     gate_entries = set()


#     # ==========================================================
#     # MAIN LOOP
#     # ==========================================================

#     for serial in serial_list:

#         found = False

#         frappe.errprint(" ")
#         frappe.errprint("CHECK SERIAL -> " + serial)


#         for po in po_docs.values():

#             for item in po.items:

#                 pending_qty = item.qty - item.received_qty


#                 # ----------------------------------------
#                 # FETCH INCOMING LOGISTICS
#                 # ----------------------------------------

#                 il_name = item.custom_incoming_logistic

#                 gate_no = None

#                 frappe.errprint({

#                     "PO": po.name,

#                     "ITEM": item.item_code,

#                     "IL LINK": il_name

#                 })


#                 if il_name:

#                     il_doc = frappe.db.get_value(

#                         "Incoming Logistics",

#                         il_name,

#                         ["name", "gate_entry_no"],

#                         as_dict=1

#                     )

#                     frappe.errprint({

#                         "IL DOC": il_doc

#                     })


#                     if il_doc:

#                         gate_no = il_doc.get("gate_entry_no")

#                         frappe.errprint({

#                             "GATE ENTRY NO": gate_no

#                         })

#                         if gate_no:
#                             gate_entries.add(gate_no)


#                 # =====================================================
#                 # UNUSED SERIAL CHECK
#                 # =====================================================

#                 if item.custom_unused_serials:

#                     unused_list = [

#                         x.strip()

#                         for x in item.custom_unused_serials.split("\n")

#                         if x.strip()

#                     ]

#                     if serial in unused_list:

#                         frappe.errprint({

#                             "MATCH TYPE": "UNUSED",

#                             "SERIAL": serial,

#                             "ITEM": item.item_code

#                         })


#                         if pending_qty <= 0:

#                             errors.append(

#                                 f"{serial} qty exceeded for {item.item_code}"

#                             )

#                             found = True
#                             break


#                         final_items.append({

#                             "item_code": item.item_code,

#                             "item_name": item.item_name,

#                             "description": item.description,

#                             "qty": 1,

#                             "received_qty": 1,

#                             "uom": item.uom,

#                             "stock_uom": item.uom,

#                             "conversion_factor": 1,

#                             "rate": item.rate,

#                             "base_rate": item.rate,

#                             "purchase_order": po.name,

#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_bulk_gate_entry": gate_no,

#                             "use_serial_batch_fields": 1

#                         })


#                         # move serial unused → used

#                         unused_list.remove(serial)

#                         used_list = []

#                         if item.custom_used_serials:

#                             used_list = [

#                                 x.strip()

#                                 for x in item.custom_used_serials.split("\n")

#                                 if x.strip()

#                             ]

#                         used_list.append(serial)


#                         item.custom_unused_serials = "\n".join(unused_list)

#                         item.custom_used_serials = "\n".join(used_list)


#                         frappe.errprint({

#                             "SERIAL MOVED UNUSED → USED": serial

#                         })


#                         found = True
#                         break


#                 # =====================================================
#                 # GENERATED SERIAL CHECK
#                 # =====================================================

#                 if item.custom_generated_serials:

#                     gen_list = [

#                         x.strip()

#                         for x in item.custom_generated_serials.split("\n")

#                         if x.strip()

#                     ]

#                     if serial in gen_list:

#                         frappe.errprint({

#                             "MATCH TYPE": "GENERATED",

#                             "SERIAL": serial,

#                             "ITEM": item.item_code

#                         })


#                         if pending_qty <= 0:

#                             errors.append(

#                                 f"{serial} qty exceeded for {item.item_code}"

#                             )

#                             found = True
#                             break


#                         final_items.append({

#                             "item_code": item.item_code,

#                             "item_name": item.item_name,

#                             "description": item.description,

#                             "qty": 1,

#                             "received_qty": 1,

#                             "uom": item.uom,

#                             "stock_uom": item.uom,

#                             "conversion_factor": 1,

#                             "rate": item.rate,

#                             "base_rate": item.rate,

#                             "purchase_order": po.name,

#                             "purchase_order_item": item.name,

#                             "serial_no": serial,

#                             "warehouse": item.warehouse,

#                             "custom_bulk_gate_entry": gate_no,

#                             "use_serial_batch_fields": 1

#                         })


#                         frappe.errprint({

#                             "SERIAL USED FROM GENERATED": serial

#                         })


#                         found = True
#                         break


#             if found:

#                 po.save(ignore_permissions=True)

#                 break


#         if not found:

#             errors.append(serial + " not found")

#             frappe.errprint({

#                 "NOT FOUND": serial

#             })


#     # ==========================================================
#     # FINAL DEBUG
#     # ==========================================================

#     frappe.errprint(" ")
#     frappe.errprint("===== FINAL RESULT =====")

#     frappe.errprint({

#         "TOTAL ITEMS": len(final_items),

#         "TOTAL ERRORS": len(errors),

#         "GATE ENTRY LIST": list(gate_entries)

#     })


#     frappe.errprint("===== END SERIAL UPLOAD =====")


#     return {

#         "items": final_items,

#         "errors": errors,

#         "gate_entry_list": list(gate_entries)

#     }

import frappe
from openpyxl import load_workbook


@frappe.whitelist()
def upload_serial_excel(file_url, supplier):

    serial_list = read_excel_serials(file_url)
    po_docs = get_purchase_orders(supplier)

    final_items = []
    errors = []
    gate_entries = set()

    for serial in serial_list:
        result = process_serial(serial, po_docs, gate_entries)

        if result.get("item"):
            final_items.append(result["item"])

        if result.get("error"):
            errors.append(result["error"])

    # SAVE ONCE (IMPORTANT)
    for po in po_docs.values():
        po.save(ignore_permissions=True)

    return {
        "items": final_items,
        "errors": errors,
        "gate_entry_list": list(gate_entries)
    }


# -----------------------------
# READ EXCEL
# -----------------------------
def read_excel_serials(file_url):

    file_doc = frappe.get_doc("File", {"file_url": file_url})
    file_path = file_doc.get_full_path()

    wb = load_workbook(file_path)
    sheet = wb.active

    serials = []

    for row in sheet.iter_rows(min_row=1, max_col=1):
        if row[0].value:
            serials.append(str(row[0].value).strip())

    return list(dict.fromkeys(serials))


# -----------------------------
# GET PO
# -----------------------------
def get_purchase_orders(supplier):

    po_list = frappe.get_all(
        "Purchase Order",
        filters={"supplier": supplier, "docstatus": 1},
        pluck="name"
    )

    return {po: frappe.get_doc("Purchase Order", po) for po in po_list}


# -----------------------------
# PROCESS SERIAL
# -----------------------------
def process_serial(serial, po_docs, gate_entries):

    for po in po_docs.values():

        for item in po.items:

            pending_qty = item.qty - item.received_qty
            gate_no = get_gate_entry(item, gate_entries)

            if item.custom_unused_serials:
                res = handle_unused(serial, item, po.name, pending_qty, gate_no)
                if res:
                    return res

            if item.custom_generated_serials:
                res = handle_generated(serial, item, po.name, pending_qty, gate_no)
                if res:
                    return res

    return {"error": f"{serial} not found"}


# -----------------------------
# GATE ENTRY
# -----------------------------
def get_gate_entry(item, gate_entries):

    if not item.custom_incoming_logistic:
        return None

    il_doc = frappe.db.get_value(
        "Incoming Logistics",
        item.custom_incoming_logistic,
        ["gate_entry_no"],
        as_dict=1
    )

    if il_doc and il_doc.get("gate_entry_no"):
        gate_entries.add(il_doc["gate_entry_no"])
        return il_doc["gate_entry_no"]

    return None


# -----------------------------
# UNUSED
# -----------------------------
def handle_unused(serial, item, po_name, pending_qty, gate_no):

    unused = split_lines(item.custom_unused_serials)

    if serial not in unused:
        return None

    if pending_qty <= 0:
        return {"error": f"{serial} qty exceeded for {item.item_code}"}

    unused.remove(serial)

    used = split_lines(item.custom_used_serials)
    used.append(serial)

    item.custom_unused_serials = "\n".join(unused)
    item.custom_used_serials = "\n".join(used)

    return {"item": build_item(item, po_name, serial, gate_no)}


# -----------------------------
# GENERATED
# -----------------------------
def handle_generated(serial, item, po_name, pending_qty, gate_no):

    gen = split_lines(item.custom_generated_serials)

    if serial not in gen:
        return None

    if pending_qty <= 0:
        return {"error": f"{serial} qty exceeded for {item.item_code}"}

    return {"item": build_item(item, po_name, serial, gate_no)}


# -----------------------------
# BUILD ITEM
# -----------------------------
def build_item(item, po_name, serial, gate_no):

    return {
        "item_code": item.item_code,
        "item_name": item.item_name,
        "description": item.description,
        "qty": 1,
        "received_qty": 1,
        "uom": item.uom,
        "stock_uom": item.uom,
        "conversion_factor": 1,
        "rate": item.rate,
        "base_rate": item.rate,
        "purchase_order": po_name,
        "purchase_order_item": item.name,
        "serial_no": serial,
        "warehouse": item.warehouse,
        "custom_bulk_gate_entry": gate_no,
        "use_serial_batch_fields": 1
    }


def split_lines(text):
    if not text:
        return []
    return [x.strip() for x in text.split("\n") if x.strip()]










import frappe
from openpyxl import load_workbook


@frappe.whitelist()
def upload_serial_excel_sales(file_url):

    serial_list = read_excel_serials(file_url)

    items = []
    errors = []

    for serial in serial_list:

        res = process_serial(serial)

        if res.get("item"):
            items.append(res["item"])

        if res.get("error"):
            errors.append(res["error"])

    return {
        "items": items,
        "errors": errors
    }


# -----------------------------
# READ EXCEL
# -----------------------------
def read_excel_serials(file_url):

    file_doc = frappe.get_doc("File", {"file_url": file_url})
    file_path = file_doc.get_full_path()

    wb = load_workbook(file_path)
    sheet = wb.active

    serials = []

    for row in sheet.iter_rows(min_row=1, max_col=1):
        if row[0].value:
            serials.append(str(row[0].value).strip())

    # remove duplicates
    return list(dict.fromkeys(serials))


# -----------------------------
# PROCESS SERIAL
# -----------------------------
def process_serial(serial):

    serial_doc = frappe.db.get_value(
        "Serial No",
        serial,
        ["item_code", "warehouse", "status"],
        as_dict=1
    )

    if not serial_doc:
        return {"error": f"{serial} not found"}

    if serial_doc.status != "Active":
        return {"error": f"{serial} is not Active"}

    item = frappe.get_doc("Item", serial_doc.item_code)

    return {
        "item": build_item(item, serial, serial_doc.warehouse)
    }


# -----------------------------
# BUILD ITEM
# -----------------------------
def build_item(item, serial, warehouse):

    return {
        "item_code": item.item_code,
        "item_name": item.item_name,
        "description": item.description,
        "qty": 1,
        "uom": item.stock_uom,
        "stock_uom": item.stock_uom,
        "conversion_factor": 1,
        "serial_no": serial,
        "warehouse": warehouse,
        "use_serial_batch_fields": 1
    }






# import frappe
# from openpyxl import load_workbook


# @frappe.whitelist()
# def upload_serial_excel_sales(file_url):

#     rows = read_excel_rows(file_url)

#     items = []
#     errors = []

#     for row in rows:

#         # -----------------------------
#         # SERIAL ITEM
#         # -----------------------------
#         if row.get("serial"):
#             res = process_serial(row.get("serial"))

#             if res.get("item"):
#                 items.append(res["item"])

#             if res.get("error"):
#                 errors.append(res["error"])

#         # -----------------------------
#         # NON SERIAL ITEM
#         # -----------------------------
#         elif row.get("item_code"):
#             res = process_non_serial(row)

#             if res.get("item"):
#                 items.append(res["item"])

#             if res.get("error"):
#                 errors.append(res["error"])

#     return {
#         "items": items,
#         "errors": errors
#     }


# # -----------------------------
# # READ EXCEL
# # -----------------------------
# def read_excel_rows(file_url):

#     file_doc = frappe.get_doc("File", {"file_url": file_url})
#     file_path = file_doc.get_full_path()

#     wb = load_workbook(file_path)
#     sheet = wb.active

#     rows = []

#     for row in sheet.iter_rows(min_row=1, max_col=3):

#         col1 = row[0].value
#         col2 = row[1].value
#         col3 = row[2].value

#         if not col1:
#             continue

#         value = str(col1).strip()

#         is_serial = frappe.db.exists("Serial No", value)

#         if is_serial:
#             rows.append({
#                 "serial": value,
#                 "item_code": None,
#                 "qty": 1,
#                 "warehouse": None
#             })

#         else:
#             rows.append({
#                 "serial": None,
#                 "item_code": value,
#                 "qty": float(col2) if col2 else 1,
#                 "warehouse": col3
#             })

#     return rows


# # -----------------------------
# # PROCESS SERIAL
# # -----------------------------
# def process_serial(serial):

#     serial_doc = frappe.db.get_value(
#         "Serial No",
#         serial,
#         ["item_code", "warehouse", "status"],
#         as_dict=1
#     )

#     if not serial_doc:
#         return {"error": f"{serial} not found"}

#     if serial_doc.status != "Active":
#         return {"error": f"{serial} is not Active"}

#     item = frappe.get_doc("Item", serial_doc.item_code)

#     return {
#         "item": {
#             "item_code": item.item_code,
#             "item_name": item.item_name,
#             "description": item.description,
#             "qty": 1,
#             "uom": item.stock_uom,
#             "stock_uom": item.stock_uom,
#             "conversion_factor": 1,
#             "serial_no": serial,
#             "warehouse": serial_doc.warehouse,
#             "use_serial_batch_fields": 1
#         }
#     }


# # -----------------------------
# # PROCESS NON SERIAL
# # -----------------------------
# def process_non_serial(row):

#     item_code = row.get("item_code")
#     qty = row.get("qty") or 1
#     warehouse = row.get("warehouse")

#     if not frappe.db.exists("Item", item_code):
#         return {"error": f"{item_code} not found"}

#     item = frappe.get_doc("Item", item_code)

#     return {
#         "item": {
#             "item_code": item.item_code,
#             "item_name": item.item_name,
#             "description": item.description,
#             "qty": qty,
#             "uom": item.stock_uom,
#             "stock_uom": item.stock_uom,
#             "conversion_factor": 1,
#             "warehouse": warehouse,
#             "use_serial_batch_fields": 0
#         }
#     }

# import frappe

# @frappe.whitelist()
# def get_used_delivery_notes():

#     # 🔥 ignore permissions (IMPORTANT)
#     data = frappe.db.sql("""
#         SELECT DISTINCT delivery_note
#         FROM `tabSales Invoice Item`
#         WHERE delivery_note IS NOT NULL
#     """, as_dict=True)

#     return data

# @frappe.whitelist()
# def get_used_delivery_notes():

#     # DN used in Sales Invoice
#     used_dn = frappe.db.sql("""
#         SELECT DISTINCT delivery_note
#         FROM `tabSales Invoice Item`
#         WHERE delivery_note IS NOT NULL
#     """, as_dict=1)

#     # 🔥 DN used via serial number
#     serial_used_dn = frappe.db.sql("""
#         SELECT DISTINCT dni.parent AS delivery_note
#         FROM `tabDelivery Note Item` dni
#         JOIN `tabSales Invoice Item` sii
#             ON sii.serial_no LIKE CONCAT('%', dni.serial_no, '%')
#     """, as_dict=1)

#     # merge दोनों
#     all_dn = {d["delivery_note"] for d in used_dn if d["delivery_note"]}
#     all_dn.update({d["delivery_note"] for d in serial_used_dn})

#     return [{"delivery_note": dn} for dn in all_dn]


@frappe.whitelist()
def get_used_delivery_notes():
    return frappe.db.sql("""
        SELECT DISTINCT delivery_note
        FROM `tabSales Invoice Item`
        WHERE delivery_note IS NOT NULL
          AND delivery_note != ''
    """, as_dict=True)
    

import frappe
from frappe import _
from datetime import datetime


@frappe.whitelist()
def get_chart_data(chart_name, from_date, to_date, view_type='qty', company='', month='', year=''):
    """
    Unified API — sab dashboard charts ke liye
    view_type JS se: 'qty' ya 'amt'
    """

    report_map = {
        'Sales Trend'              : 'Sales Trend',
        'Sales Progress'           : 'Sales Progress',
        'Sales vs Stock'           : 'Sales vs Stock',
        'Top Selling Items Chart'  : 'Top Selling Items 1',
        'Least Selling Items Chart': 'Least Selling Items',
    }

    report_name = report_map.get(chart_name)
    if not report_name:
        frappe.throw(_('Chart not found: {0}').format(chart_name))

    # ── Date parse ────────────────────────────────────────────
    def parse_date(d):
        for f in ('%Y-%m-%d', '%d-%m-%Y'):
            try:
                return datetime.strptime(d, f)
            except Exception:
                pass
        return None

    from_dt = parse_date(from_date)
    

    # ── Company fallback ──────────────────────────────────────
    resolved_company = (
        company
        or frappe.defaults.get_user_default('company')
        or frappe.defaults.get_default('company')
        or ''
    )

    # ── Base filters ──────────────────────────────────────────
    filters = {
        'from_date': from_date,
        'to_date'  : to_date,
        'company'  : resolved_company,
    }

    # ── view_type conversion helpers ──────────────────────────
    # Sales Trend / Sales Progress  → 'qty' / 'amt'
    # Top Selling / Least / Sale vs Stock → 'qty' / 'amount'

    def as_amt(v):
        
        return 'amt' if v in ('amt', 'amount') else 'qty'

    def as_amount(v):
        
        return 'amount' if v in ('amt', 'amount') else 'qty'

    # ── Per-chart filters ─────────────────────────────────────
    if chart_name == 'Sales Trend':
        filters['view_type'] = as_amt(view_type)

    elif chart_name == 'Sales Progress':
        filters['view_type'] = as_amt(view_type)

    elif chart_name in ('Top Selling Items Chart', 'Least Selling Items Chart'):
        filters['metric'] = as_amount(view_type)

    elif chart_name == 'Sales vs Stock':
        filters['metric'] = as_amount(view_type)
        
        filters['month'] = month or (str(from_dt.month) if from_dt else '')
        filters['year']  = year  or (str(from_dt.year)  if from_dt else '')

    # ── Report run ────────────────────────────────────────────
    from frappe.desk.query_report import run

    try:
        result = run(report_name, filters=filters, ignore_prepared_report=1)
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'get_chart_data failed: {0}'.format(chart_name))
        frappe.throw(_('Report error ({0}): {1}').format(chart_name, str(e)))

    return {
        'chart'  : result.get('chart'),
        'data'   : result.get('result'),
        'columns': result.get('columns'),
    }

import frappe

@frappe.whitelist()
def get_catalogue_items(keyword=""):

    if not keyword:
        return []

    items = frappe.get_all(
        "Item",
        filters={
            "disabled": 0
        },
        or_filters=[
            ["item_code", "like", f"%{keyword}%"],
            ["item_name", "like", f"%{keyword}%"],
            ["custom_barcode_code", "like", f"%{keyword}%"]
        ],
        fields=[
            "name",
            "item_code",
            "item_name",
            "image",
            "custom_barcode_code",
            "custom_departments",
            "custom_silvet",
            "custom_group_collection",
            "item_group"
        ]
    )

    result = []

    for item in items:

        files = frappe.get_all(
            "File",
            filters={
                "attached_to_doctype": "Item",
                "attached_to_name": item.name
            },
            fields=["file_url"]
        )

        item["gallery"] = [f.file_url for f in files]

        result.append(item)

    return result


import frappe


@frappe.whitelist(allow_guest=True)
def send_mobile_otp(mobile_no):

    from franchise_erp.send_whatsapp_notification import send_otp_whatsapp
    import random
    from frappe.utils import now_datetime, add_to_date

    if not mobile_no.isdigit() or len(mobile_no) != 10:
        return {
            "success": False,
            "message": "Please enter a valid 10 digit mobile number"
        }
    user = frappe.db.get_value(
        "User",
        {"mobile_no": mobile_no},
        "name"
    )

    if not user:
        return {
            "success": False,
            "message": "No User found with this Mobile Number"
        }

    otp = str(random.randint(100000, 999999))

    expiry_time = add_to_date(
        now_datetime(),
        minutes=5
    )

    frappe.get_doc({
        "doctype": "User Login OTP",
        "mobile": mobile_no,
        "user": user,
        "otp": otp,
        "created_on": now_datetime(),
        "expiry_time": expiry_time,
        "is_verified": 0
    }).insert(ignore_permissions=True)

    frappe.db.commit()

    frappe.logger().info(
        f"OTP for {mobile_no} = {otp}"
    )

    send_otp_whatsapp(
        mobile_no,
        otp
    )

    return {
        "success": True
    }


@frappe.whitelist(allow_guest=True)
def verify_mobile_otp(mobile_no, otp):

    from frappe.utils import now_datetime

    otp_record = frappe.get_all(
        "User Login OTP",
        filters={
            "mobile": mobile_no,
            "is_verified": 0
        },
        fields=[
            "name",
            "otp",
            "expiry_time",
            "user"
        ],
        order_by="creation desc",
        limit=1
    )

    if not otp_record:
        return {
            "success": False,
            "message": "OTP Not Found"
        }

    record = otp_record[0]

    if now_datetime() > record.expiry_time:
        return {
            "success": False,
            "message": "OTP Expired"
        }

    if str(record.otp) != str(otp):
        return {
            "success": False,
            "message": "Invalid OTP"
        }

    doc = frappe.get_doc(
        "User Login OTP",
        record.name
    )

    doc.is_verified = 1

    doc.save(ignore_permissions=True)

    frappe.db.commit()

    # Login User
    frappe.set_user(record.user)

    frappe.local.login_manager.user = record.user

    frappe.local.login_manager.post_login()

    return {
        "success": True,
        "user": record.user
   }

@frappe.whitelist(allow_guest=True)
def is_otp_login_enabled():

    enabled = frappe.db.get_single_value(
        "TZU Setting",
        "is_user_login_with_otp"
    )

    return 1 if enabled else 0
    
    
    
import frappe
from erpnext.stock.doctype.delivery_note.delivery_note import (
    make_sales_invoice as erpnext_make_sales_invoice,
)


@frappe.whitelist()
def make_sales_invoice(source_name, target_doc=None, args=None):

    si = erpnext_make_sales_invoice(
        source_name,
        target_doc=target_doc,
        args=args,
    )

    for item in si.items:

        if not item.dn_detail:
            continue

        dn_item = frappe.db.get_value(
            "Delivery Note Item",
            item.dn_detail,
            [
                "serial_no",
                "serial_and_batch_bundle"
            ],
            as_dict=True
        )

        if not dn_item:
            continue

        # Old serial_no mechanism
        if dn_item.serial_no:
            item.serial_no = dn_item.serial_no

        # New Serial and Batch Bundle mechanism
        elif dn_item.serial_and_batch_bundle:
            item.serial_and_batch_bundle = dn_item.serial_and_batch_bundle

    return si

# ---------------------------------------------------------------
# Export Charts
# ---------------------------------------------------------------
def _attach_item_images(rows, columns):
	"""Sales vs Stock rows mein item image jodta hai.
	Item ka column label/fieldname se khud dhundta hai (Style No., Item, Item Code...).
	Rows dict ya list, dono chalenge."""

	if not rows:
		return rows, columns

	def col_key(c):
		if isinstance(c, dict):
			return c.get("fieldname") or c.get("label") or ""
		return str(c).split(":")[0]

	def col_label(c):
		if isinstance(c, dict):
			return c.get("label") or c.get("fieldname") or ""
		return str(c).split(":")[0]

	# Report ne already image column diya ho to chhod do
	for c in columns:
		if "image" in col_key(c).lower():
			return rows, columns

	item_names = ("item_code", "item", "style_no", "style", "item_name")
	item_labels = ("style no.", "style no", "item code", "item", "style")

	idx = None
	for i, c in enumerate(columns):
		if col_key(c).lower() in item_names or col_label(c).lower().strip() in item_labels:
			idx = i
			key = col_key(c)
			break

	if idx is None:
		frappe.log_error(
			"Item column not found. Columns: {0}".format(columns),
			"Dashboard export: image skipped",
		)
		return rows, columns

	is_dict = isinstance(rows[0], dict)

	def code_of(r):
		return (r.get(key) if is_dict else r[idx]) or None

	codes = list({code_of(r) for r in rows if code_of(r)})
	if not codes:
		return rows, columns

	images = {
		d.name: d.image
		for d in frappe.get_all(
			"Item", filters={"name": ["in", codes]}, fields=["name", "image"]
		)
	}

	# Jo code item name se match nahi hue, unhe item_name se try karo
	missing = [c for c in codes if c not in images]
	if missing:
		for d in frappe.get_all(
			"Item", filters={"item_name": ["in", missing]}, fields=["item_name", "image"]
		):
			images.setdefault(d.item_name, d.image)

	for r in rows:
		img = images.get(code_of(r)) or ""
		if is_dict:
			r["image"] = img
		else:
			r.append(img)

	columns = list(columns) + [
		{"fieldname": "image", "label": "Image", "fieldtype": "Data"}
	]

	return rows, columns
EXPORT_CHARTS = [
    # (label, report name)
    ("Sales Trend", "Sales Trend"),
    ("Sales Progress", "Sales Progress"),
    ("Top Selling Items", "Top Selling Items 1"),
    ("Least Selling Items", "Least Selling Items"),
    ("Sales vs Stock", "Sales vs Stock"),
]


def _export_filters(label, from_date, to_date, company, view_type):
    is_amt = view_type in ("amt", "amount")

    filters = {
        "from_date": from_date,
        "to_date": to_date,
        "company": company,
    }

    if label in ("Sales Trend", "Sales Progress"):
        filters["view_type"] = "amt" if is_amt else "qty"
    else:
        filters["metric"] = "amt" if is_amt else "qty"

    return filters


@frappe.whitelist()
def get_counter_wise_export_data(from_date, to_date, view_type="qty", company=None):
    """
    Get export data for all charts in the dashboard for the given date range and view type.

    Returns:
    {
        "<company>": {
            "<chart label>": {"columns": [...], "rows": [...]}
        }
    }
    """
    from frappe.desk.query_report import run

    permitted = frappe.get_list("Company", pluck="name")

    if company:
        if company not in permitted:
            frappe.throw(_("Not permitted for company {0}").format(company), frappe.PermissionError)
        companies = [company]
    else:
        companies = permitted

    output = {}

    for comp in companies:
        company_data = {}

        for label, report_name in EXPORT_CHARTS:
            try:
                res = run(
                    report_name,
                    filters=_export_filters(label, from_date, to_date, comp, view_type),
                    ignore_prepared_report=1,
                )
            except Exception:
                frappe.log_error(
                    frappe.get_traceback(),
                    "Dashboard export failed: {0} / {1}".format(label, comp),
                )
                continue

            # rows = res.get("result") or []
            # if rows:
            #     company_data[label] = {
            #         "columns": res.get("columns") or [],
            #         "rows": rows,
            #     }

            rows = res.get("result") or []
            columns = res.get("columns") or []

            if label == "Sales vs Stock":
                rows, columns = _attach_item_images(rows, columns)

            if rows:
                company_data[label] = {
					"columns": columns,
					"rows": rows,
				}

        if company_data:
            output[comp] = company_data

    return output

LETTER_HEAD_NAME = "TZU Letterhead"
LETTERHEAD_IMAGE_URL = "/assets/franchise_erp/images/tzu_letterhead.png"

LETTERHEAD_HTML = f"""
<div style="padding-bottom:40px;">
  <img src="{LETTERHEAD_IMAGE_URL}"
       alt="TZU Lifestyle Private Limited"
       style="display:block; width:100%; max-width:720px; height:auto; margin:0 auto;">
</div>
"""


def create_or_update_letterhead():
    if frappe.db.exists("Letter Head", LETTER_HEAD_NAME):
        doc = frappe.get_doc("Letter Head", LETTER_HEAD_NAME)
    else:
        doc = frappe.new_doc("Letter Head")
        doc.letter_head_name = LETTER_HEAD_NAME

    doc.source = "HTML"
    doc.content = LETTERHEAD_HTML
    doc.is_default = 1
    doc.disabled = 0
    doc.save(ignore_permissions=True)

    
    frappe.db.sql(
        "update `tabLetter Head` set is_default = 0 where name != %s",
        LETTER_HEAD_NAME,
    )
    frappe.db.commit()


import frappe
from frappe.utils import get_datetime, now_datetime


def on_checkin(doc, method=None):
    if not frappe.db.get_single_value(
        "TZU Setting", "send_checkin_checkout_message_to_whatsapp_group"
    ):
        return

    
    if get_datetime(doc.time).date() != now_datetime().date():
        return

    emp = frappe.db.get_value(
        "Employee", doc.employee,
        ["custom_employee_category", "custom_whatsapp_group_id__name"], as_dict=True,
    )

    
    if not emp or emp.custom_employee_category != "SIS Staff":
        return

    if not emp.custom_whatsapp_group_id__name:
        return

    frappe.enqueue(
        "franchise_erp.api.send_checkin_message",
        checkin=doc.name,
        enqueue_after_commit=True,
    )


def send_checkin_message(checkin):
    doc = frappe.get_doc("Employee Checkin", checkin)
    emp = frappe.db.get_value(
        "Employee", doc.employee,
        ["employee_name", "custom_whatsapp_group_id__name"], as_dict=True,
    )

    label = "Check-In" if doc.log_type == "IN" else "Check-Out"
    when = get_datetime(doc.time).strftime("%d %b, %Y %I:%M %p")

    lines = [
        f"Doer Name: {emp.employee_name} ({doc.employee})",
        f"{label} Date & Time: {when}",
    ]

    lat, lng = doc.get("latitude"), doc.get("longitude")

    # Fallback: take coordinates from the Location named in device_id
    if not (lat and lng) and doc.device_id:
        loc = frappe.db.get_value(
            "Location", doc.device_id, ["latitude", "longitude"], as_dict=True
        )
        if loc:
            lat, lng = loc.latitude, loc.longitude
    if lat and lng:
        lines += ["", f"Google Location: https://www.google.com/maps/?q={lat},{lng}&marker={lat},{lng}"]

    try:
        send_to_group(emp.custom_whatsapp_group_id__name, "\n".join(lines))
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Checkin WhatsApp message failed")


def send_to_group(group, text):
    from franchise_erp.send_whatsapp_notification import send_checkin_group_message
    send_checkin_group_message(group, text)