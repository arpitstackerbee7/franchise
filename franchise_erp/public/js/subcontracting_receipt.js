
let scan_in_progress = false;

frappe.ui.form.on("Subcontracting Receipt", {
    refresh(frm) {

        // sirf submitted document ke liye
        if (frm.doc.docstatus !== 1 || !frm.doc.supplier) return;

        // Supplier master se custom_gate_out_applicable check
        frappe.db.get_value(
            "Supplier",
            frm.doc.supplier,
            "custom_gate_out_applicable",
            (r) => {
                if (r && r.custom_gate_out_applicable) {
                    frm.add_custom_button(
                        __("Incoming Logistics"),
                        () => {
                            frappe.call({
                                method: "franchise_erp.custom.subcontracting_receipt.create_incoming_logistics_from_scr",
                                args: {
                                    subcontracting_receipt: frm.doc.name
                                },
                                callback: function (res) {
                                    if (res.message) {
                                        const doc = frappe.model.sync(res.message)[0];
                                        frappe.set_route("Form", doc.doctype, doc.name);
                                    }
                                }
                            });
                        },
                        __("Create")
                    );
                }
            }
        );
        (frm.doc.items || []).forEach(row => {
            toggle_qty_editable(frm, row.doctype, row.name, row.is_batch_item);
        });
        frm.disable_rename = true;

        // Remove pencil icon
        $(".page-title .editable-title").css("pointer-events", "none");
        calculate_total_service_cost(frm);
        if (frm.doc.docstatus !== 1) return;

		// frm.add_custom_button(__("Fabric Wastage Register"), function () {

		// 	frappe.new_doc("Fabric Wastage Register", {
		// 		subcontracting_receipt: frm.doc.name,
		// 		company: frm.doc.company,
		// 		supplier: frm.doc.supplier,
		// 		warehouse: frm.doc.supplier_warehouse
		// 	});

		// }, __("Create"));
    },
    onload(frm) {
        if (frm.is_new() && !frm.doc.amended_from) {
            frappe.after_ajax(() => {
                if (frm.doc.items) {
                    // frm.doc.items.forEach(function (row) {
                    //     row.received_qty = 0;
                    //     row.qty = 0;
                    // });
                     frm.doc.items.forEach(function (row) {
                        // Do not wipe quantities of rows fetched from a Subcontracting Order
                        if (row.subcontracting_order) return;
                        row.received_qty = 0;
                        row.qty = 0;
                    });
                    frm.refresh_field("items");
                }
            });

        }
        frm.fields_dict.items.grid.get_field('custom_gate_entry').get_query = function () {
            return {
                query: "franchise_erp.custom.subcontracting_receipt.get_available_gate_entries"
            };
        };
    },
    custom_scan_barcode: async function (frm) {

        if (scan_in_progress) return;

        let scanned_value = frm.doc.custom_scan_barcode;

        if (!scanned_value) return;

        scanned_value = scanned_value.replace(/\n/g, "").trim();

        if (!scanned_value) return;

        scan_in_progress = true;

        try {

            // -------------------------
            // DUPLICATE SERIAL CHECK
            // -------------------------
            for (let row of (frm.doc.items || [])) {

                if (row.serial_no) {

                    let serials = row.serial_no.split("\n").map(s => s.trim());

                    if (serials.includes(scanned_value)) {
                        frappe.throw(`Serial No <b>${scanned_value}</b> already scanned`);
                    }
                }
            }

            // -------------------------
            // CHECK ITEM BARCODE
            // -------------------------

            let item_res = await frappe.call({
                method: "franchise_erp.custom.subcontracting_receipt.get_item_by_barcode",
                args: { barcode: scanned_value }
            });

            if (item_res.message && item_res.message.item_code) {

                let item_code = item_res.message.item_code;

                let row = (frm.doc.items || []).find(d => d.item_code === item_code);

                if (!row) {

                    row = frm.add_child("items");

                    await frappe.model.set_value(row.doctype, row.name, "item_code", item_code);

                    await frappe.model.set_value(row.doctype, row.name, "qty", 0);
                }

                await increase_qty(frm, row);

                frm.refresh_field("items");

                clear_barcode_field(frm);

                scan_in_progress = false;

                return;
            }


            // -------------------------
            // SERIAL VALIDATION
            // -------------------------

            let po_items = (frm.doc.items || [])
                .filter(d => d.purchase_order_item)
                .map(d => d.purchase_order_item);

            if (!po_items.length) {
                frappe.throw("No Purchase Order linked in items");
            }

            let serial_res = await frappe.call({
                method: "franchise_erp.custom.subcontracting_receipt.validate_po_serial",
                args: {
                    scanned_serial: scanned_value,
                    po_items
                }
            });

            if (!serial_res.message) {
                frappe.throw("Invalid Serial No");
            }

            let { purchase_order_item } = serial_res.message;

            let row = frm.doc.items.find(
                d => d.purchase_order_item === purchase_order_item
            );

            if (!row) {
                frappe.throw("Matching GRN item row not found");
            }

            // -------------------------
            // ADD SERIAL
            // -------------------------

            let serials = row.serial_no
                ? row.serial_no.split("\n").map(s => s.trim())
                : [];

            serials.push(scanned_value);

            await frappe.model.set_value(
                row.doctype,
                row.name,
                "serial_no",
                serials.join("\n")
            );

            // -------------------------
            // UPDATE QTY BASED ON SERIAL COUNT
            // -------------------------

            await frappe.model.set_value(
                row.doctype,
                row.name,
                "qty",
                serials.length
            );

            await frappe.model.set_value(
                row.doctype,
                row.name,
                "received_qty",
                serials.length
            );

            frm.refresh_field("items");

            update_total_qty(frm);

        }

        catch (e) {

            frappe.msgprint(e.message);

        }

        finally {

            clear_barcode_field(frm);

            scan_in_progress = false;

        }

    }
});




async function increase_qty(frm, row) {

    let res = await frappe.call({
        method: "franchise_erp.custom.subcontracting_receipt.get_po_item_qty",
        args: {
            po_item: row.purchase_order_item
        }
    });

    let po_qty = res.message || 0;

    let current_qty = row.qty || 0;

    if (current_qty + 1 > po_qty) {

        frappe.throw(
            `You cannot scan more than PO Qty (${po_qty}) for Item <b>${row.item_code}</b>`
        );
    }

    await frappe.model.set_value(
        row.doctype,
        row.name,
        "qty",
        current_qty + 1
    );

}

function clear_barcode_field(frm) {

    frm.set_value("custom_scan_barcode", "");

    setTimeout(() => {

        if (frm.fields_dict.custom_scan_barcode) {
            frm.fields_dict.custom_scan_barcode.$input.focus();
        }

    }, 100);

}

function update_total_qty(frm) {

    let total = 0;

    (frm.doc.items || []).forEach(row => {
        total += row.qty || 0;
    });

    frm.set_value("total_qty", total);

}


//By Jaya
frappe.ui.form.on("Subcontracting Receipt Item", {
    async item_code(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if (!row.item_code) return;

        // Fetch batch flag from Item
        let r = await frappe.db.get_value("Item", row.item_code, "has_batch_no");
        let is_batch = r.message && r.message.has_batch_no ? 1 : 0;

        // Set custom field
        frappe.model.set_value(cdt, cdn, "is_batch_item", is_batch);

        // Apply editable / read-only logic
        toggle_qty_editable(frm, cdt, cdn, is_batch);
    },
    service_cost_per_qty: function (frm) {
        calculate_total_service_cost(frm);
    },

    qty: function (frm) {
        calculate_total_service_cost(frm);
    },

    items_add: function (frm) {
        calculate_total_service_cost(frm);
    },

    items_remove: function (frm) {
        calculate_total_service_cost(frm);
    }
});

function calculate_total_service_cost(frm) {
    let total = 0;

    (frm.doc.items || []).forEach(function (row) {
        total += flt(row.service_cost_per_qty || 0) * flt(row.qty || 0);
    });

    frm.set_value("custom_total_service_cost", total);
}


function toggle_qty_editable(frm, cdt, cdn, is_batch) {
    // Grid-level control (important)
    frm.fields_dict["items"].grid.update_docfield_property(
        "qty",
        "read_only",
        is_batch ? 0 : 1
    );
}

frappe.ui.form.on("Subcontracting Receipt", {
    onload(frm) { apply_total_tax_base(frm); },
    refresh(frm) { apply_total_tax_base(frm); },
});

function set_service_cost_tax(frm) {
    if (frm.doc.docstatus !== 0) return;

    let base = 0;
    let items_total = 0;
    (frm.doc.items || []).forEach(row => {
        base += flt(row.service_cost_per_qty) * flt(row.qty);
        items_total += flt(row.amount);
    });
    items_total = items_total || flt(frm.doc.total);

    let total_taxes = 0;
    let calc_total = base;
    let display_total = base;

    (frm.doc.taxes || []).forEach(tax => {
        let rate = flt(tax.rate);

        if (!rate) {
            try {
                const rates = Object.values(JSON.parse(tax.item_wise_tax_rates || "{}"))
                    .map(r => flt(r))
                    .filter(r => r);
                if (rates.length) rate = rates[0];
            } catch (e) {}
        }

        let amount = 0;
        if (tax.charge_type === "On Previous Row Total") {
            amount = calc_total * rate / 100;
        } else {
            amount = base * rate / 100;
        }

        tax.tax_amount = amount;
        tax.base_tax_amount = amount;
        calc_total += amount;
        display_total += amount;
        tax.base_total = display_total;
        tax.total = display_total;
        total_taxes += amount;
    });

    frm.doc.custom_total_service_cost = base;
    frm.doc.total_taxes = total_taxes;
    frm.doc.base_grand_total = base + total_taxes;

    frm.refresh_field("taxes");
    frm.refresh_field("custom_total_service_cost");
    frm.refresh_field("total_taxes");
    frm.refresh_field("base_grand_total");
}

function apply_total_tax_base(frm) {
    let tries = 0;
    const timer = setInterval(() => {
        tries++;
        const tc = frm.taxes_controller;

        if (tc) {
            clearInterval(timer);

            // Total column original rahe
            tc.calculate_total_taxable_value = function () {
                return flt(this.frm.doc.total);
            };

            // Controller ke tax calculation ke turant baad service cost wala tax lagao
            if (!tc.__service_cost_patched) {
                const original_update = tc.update_tax_amount.bind(tc);
                tc.update_tax_amount = function (...args) {
                    const result = original_update(...args);
                    set_service_cost_tax(this.frm);
                    return result;
                };
                tc.__service_cost_patched = true;
            }

            set_service_cost_tax(frm);
            setTimeout(() => set_service_cost_tax(frm), 500);

        } else if (tries > 20) {
            clearInterval(timer);
        }
    }, 100);
}

frappe.ui.form.on("Subcontracting Receipt Item", {
    qty(frm) {
        setTimeout(() => set_service_cost_tax(frm), 300);
    },
    service_cost_per_qty(frm) {
        setTimeout(() => set_service_cost_tax(frm), 300);
    },
    items_remove(frm) {
        setTimeout(() => set_service_cost_tax(frm), 300);
    },
});