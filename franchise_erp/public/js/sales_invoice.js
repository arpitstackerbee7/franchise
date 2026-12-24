(function () {

    const original_show_alert = frappe.show_alert;

    frappe.show_alert = function (opts) {

        let msg = typeof opts === "string" ? opts : opts?.message || "";

        // 🚫 BLOCK ONLY SCAN RELATED ALERTS
        if (
            msg.includes("Qty increased") ||
            msg.includes("Row #") ||
            msg.includes("desk-alert")
        ) {
            return; // ❌ STOP UI + STOP QUEUE
        }

        return original_show_alert.apply(this, arguments);
    };

})();

/*************************************************
 * SALES INVOICE – ULTRA OPTIMIZED CLIENT SCRIPT
 *************************************************/

/* =====================================================
   🔥 GLOBAL CACHE + BATCH SYSTEM
===================================================== */

let ITEM_CACHE = {};
let ITEM_FETCH_QUEUE = new Set();
let FETCH_TIMER = null;
let QTY_TIMER = null;

/* =====================================================
   MAIN FORM EVENTS
===================================================== */

frappe.ui.form.on("Sales Invoice", {
    custom_disable_update_stock: function(frm) {
        if (frm.doc.custom_disable_update_stock) {
            frm.set_value('update_stock', 0);
        } else {
            frm.set_value('update_stock', 1);
        }
    },
    refresh(frm) {
        frm.set_df_property("title", "read_only", 1);

                // Custom Return Stock Recovery Button
        if (
            frm.doc.docstatus === 1 &&
            frm.doc.is_return === 1
        ) {
            frappe.db.get_single_value(
                "TZU Setting",
                "recover_stock"
            ).then((enabled) => {

                if (enabled) {
                    frm.add_custom_button(
                        __("Update Return Stock"),
                        function () {
                            frappe.confirm(
                                __("Recover missing stock for this Return Invoice?"),
                                function () {
                                    frappe.call({
                                        method: "franchise_erp.stock_recovery.recover_return_stock",
                                        args: {
                                            sales_invoice: frm.doc.name
                                        },
                                        freeze: true,
                                        freeze_message: __("Recovering Return Stock..."),
                                        callback: function (r) {
                                            if (!r.exc && r.message) {
                                                frappe.msgprint({
                                                    title: __("Return Stock Recovery"),
                                                    indicator: "green",
                                                    message: `
                                                        Recovered: ${r.message.recovered_count}<br>
                                                        Skipped: ${r.message.skipped_count}
                                                    `
                                                });
                                                frm.reload_doc();
                                            }
                                        }
                                    });
                                }
                            );
                        },
                        __("Actions")
                    );
                }
            });

            if (frappe.user_roles.includes("System Manager")) {
                frappe.db.get_single_value(
                    "TZU Setting",
                    "missing_serial_no_ledger_entry"
                ).then((backfill_enabled) => {
                    if (!backfill_enabled) return;
                        const download_backfill_csv = (si_name, stage, records) => {
                            const rows = records || [];
                            const headers = [
                                "sales_invoice",
                                "posting_date",
                                "item_code",
                                "warehouse",
                                "serial_no",
                                "action",
                                "preserve_current_status",
                                "current_status",
                                "current_warehouse",
                                "current_company",
                                "valuation_rate",
                                "reason"
                            ];
                            const escape_csv = (val) => {
                                const s = val === null || val === undefined ? "" : String(val);
                                return `"${s.replace(/"/g, '""')}"`;
                            };
                            const csv = [
                                headers.join(","),
                                ...rows.map((row) => headers.map((h) => escape_csv(row[h])).join(","))
                            ].join("\n");
                            const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
                            const url = URL.createObjectURL(blob);
                            const safeName = (si_name || "sales_invoice").replace(/[\\/]/g, "_");
                            const a = document.createElement("a");
                            a.href = url;
                            a.download = `serial_ledger_backfill_${safeName}_${stage}.csv`;
                            document.body.appendChild(a);
                            a.click();
                            document.body.removeChild(a);
                            URL.revokeObjectURL(url);
                        };

                        const show_backfill_dialog = ({ title, html, records, stage, can_apply, on_apply }) => {
                            const d = new frappe.ui.Dialog({
                                title: __(title),
                                fields: [
                                    { fieldtype: "HTML", fieldname: "summary_html" }
                                ]
                            });
                            const downloadBtnId = `btn-dl-${frappe.utils.get_random(8)}`;
                            d.fields_dict.summary_html.$wrapper.html(`
                                ${html}
                                <div style="margin-top: 12px;">
                                    <button type="button" class="btn btn-default btn-sm" id="${downloadBtnId}">
                                        ${__("Download CSV")} (${(records || []).length})
                                    </button>
                                </div>
                            `);
                            d.fields_dict.summary_html.$wrapper.find(`#${downloadBtnId}`).on("click", function () {
                                download_backfill_csv(frm.doc.name, stage, records);
                            });
                            if (can_apply && on_apply) {
                                d.set_primary_action(__("Yes, Apply Backfill"), function () {
                                    d.hide();
                                    on_apply();
                                });
                            } else {
                                d.set_primary_action(__("Close"), function () {
                                    d.hide();
                                });
                            }
                            d.show();
                        };

                        frm.add_custom_button(
                            __("Backfill Serial Ledger"),
                            function () {
                                frappe.call({
                                    method: "franchise_erp.serial_ledger_backfill.backfill_serial_ledger",
                                    args: {
                                        sales_invoice: frm.doc.name,
                                        dry_run: 1
                                    },
                                    freeze: true,
                                    freeze_message: __("Checking Serial No Ledger..."),
                                    callback: function (r) {
                                        if (r.exc || !r.message) return;
                                        const d = r.message;
                                        const breakdown = Object.entries(d.skipped_breakdown || {})
                                            .map(([k, v]) => `<li>${k}: <b>${v}</b></li>`)
                                            .join("");
                                        const summaryHtml = `
                                            <div>
                                                <p><b>Dry Run Preview (No data changed yet)</b></p>
                                                <p>Will Insert (Missing Ledger Entries): <b>${d.to_insert_count}</b></p>
                                                <p>Will Preserve Current Status (Moved/Delivered Later): <b>${d.preserve_status_count}</b></p>
                                                <p>Will Skip: <b>${d.skipped_count}</b></p>
                                                ${breakdown ? `<ul>${breakdown}</ul>` : ""}
                                                <p>Errors: <b>${d.error_count}</b></p>
                                            </div>
                                        `;

                                        const canApply = Boolean(d.to_insert_count && !d.error_count);
                                        show_backfill_dialog({
                                            title: "Backfill Serial Ledger Preview",
                                            html: summaryHtml + (canApply ? "<p><b>Apply this backfill now?</b></p>" : ""),
                                            records: d.records || [],
                                            stage: "preview",
                                            can_apply: canApply,
                                            on_apply: function () {
                                                frappe.call({
                                                    method: "franchise_erp.serial_ledger_backfill.backfill_serial_ledger",
                                                    args: {
                                                        sales_invoice: frm.doc.name,
                                                        dry_run: 0
                                                    },
                                                    freeze: true,
                                                    freeze_message: __("Updating Serial No Ledger..."),
                                                    callback: function (res) {
                                                        if (!res.exc && res.message) {
                                                            const done = res.message;
                                                            show_backfill_dialog({
                                                                title: "Backfill Serial Ledger Completed",
                                                                html: `
                                                                    <div>
                                                                        <p>Inserted: <b>${done.inserted_count}</b></p>
                                                                        <p>Preserved Status: <b>${done.preserve_status_count}</b></p>
                                                                        <p>Skipped: <b>${done.skipped_count}</b></p>
                                                                    </div>
                                                                `,
                                                                records: done.records || [],
                                                                stage: "completed",
                                                                can_apply: false
                                                            });
                                                            frm.reload_doc();
                                                        }
                                                    }
                                                });
                                            }
                                        });
                                    }
                                });
                            },
                            __("Actions")
                        );
                });
            }
        }
        if (frm.doc.custom_bulk_sales_return) {
            frm.set_df_property("return_against", "hidden", 1);
        }
        handle_inter_company_grn(frm);
        toggle_incoming_logistic_button(frm);
        toggle_outgoing_logistics_button(frm);

        frm.__export_button_added = false;
        add_export_button(frm);
        check_delivery_note(frm);
        // Default warehouse (only once)
        if (!frm.is_new() || !frm.doc.company || frm.doc.set_warehouse) return;

        frappe.db.get_value("SIS Configuration",
            { company: frm.doc.company },
            "warehouse"
        ).then(r => {
            if (r.message?.warehouse) {
                frm.set_value("set_warehouse", r.message.warehouse);
            }
        });

        $(document).on('shown.bs.modal', function (e) {

            let dialog = e.target;

            // ✅ ensure correct dialog (Delivery Note)
            if (!dialog.querySelector('.modal-title')?.innerText.includes("Delivery Note")) {
                return;
            }

            let customer_input = dialog.querySelector('[data-fieldname="customer"] input');
            if (!customer_input) return;

            // 🧹 clear filters
            let clear_btn = dialog.querySelector(".btn.clear-filters");
            if (clear_btn) clear_btn.click();

            // 🎯 set customer
            if (frm.doc.customer) {
                setTimeout(() => {
                    customer_input.value = frm.doc.customer;
                    customer_input.dispatchEvent(new Event("input"));
                    customer_input.dispatchEvent(new Event("change"));
                }, 100);
            }

            // 🔥 REMOVE already invoiced DN
           setTimeout(() => {

                frappe.call({
                    method: "franchise_erp.api.get_used_delivery_notes",
                    callback: function (r) {

                        let used_dns = (r.message || []).map(d => d.delivery_note);

                        let rows = dialog.querySelectorAll(".list-item-container");

                        rows.forEach(row => {
                            let dn_name = row.getAttribute("data-item-name");

                            if (used_dns.includes(dn_name)) {
                                row.style.display = "none";   // बेहतर than remove
                            }
                        });

                    }
                });

            }, 1000);

        });
        make_total_qty_bold(frm);
        
    },
    update_stock: function(frm) {
        if (frm.doc.custom_disable_update_stock && frm.doc.update_stock) {
            frm.set_value('update_stock', 0);
        }
    },
    on_submit(frm) {
        // ✅ ensure button appears immediately after submit
        toggle_outgoing_logistics_button(frm);
    },
    items_add(frm) {
        check_delivery_note(frm);
    },
    onload(frm) {
        frm.__disable_scan_alerts = true;
        make_total_qty_bold(frm);

        if (!frm.doc.is_return) return;

        frm.set_query("custom_gate_entry", function () {
            return {
                query: "franchise_erp.custom.sales_invoice.get_available_gate_entries_sales"
            };
        });
    },

    customer(frm) {
        // frm.set_value("payment_terms_template", "");
        // setTimeout(() => set_custom_due_date(frm), 300);
         if (frm.doc.payment_terms_template) {
            frm.set_value("payment_terms_template", "");
        }

        setTimeout(() => {
            set_custom_due_date(frm);
        }, 500);
    },

    posting_date(frm) {
        calculate_due_date(frm);
    },

    // is_return(frm) {
    //     if (frm.doc.is_return) make_items_negative(frm);
    // },

    validate(frm) {
        handle_sis_calculation(frm);
        check_delivery_note(frm);
        // check_duplicate_serials(frm);
    },
    scan_barcode(frm) {

        if (!frm.doc.scan_barcode) return;

        let barcode = (frm.doc.scan_barcode || "").trim();
        let now = Date.now();

        if (
            window.__last_barcode === barcode &&
            (now - window.__last_barcode_time) < 500
        ) {
            frm.set_value("scan_barcode", "");
            return;
        }

        window.__last_barcode = barcode;
        window.__last_barcode_time = now;

        frm.__barcode_scanning = true;

        setTimeout(() => {
            frm.__barcode_scanning = false;
        }, 500);
    }
});

/* =====================================================
   ITEM EVENTS (🔥 OPTIMIZED)
===================================================== */

frappe.ui.form.on("Sales Invoice Item", {

    item_code(frm, cdt, cdn) {

        let row = locals[cdt][cdn];
        if (!row.item_code) return;
        frappe.db.get_value("Item", row.item_code, [
        "custom_count_of_pcs",
        "custom_top_fabrics",
        "custom_bottom_fabric",
        "custom_dupatta_fabric",
        ]).then(r => {

        if (!r.message) return;

        frappe.model.set_value(cdt, cdn, "custom_count_of_pcs", r.message.custom_count_of_pcs);
        frappe.model.set_value(cdt, cdn, "custom_top_fabric", r.message.custom_top_fabrics);
        frappe.model.set_value(cdt, cdn, "custom_bottom_fabric", r.message.custom_bottom_fabric);
        frappe.model.set_value(cdt, cdn, "custom_dupatta_fabric", r.message.custom_dupatta_fabric);
        
        frappe.db.get_value(
            "Item Price",
          {
                item_code: row.item_code,
                price_list: "MRP"
          },
          "price_list_rate"
      ).then(res => {
          frappe.model.set_value(
              cdt,
              cdn,
              "custom_mrp",
              res.message ? res.message.price_list_rate : 0
          );
      });

    });

        // 🔥 Add to queue instead of API call
        ITEM_FETCH_QUEUE.add(row.item_code);

        clearTimeout(FETCH_TIMER);

        FETCH_TIMER = setTimeout(() => {
            fetch_items_bulk(frm);
        }, 250);
        apply_discount_hide(frm, cdt, cdn);
    },

    // qty(frm, cdt, cdn) {

    //     if (!frm.doc.is_return) return;

    //     let row = locals[cdt][cdn];
    //     if (row.qty > 0) {
    //         frappe.model.set_value(cdt, cdn, "qty", -Math.abs(row.qty));
    //     }
    // },
    delivery_note(frm, cdt, cdn) {
        check_delivery_note(frm);
    },

    dn_detail(frm, cdt, cdn) {
        check_delivery_note(frm);
    },

    serial_no(frm, cdt, cdn) {

        let row = locals[cdt][cdn];

        if (!row.serial_no) return;

        // 🔥 REMOVE DUPLICATES
        let serials = row.serial_no
            .split("\n")
            .map(s => s.trim())
            .filter(Boolean);

        // unique
        serials = [...new Set(serials)];

        // update
        frappe.model.set_value(
            cdt,
            cdn,
            "serial_no",
            serials.join("\n")
        );

        // qty sync
        frappe.model.set_value(
            cdt,
            cdn,
            "qty",
            serials.length
        );
    },
});

/* =====================================================
   🔥 BULK FETCH (MAIN FIX)
===================================================== */

function fetch_items_bulk(frm) {

    if (!ITEM_FETCH_QUEUE.size) return;

    let items = Array.from(ITEM_FETCH_QUEUE);
    ITEM_FETCH_QUEUE.clear();

    frappe.call({
        method: "frappe.client.get_list",
        args: {
            doctype: "Item",
            filters: { name: ["in", items] },
            fields: [
                "name",
                "custom_barcode_code",
                "custom_colour_name",
                "custom_size",
                "custom_departments"
            ],
            limit_page_length: items.length
        },
        callback(r) {

            (r.message || []).forEach(d => {
                ITEM_CACHE[d.name] = d;
            });

            apply_item_data(frm);
        }
    });
}

/* =====================================================
   APPLY ITEM DATA (NO MULTIPLE CALLS)
===================================================== */

function apply_item_data(frm) {

    (frm.doc.items || []).forEach(row => {

        if (!row.item_code) return;

        let d = ITEM_CACHE[row.item_code];
        if (!d) return;

        frappe.model.set_value(row.doctype, row.name, "custom_style", d.custom_barcode_code);
        frappe.model.set_value(row.doctype, row.name, "custom_color", d.custom_colour_name);
        frappe.model.set_value(row.doctype, row.name, "custom_size", d.custom_size);
        frappe.model.set_value(row.doctype, row.name, "custom_department", d.custom_departments);
    });

    smart_refresh(frm);
}

/* =====================================================
   SMART REFRESH (NO LAG)
===================================================== */

function smart_refresh(frm) {

    if (frm.__refreshing) return;

    frm.__refreshing = true;

    setTimeout(() => {
        frm.refresh_field("items");
        frm.__refreshing = false;
    }, 150);
}

/* =====================================================
   SIS CALCULATION (ASYNC FIX)
===================================================== */

function handle_sis_calculation(frm) {

    if (!frm.doc.customer) return;

    (frm.doc.items || []).forEach(row => {

        let last_qty = flt(row.custom_last_sis_qty || 0);
        let current_qty = flt(row.qty || 0);

        if (current_qty <= last_qty || !row.rate) return;

        let delta = current_qty - last_qty;

        frappe.call({
            method: "franchise_erp.custom.sales_invoice.calculate_sis_values",
            args: {
                customer: frm.doc.customer,
                rate: row.rate
            },
            callback(r) {

                if (!r.message) return;

                let taxable = flt(r.message.taxable_value);
                row.amount = flt(row.amount || 0) + (taxable * delta);

                frappe.model.set_value(row.doctype, row.name, "custom_last_sis_qty", row.qty);
            }
        });
    });
}

/* =====================================================
   DUE DATE
===================================================== */

function set_custom_due_date(frm) {

    if (!frm.doc.customer || !frm.doc.posting_date) return;

    frappe.db.get_value("Customer", frm.doc.customer, "custom_credit_days")
        .then(r => {

            let days = cint(r.message?.custom_credit_days || 0);
            if (!days) return;

            frm.set_value(
                "due_date",
                frappe.datetime.add_days(frm.doc.posting_date, days)
            );
        });
}

/* =====================================================
   RETURN NEGATIVE
===================================================== */

// function make_items_negative(frm) {

//     (frm.doc.items || []).forEach(row => {

//         if (row.serial_no) {
//             let count = row.serial_no.split("\n").filter(s => s.trim()).length;
//             frappe.model.set_value(row.doctype, row.name, "qty", -Math.abs(count));
//         } else if (row.qty > 0) {
//             frappe.model.set_value(row.doctype, row.name, "qty", -Math.abs(row.qty));
//         }
//     });
// }

/* =====================================================
   BUTTONS (UNCHANGED – SAFE)
===================================================== */

function handle_inter_company_grn(frm) {

    if (frm.doc.docstatus !== 1 || !frm.doc.custom_outgoing_logistics_reference)
        return;

    frm.add_custom_button("Inter Company GRN", () => {

        frappe.call({
            method: "franchise_erp.custom.sales_invoice.create_inter_company_purchase_receipt",
            args: { sales_invoice: frm.doc.name },
            callback(r) {
                if (r.message) {
                    frappe.set_route("Form", "Purchase Receipt", r.message);
                }
            }
        });

    }, "Create");
}

function toggle_incoming_logistic_button(frm) {

    if (frm.doc.docstatus !== 1 || !frm.doc.is_return || !frm.doc.customer)
        return;

    frappe.db.get_value("Customer", frm.doc.customer, "custom_gate_in_applicable")
        .then(r => {

            if (!r.message?.custom_gate_in_applicable) return;

            frm.add_custom_button("Incoming Logistic", () => {

                frappe.new_doc("Incoming Logistics", {
                    sales_invoice: frm.doc.name,
                    consignor: frm.doc.customer
                });

            }, "Create");
        });
}

function toggle_outgoing_logistics_button(frm) {

    if (frm.doc.docstatus !== 1 || !frm.doc.customer)
        return;

    let ref = frm.doc.custom_outgoing_logistics_reference;

    if (ref) {

        frappe.db.get_value("Outgoing Logistics", ref, "docstatus")
            .then(r => {
                if (r.message?.docstatus === 1) return;
                add_outgoing_logistics_button(frm);
            });

    } else {
        add_outgoing_logistics_button(frm);
    }
}

/* =====================================================
   TOTAL QTY UI (DEBOUNCED)
===================================================== */

function make_total_qty_bold(frm) {

    clearTimeout(QTY_TIMER);

    QTY_TIMER = setTimeout(() => {

        if (frm.fields_dict.total_qty?.$wrapper) {
            frm.fields_dict.total_qty.$wrapper
                .find(".control-value")
                .css({
                    "font-weight": "bold",
                    "font-size": "18px",
                    "color": "rgb(99 175 244)"
                });
        }

    }, 250);
}


function add_export_button(frm) {

    if (frm.__export_button_added) return;
    frm.__export_button_added = true;

    frm.add_custom_button("Export Packing Excel", async () => {

        if (!frm.doc.items?.length) {
            frappe.msgprint("No items found to export.");
            return;
        }

        let item_codes = [
            ...new Set(frm.doc.items.map(i => i.item_code).filter(Boolean))
        ];

        try {
            frappe.dom.freeze("Preparing Excel...");

            let items = await get_items_in_chunks(item_codes);

            let item_map = {};
            (items || []).forEach(d => item_map[d.name] = d);

            generate_fixed_excel(frm, item_map);

        } catch (e) {
            console.error(e);
            frappe.msgprint("Excel generation failed");
        } finally {
            frappe.dom.unfreeze();
        }

    }, "Actions");
}
async function get_items_in_chunks(item_codes) {

    let all_items = [];
    let chunk_size = 100; // 🔥 increased (faster)

    for (let i = 0; i < item_codes.length; i += chunk_size) {

        let chunk = item_codes.slice(i, i + chunk_size);

        let res = await frappe.call({
            method: "frappe.client.get_list",
            args: {
                doctype: "Item",
                filters: { name: ["in", chunk] },
                fields: [
                    "name",
                    "custom_group_collection",
                    "custom_top_fabrics",
                    "custom_colour_name",
                    "custom_size",
                    "custom_barcode_code"
                ],
                limit_page_length: chunk.length
            }
        });

        all_items.push(...(res.message || []));
    }

    return all_items;
}
function generate_fixed_excel(frm, item_map) {

    let totalQty = 0;
    let totalAmt = 0;

    let rows = [];

    for (let item of (frm.doc.items || [])) {

        let m = item_map[item.item_code] || {};

        let qty = flt(item.qty);
        let amt = flt(item.amount);

        totalQty += qty;
        totalAmt += amt;

        rows.push(`
            <tr>
                <td>${frm.doc.name || ''}</td>
                <td>${frm.doc.posting_date || ''}</td>
                <td>${item.serial_no?.split('\n')[0] || ''}</td>
                <td>${item.gst_hsn_code || ''}</td>
                <td>${m.custom_barcode_code || ''}</td>
                <td>${m.custom_group_collection || ''}</td>
                <td>${m.custom_top_fabrics || ''}</td>
                <td>${m.custom_colour_name || ''}</td>
                <td>${m.custom_size || ''}</td>
                <td align="center">${qty}</td>
                <td align="right">${flt(item.price_list_rate)}</td>
                <td align="right">${amt.toFixed(2)}</td>
            </tr>
        `);
    }

    let html = `
        <table border="1">
            <tr>
                <th colspan="12" style="background:yellow;">
                    ${(frm.doc.customer_name || '').toUpperCase()} - PACKING SLIP
                </th>
            </tr>

            <tr>
                <th>Invoice</th><th>Date</th><th>Serial</th><th>HSN</th>
                <th>Style</th><th>Dept</th><th>Fabric</th>
                <th>Color</th><th>Size</th><th>Qty</th>
                <th>MRP</th><th>Amount</th>
            </tr>

            ${rows.join("")}

            <tr>
                <td colspan="9" align="right"><b>Total</b></td>
                <td>${totalQty}</td>
                <td></td>
                <td>${totalAmt.toFixed(2)}</td>
            </tr>
        </table>
    `;

    let blob = new Blob([html], { type: 'application/vnd.ms-excel' });

    let link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `${frm.doc.name}_Packing.xls`;

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}
// function add_outgoing_logistics_button(frm) {

//     // if (frm.__outgoing_btn_added) return;
//     if (frm.custom_buttons && frm.custom_buttons["Outgoing Logistics"]) return;
//     frm.__outgoing_btn_added = true;

//     frappe.db.get_value("Customer", frm.doc.customer,
//         "custom_outgoing_logistics_applicable"
//     ).then(r => {

//         if (!r.message?.custom_outgoing_logistics_applicable) return;

//         frm.add_custom_button("Outgoing Logistics", async () => {

//             let address_name =
//                 frm.doc.shipping_address_name ||
//                 frm.doc.customer_address;

//             if (!address_name) {
//                 frappe.msgprint("Address missing");
//                 return;
//             }

//             let addr = await frappe.db.get_value("Address",
//                 address_name,
//                 ["city", "custom_citytown"]
//             );

//             let city = addr.message?.custom_citytown || addr.message?.city || "";

//             frappe.new_doc("Outgoing Logistics", {}, doc => {

//                 doc.consignee = frm.doc.customer;
//                 doc.owner_site = frm.doc.company;
//                 doc.transporter = frm.doc.transporter;
//                 doc.stock_point = frm.doc.set_warehouse;
//                 doc.type = "Sales Invoice";
//                 doc.station_to = city;

//                 let row = frappe.model.add_child(doc, "references");
//                 row.source_doctype = "Sales Invoice";
//                 row.source_name = frm.doc.name;
//             });

//         }, "Create");

//     });
// }
async function add_outgoing_logistics_button(frm) {

    if (frm.doc.docstatus !== 1 || !frm.doc.customer) return;

    // prevent duplicate button
    if (frm.custom_buttons && frm.custom_buttons["Outgoing Logistics"]) return;

    let r = await frappe.db.get_value(
        "Customer",
        frm.doc.customer,
        "custom_outgoing_logistics_applicable"
    );

    if (!r.message?.custom_outgoing_logistics_applicable) return;

    frm.add_custom_button("Outgoing Logistics", async () => {

        let address_name =
            frm.doc.shipping_address_name ||
            frm.doc.customer_address;

        if (!address_name) {
            frappe.msgprint("Address missing");
            return;
        }

        let addr = await frappe.db.get_value(
            "Address",
            address_name,
            ["city", "custom_citytown"]
        );

        let city = addr.message?.custom_citytown || addr.message?.city || "";

        frappe.new_doc("Outgoing Logistics", {}, doc => {

            doc.consignee = frm.doc.customer;
            doc.owner_site = frm.doc.company;
            doc.transporter = frm.doc.transporter;
            doc.stock_point = frm.doc.set_warehouse;
            doc.type = "Sales Invoice";
            doc.station_to = city;

            let row = frappe.model.add_child(doc, "references");
            row.source_doctype = "Sales Invoice";
            row.source_name = frm.doc.name;
        });

    }, "Create");
}
let DISCOUNT_CACHE = {};

function apply_discount_hide(frm, cdt, cdn) {

    let row = locals[cdt][cdn];
    
    if (!row?.item_code) return;

    if (DISCOUNT_CACHE[row.item_code] !== undefined) {
        toggle_discount(frm, DISCOUNT_CACHE[row.item_code]);
        return;
    }

    frappe.db.get_value("Item", row.item_code, "custom_discount_not_allowed")
        .then(r => {

            let hide = r.message?.custom_discount_not_allowed == 1;

            DISCOUNT_CACHE[row.item_code] = hide;

            toggle_discount(frm, hide);
        });
}

function toggle_discount(frm, hide) {

    let fields = [
        "margin_type",
        "margin_rate_or_amount",
        "discount_percentage",
        "discount_amount",
        "distributed_discount_amount"
    ];

    fields.forEach(f => {
        frm.fields_dict.items.grid.update_docfield_property(f, "hidden", hide);
    });

    frm.refresh_field("items");
}
// function check_duplicate_serials(frm) {

//     let seen = new Set();

//     for (let row of (frm.doc.items || [])) {

//         if (!row.serial_no) continue;

//         let serials = row.serial_no.split("\n");

//         for (let s of serials) {

//             s = s.trim();
//             if (!s) continue;

//             if (seen.has(s)) {
//                 frappe.msgprint({
//                     title: "Duplicate Serial",
//                     message: `Duplicate Serial: ${s}`,
//                     indicator: "red"
//                 });
//                 return;
//             }

//             seen.add(s);
//         }
//     }
// }

function check_delivery_note(frm) {

    let has_dn = false;

    (frm.doc.items || []).forEach(row => {
        if (row.delivery_note || row.dn_detail) {
            has_dn = true;
        }
    });

    // 👉 Agar kisi bhi item me DN hai → Update Stock = 0
    if (has_dn) {
        if (frm.doc.update_stock) {
            frm.set_value('update_stock', 0);
        }
    }
}