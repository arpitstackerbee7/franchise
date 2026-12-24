app_name = "franchise_erp"
app_title = "Franchise Erp"
app_publisher = "Franchise Erp"
app_description = "Franchise Erp"
app_email = "admin@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []
# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "franchise_erp",
# 		"logo": "/assets/franchise_erp/logo.png",
# 		"title": "Franchise Erp",
# 		"route": "/franchise_erp",
# 		"has_permission": "franchise_erp.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# before_login

on_login = "franchise_erp.auth.check_session_limit"

on_session_creation = [
     
    "franchise_erp.custom.session_company.set_session_company_from_user",
    # "franchise_erp.login_one_machine.check_single_session"
     
]

# before_request = [
#     "franchise_erp.overrides.helpdesk_permissions.apply_helpdesk_permission_patch"
# ]


# before_job = [
#     "franchise_erp.custom.attendance_patch.load_patch"
# ]

# after_migrate = [
#     "franchise_erp.custom.attendance_patch.load_patch"
# ]

before_migrate = ["franchise_erp.overrides.migrate_hooks.pause_jobs_before_migrate"]

doc_events = {

    # apps/franchise_erp/franchise_erp/hooks.py

 
    # "*": {
    #     "before_validate": "franchise_erp.utils.fy_naming.short_fy_naming"
    # },
    "User Role Viewer": {
        "after_insert": "franchise_erp.franchise_erp.doctype.user_role_viewer.user_role_viewer.remove_user_roles",
        "on_update": "franchise_erp.franchise_erp.doctype.user_role_viewer.user_role_viewer.remove_user_roles"
    },
   "Purchase Invoice": {
        "on_submit": "franchise_erp.custom.purchase_invoice.update_gate_entry_purchase_invoice",
       "autoname": [
           "franchise_erp.utils.fy_naming.company_fy_autoname",
       ],
       "validate": [
                    "franchise_erp.custom.purchase_invoice.set_buffer_due_date",
                    "franchise_erp.custom.back_date_validation.validate_back_date",
                    # "franchise_erp.custom.purchase_invoice.sync_merged_discounts"
                    
                    ],
        "before_save": [  
            "franchise_erp.custom.purchase_invoice.sync_merged_discounts"
        ],
        "before_submit": "franchise_erp.custom.purchase_reciept.validate_purchase_invoice_return",
        # "before_insert": "franchise_erp.custom.purchase_invoice.set_spl_purchase_invoice_name"
    },
    "Journal Entry": {
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "validate": [
            "franchise_erp.custom.back_date_validation.validate_back_date",
],
        "on_submit": "franchise_erp.custom.processed_sales_invoice.process_journal_entry",
    },
   
   "Sales Invoice": {
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "before_cancel": "franchise_erp.pos_stock.before_cancel_consolidated_si",
        "validate":[
            # "franchise_erp.custom.promotional_scheme.apply_promotions",
                    # "franchise_erp.custom.sales_invoice.validate_overdue_invoice",
                    "franchise_erp.custom.back_date_validation.validate_back_date", 
                    "franchise_erp.custom.sales_invoice.validate_gate_entry_qty_on_sales_return", 
                    ],

        "before_save": [
            # "franchise_erp.custom.sales_invoice.apply_sis_pricing",
        # "franchise_erp.custom.sales_invoice.update_packed_items_serial_no",
        "franchise_erp.custom.sales_invoice.validate_item_from_so",
        "franchise_erp.custom.sales_invoice.validate_sales_invoice",
        ],
        "before_validate": [
            "franchise_erp.custom.sales_invoice.apply_sis_pricing",
            "franchise_erp.custom.sales_invoice.apply_sales_term",
            # "franchise_erp.custom.sales_invoice.validate_overdue_invoice",
            
            ],
        "before_submit": [
            "franchise_erp.custom.sales_invoice.validate_overdue_invoice",
        ],
        # "on_submit": (
        #     "franchise_erp.franchise_erp.doctype.bulk_sales_return."
        #     "bulk_sales_return.auto_submit_linked_delivery_note_return"
        # )
        # "on_submit": "franchise_erp.custom.sales_invoice.update_serial_no_mrp"

        "on_submit": [
        "franchise_erp.send_whatsapp_notification.send_packing_excel_on_submit",
        "franchise_erp.send_whatsapp_notification.send_invoice_pdf_on_submit",
    ],
    },
    "Purchase Order": {
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "validate": [
            "franchise_erp.custom.back_date_validation.validate_back_date",
           ],
        # "before_insert": "franchise_erp.custom.purchase_order.generate_serials_on_po_submit",
        "on_submit": ["franchise_erp.api.create_selling_price_from_po","franchise_erp.custom.purchase_order.generate_serials_on_po_submit"],
        "before_save": [
            "franchise_erp.custom.purchase_order.apply_purchase_term",
            ],
        "on_update": [
            "franchise_erp.send_whatsapp_notification.po_workflow_notification"
        ]
        # "on_change": "franchise_erp.api.on_change"
    },
    "Purchase Receipt": {
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "validate":[
            #"franchise_erp.event.purchase_receipt.validate_mandatory_links",
            "franchise_erp.custom.purchase_reciept.validate_item",
                    "franchise_erp.custom.back_date_validation.validate_back_date", 
                    "franchise_erp.custom.purchase_reciept.validate_gate_entry",
                    "franchise_erp.custom.purchase_reciept.validate_gate_entry_qty_on_grn"
                    ],
        "before_submit": "franchise_erp.event.purchase_receipt.validate_mandatory_links",
        "before_save": "franchise_erp.custom.purchase_reciept.assign_serials_from_po_on_submit",
        "on_submit": ["franchise_erp.custom.purchase_reciept.lock_serials_on_grn_submit",
                      "franchise_erp.custom.purchase_reciept.on_submit",
                       "franchise_erp.custom.purchase_reciept.fix_pr_totals",
                    #    "franchise_erp.custom.purchase_reciept.create_debit_note_from_pr"
                      ],

        "on_cancel": ["franchise_erp.custom.purchase_reciept.restore_serials_on_grn_cancel",
                       "franchise_erp.custom.purchase_reciept.on_cancel",
                       "franchise_erp.custom.purchase_reciept.clear_si_grn_flags",
                       ],
        "on_trash": "franchise_erp.custom.purchase_reciept.clear_si_grn_flags",        
    },

    "Material Request": {
    "validate": [
        "franchise_erp.custom.back_date_validation.validate_back_date",
    ]
},

    "Stock Reconciliation": {
    "validate": [
        "franchise_erp.custom.back_date_validation.validate_back_date",
    ]
},

    "Payroll Entry": {
    "validate": [
        "franchise_erp.custom.back_date_validation.validate_back_date",
    ]
},

   "Item": {
        "before_insert": "franchise_erp.custom.item_master.generate_item_code",
        # "after_insert": "franchise_erp.custom.item_master.create_item_barcode_once",
        "before_save": [
            "franchise_erp.custom.item_master.apply_tzu_setting",
            # "franchise_erp.custom.item_master.update_style_on_supplier_design_change",
            # "franchise_erp.custom.item_master.update_item_code_on_change",
            ],
        # "on_update" : "franchise_erp.custom.item_master.existing_item_price_update" #existing validation
        "validate": ["franchise_erp.custom.item_master.validate_and_merge_prices"],
        "after_insert": "franchise_erp.custom.item_master.update_child_item_codes",
        "on_update" : [
            "franchise_erp.custom.item_master.existing_item_price_update",
        ],
        
    },
    "Item Group": {
        "validate": ["franchise_erp.custom.item_group.validate_same_parent",
                     "franchise_erp.custom.item_group.validate_multiple_category_checks"],
        "autoname": "franchise_erp.custom.item_group.autoname"    
    },
    "Product Bundle":{
        "after_insert":"franchise_erp.custom.product_bundle.set_product_bundle_series"
    },
    "Payment Entry":{
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "before_submit":"franchise_erp.custom.cash_discount.apply_early_payment_discount",
        "on_cancel": "franchise_erp.custom.cash_discount.reverse_early_payment_discount",
        "validate": [
            "franchise_erp.custom.back_date_validation.validate_back_date",
            "franchise_erp.custom.cash_discount.validate_duplicate_cheque_no",
            "franchise_erp.custom.cash_discount.set_invoice_total"
            ]
    },
    "BOM": {
        "on_submit": "franchise_erp.custom.bom.create_subcontracting_bom"
    },
    "Customer": {
        "before_save": [
            "franchise_erp.custom.customer.before_save",
        ],
         "validate": "franchise_erp.custom.customer.validate_customer_counter_rules",
    },
    "Sales Order":{
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "before_validate": "franchise_erp.custom.sales_order.apply_sales_term",
    },
    "Item Price": {
        "validate": "franchise_erp.custom.item_price.validate_item_price",
        "on_update": "franchise_erp.custom.item_master.sync_item_price_to_custom_table",
        "after_insert": "franchise_erp.custom.item_master.sync_item_price_to_custom_table",
        "on_trash": "franchise_erp.custom.item_master.remove_item_price_from_custom_table"
    },

    "Delivery Note": {
        "validate": ["franchise_erp.custom.back_date_validation.validate_back_date",
                    "franchise_erp.custom.delivery_note.disable_eway_notification",
                    "franchise_erp.custom.delivery_note.apply_sales_person_rules",
                    "franchise_erp.custom.delivery_note.validate_internal_customer_credit",
                    # "franchise_erp.custom.delivery_note.apply_sis_pricing_delivery_note_for_stock_take",
                    # "franchise_erp.custom.delivery_note.apply_sis_pricing_delivery_note",
                    ],
        "before_validate" : [
            "franchise_erp.custom.delivery_note.apply_sis_pricing_delivery_note",
            #  "franchise_erp.custom.delivery_note.apply_sis_pricing_delivery_note_for_stock_take",
            
        ],
        "before_save": [
            "franchise_erp.custom.delivery_note_promotional_scheme.apply_promotions",
            "franchise_erp.custom.delivery_note.set_promo_group_id",
            "franchise_erp.custom.delivery_note.set_percent_off_promo_flags"
        ],
        # "before_naming": "franchise_erp.custom.delivery_note.set_delivery_note_name",        
        "before_insert": "franchise_erp.custom.delivery_note.set_dn_naming_series",
        
        "on_submit": "franchise_erp.custom.delivery_note.create_credit_note_from_dn",
        
        # "after_save": [
        #     # "franchise_erp.custom.delivery_note_promotional_scheme.apply_promotions",
        #     "franchise_erp.custom.delivery_note.set_promo_group_id",
        #     "franchise_erp.custom.delivery_note.set_percent_off_promo_flags"
        # ]
    },
    "Sales Person":{
        "validate": "franchise_erp.custom.sales_person.validate_unique_custom_user"
    },
"Stock Entry": {
    "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",

    "before_validate": [
        "franchise_erp.custom.subcontracting_order.set_tax_rows_on_net_total"
    ],

    "validate": [
        "franchise_erp.custom.back_date_validation.validate_back_date",
        "franchise_erp.custom.stock_entry.validate_intercompany_transfer",
        "franchise_erp.custom.stock_entry.validate_gate_entry_qty_on_transfer_in_stock_entry"
    ],

    "on_submit": [
            "franchise_erp.custom.stock_entry.on_submit_stock_entry",
            # "franchise_erp.custom.stock_entry.create_stock_settlement"
    ]
},
"Subcontracting Receipt": {
    "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
    "before_validate": "franchise_erp.custom.subcontracting_receipt.convert_tax_charge_types",
    

    "validate": [
        "franchise_erp.custom.back_date_validation.validate_back_date",
        "franchise_erp.custom.subcontracting_receipt.validate_gate_entry_qty_on_subcontracting",
        "franchise_erp.custom.job_work_po_validation.validate_scr_po_submitted",
        "franchise_erp.custom.subcontracting_receipt.recalculate_tax_on_service_cost",
    ],

    "before_save": [
        "franchise_erp.custom.subcontracting_receipt.recalculate_tax_on_service_cost",
    ],

    "before_submit": "franchise_erp.custom.subcontracting_receipt.assign_fifo_serials",

    "on_cancel": "franchise_erp.custom.subcontracting_receipt.restore_serials_on_cancel",
},
    "Leave Application":{
        "on_submit":[
        "franchise_erp.custom.leave_application.update_late_log_on_short_leave",
        "franchise_erp.custom.attendance_helpers.check_sandwich_on_leave_submit"
        ]
    },
    "Leave Type":{
        "validate": "franchise_erp.custom.leave_type.validate_only_one_short_leave"
    },
    "Employee Checkin":{
        "after_insert": [
        "franchise_erp.custom.employee_checkin.process_late_entry",
        "franchise_erp.custom.attendance.update_last_sync",
        "franchise_erp.custom.leave_application.update_attendance_on_checkin",
        "franchise_erp.api.on_checkin",
    ],
    "validate": "franchise_erp.overrides.employee_checkin.fix_shift_for_paired_checkin",
    },
    "Salary Component":{
        "validate": "franchise_erp.custom.salary_component.validate_short_leave_component"
    },
    "Salary Slip": {
    "before_validate": [
        "franchise_erp.custom.salary_slip.apply_leave_rule_deductions"
    ],
    "validate": [
        "franchise_erp.custom.salary_slip.apply_payment_days_adjustment"
    ],
    "on_submit": "franchise_erp.custom.salary_slip.apply_leave_rule_deductions"
    },

    "Subcontracting Order": {
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "before_validate": "franchise_erp.custom.subcontracting_order.set_tax_rows_on_net_total",
        "validate": "franchise_erp.custom.job_work_po_validation.validate_sco_po_submitted",
    },
    "Supplier": {
        "after_insert": "franchise_erp.custom.supplier.create_supplier_warehouse",
        "on_update": "franchise_erp.custom.supplier.create_supplier_warehouse"
    },
    "Shipment": {
        "validate": "franchise_erp.custom.shipment.fix_address_issue"
    },
    "User": {
        "validate": "franchise_erp.custom.user.validate_user_roles",
        "before_save": "franchise_erp.custom.user.validate_user_roles"
    },
    "Compensatory Leave Request": {
        "validate": "franchise_erp.custom.comp_off.validate_comp_off_submission",
        "on_submit": "franchise_erp.custom.comp_off.set_comp_off_expiry"
    },
    "Attendance": {
        # "on_update": "franchise_erp.custom.working_hours.fix_working_hours",
        "on_submit": [
        "franchise_erp.custom.attendance_helpers.check_sandwich_on_attendance_submit",
        "franchise_erp.overrides.scheduler.on_attendance_submit",
    ]
    },
    "Attendance Request": {
    "validate": "franchise_erp.custom.attendance.validate_attendance_request",
    "on_submit": "franchise_erp.custom.attendance.on_attendance_request_submit"
    },
    # "Leave Encashment": {
    #     "validate": "franchise_erp.custom.custom_leave_encashment.override_leave_encashment_calculation"
    # },
    
    "POS Invoice": {
        "autoname": "franchise_erp.utils.fy_naming.company_fy_autoname",
        "before_validate": "franchise_erp.custom.sales_invoice.enforce_pos_invoice_tax",
        "on_submit": "franchise_erp.pos_stock.consolidate_on_submit",
    },

}
   




doctype_js = {
    "Purchase Order": "public/js/purchase_order.js",
    "Purchase Invoice": "public/js/purchase_invoice.js",
    "Sales Invoice": "public/js/sales_invoice.js",
    "User": "public/js/user_validation.js",
    "Color": "public/js/colour_code.js",
    "Item": "public/js/item_master.js",
    "Address":"public/js/address.js",
    "Supplier": "public/js/supplier.js",
    "Promotional Scheme":"public/js/promotional_scheme.js",
    "Product Bundle": "public/js/product_bundle.js",
    "Purchase Receipt":"public/js/purchase_receipt.js",
    "Sales Order":"public/js/sales_order.js",
    "Customer":"public/js/customer.js",
    "BOM":"public/js/bom.js",
    "Delivery Note": "public/js/delivery_note.js",
    "Subcontracting Order": "public/js/subcontracting_order.js",
    "Subcontracting Receipt": "public/js/subcontracting_receipt.js",
    "Stock Entry": "public/js/stock_entry.js",
    "Customer Group": "public/js/customer_group.js",
    "Supplier Group": "public/js/supplier_group.js",
    "Item Group": "public/js/item_group.js",
    "Stock Reconciliation": "public/js/stock_reconciliation.js",
    "Employee": "public/js/employee.js",
    "Shipment": "public/js/shipment.js",
    # "Serial No": "public/js/serial_no.js",    
    "Employee Checkin": "public/js/employee_checkin.js",
    "Leave Application": "public/js/leave_application.js",
    # "Subcontracting Order": "public/js/job_work_order.js",
    "Full and Final Statement": "public/js/full_and_final_statement.js",
    "Role Profile": "public/js/role_profile.js",
    # "Module Profile": "public/js/module_profile.js",
    "POS Invoice": "public/js/pos_invoice.js",
}


# franchise_erp/hooks.py
override_doctype_class = {
    "Sales Invoice": "franchise_erp.custom.sales_invoice.CustomSalesInvoice",
    "Purchase Invoice": "franchise_erp.custom.purchase_invoice.CustomPurchaseInvoice",
    "Subcontracting Receipt": "franchise_erp.custom.subcontracting_receipt.CustomSubcontractingReceipt",
    "Leave Policy Assignment": "franchise_erp.custom.leave_policy_assignment.CustomLeavePolicyAssignment",
    "Attendance Request": "franchise_erp.overrides.attendance_request.CustomAttendanceRequest",
    "Leave Encashment": "franchise_erp.overrides.custom_leave_encashment.CustomLeaveEncashment",
    "Leave Application": "franchise_erp.overrides.custom_leave_application.CustomLeaveApplication",
    "Auto Repeat": "franchise_erp.overrides.auto_repeat.CustomAutoRepeat",
    "Payment Entry": "franchise_erp.custom.cash_discount.CustomPaymentEntry",
    "Full and Final Statement": "franchise_erp.overrides.full_and_final_statement.CustomFullandFinalStatement",
    "Role Profile": "franchise_erp.overrides.role_profile.CustomRoleProfile",
    "Purchase Receipt": "franchise_erp.overrides.purchase_receipt.PurchaseReceipt",
    # "HD Team": "franchise_erp.overrides.hd_team.CustomHDTeam",
    "Payment Reconciliation": "franchise_erp.overrides.payment_reconciliation.CustomPaymentReconciliation",
    "Serial and Batch Bundle": "franchise_erp.overrides.serial_and_batch_bundle.CustomSerialandBatchBundle",
    "POS Invoice": "franchise_erp.overrides.pos_invoice.CustomPOSInvoice",
    "POS Closing Entry": "franchise_erp.overrides.pos_closing_entry.CustomPOSClosingEntry",

}

override_whitelisted_methods = {
    "erpnext.stock.doctype.delivery_note.delivery_note.make_sales_invoice":
        "franchise_erp.api.make_sales_invoice",
        
    "frappe.core.page.permission_manager.permission_manager.add":
        "franchise_erp.custom.permission_audit.add",

    "frappe.core.page.permission_manager.permission_manager.update":
        "franchise_erp.custom.permission_audit.update",

    "frappe.core.page.permission_manager.permission_manager.remove":
        "franchise_erp.custom.permission_audit.remove",

    "frappe.core.page.permission_manager.permission_manager.reset":
        "franchise_erp.custom.permission_audit.reset",
    
    "helpdesk.api.doc.get_filterable_fields": "franchise_erp.overrides.helpdesk_overrides.get_filterable_fields",

}

# override_whitelisted_methods = {
#     "frappe.desk.treeview.get_children": "franchise_erp.overrides.item_group_tree.get_children"
# }

# override_whitelisted_methods = {
#     "franchise_erp.custom.customs.get_user_role_profiles": 
#         "franchise_erp.custom.customs.get_user_role_profiles"
# }
# after_migrate = "franchise_erp.custom.add_user_custom_fields_v2"
# # hooks.py
# patches = [
#     "franchise_erp.patches.add_user_custom_fields"
# ]
# hooks.py
# after_migrate = [
#     "franchise_erp.event.add_user_custom_fields.create_custom_fields",
#     # "franchise_erp.config.workspace.create_sidebar_items"
# ]
# after_migrate = "franchise_erp.event.add_user_custom_fields.create_custom_fields"

after_migrate = [
    "franchise_erp.overrides.migrate_hooks.resume_jobs_after_migrate",
    "franchise_erp.overrides.scheduler.disable_core_hourly_job",
    "franchise_erp.overrides.scheduler.enable_create_log_for_all_shifts_job",
    "franchise_erp.overrides.scheduler.force_enable_scheduler",
    "franchise_erp.api.create_or_update_letterhead",
]

# app_include_js = "public/js/back_date_disabled.js"

app_include_js = [
    "/assets/franchise_erp/js/login.js",
    "/assets/franchise_erp/js/back_date_disabled.js",
    "/assets/franchise_erp/js/login_location.js?v=3.0",
    "/assets/franchise_erp/js/item_group_overrides.js",
    "/assets/franchise_erp/js/doctype_overrides.js",
    "/assets/franchise_erp/js/session_company.js?v=120",
    "/assets/franchise_erp/js/customer_quick_entry.js",
    "/assets/franchise_erp/js/customer_quick_entry_patch.js",
    "/assets/franchise_erp/js/uploader_patch.js",
    "/assets/franchise_erp/js/barcode_scanner_override.js",
    "/assets/franchise_erp/js/list_settings_permission.js",
    "/assets/franchise_erp/js/journal_entry_filter.js",
    "/assets/franchise_erp/js/grid_upload_merge.js"
]



# # OR if you want it only in Desk (not in website)
# desk_include_js = [
#     "/assets/franchise_erp/js/session_company.js"
# ]




doctype_tree_js = {
    "Item Group": "public/js/item_group_tree.js"
}


# include js, css files in header of web template
# web_include_css = "/assets/franchise_erp/css/franchise_erp.css"
# web_include_js = "/assets/franchise_erp/js/franchise_erp.js"
web_include_js = [
    "/assets/franchise_erp/js/login.js",
    "/assets/franchise_erp/js/login_location.js?v=3.0"
]


# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "franchise_erp/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
doctype_list_js = {
    
    "Stock Entry" : "public/js/stock_entry_list.js",
    "Sales Invoice": "public/js/sales_invoice_list.js",
    "Delivery Note": "public/js/delivery_note_list.js",
    "Advance e-Waybill Log": "public/js/advance_ewaybill_log_list.js",
    "Subcontracting Receipt": "public/js/job_work_receipt_list.js",
}

# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "franchise_erp/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	# "methods": "franchise_erp.utils.jinja_methods",
	# "filters": "franchise_erp.utils.jinja_filters"
 "methods": "franchise_erp.api.generate_custom_barcode",
}

scheduler_events = {
    
    "cron": {
        "45 23 * * *": [
            "franchise_erp.send_whatsapp_notification.send_daily_counter_sales",
            "franchise_erp.send_whatsapp_notification.send_daily_counter_sales_group",
        ],
        "* * * * *": [
            "franchise_erp.custom.serial_no.update_serial_custom_style",
            "franchise_erp.overrides.scheduler.update_attendance_working_hours",
        ],
    },
    "daily": [
        "franchise_erp.custom.comp_off.expire_comp_off_allocations",
        "franchise_erp.custom.attendance.mark_absent_for_missing_checkout",
        "franchise_erp.overrides.scheduler.mark_absent_for_no_checkin",
        "franchise_erp.custom.leave_application.scheduled_fix_short_leave_attendance", 
    ],
    "all": [
        "franchise_erp.overrides.scheduler.process_auto_attendance_for_all_shifts_all",
        "franchise_erp.custom.attendance_helpers.run_sandwich_check_for_all"
    ]
}
# Installation
# ------------

# before_install = "franchise_erp.install.before_install"
# after_install = "franchise_erp.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "franchise_erp.uninstall.before_uninstall"
# after_uninstall = "franchise_erp.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "franchise_erp.utils.before_app_install"
# after_app_install = "franchise_erp.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "franchise_erp.utils.before_app_uninstall"
# after_app_uninstall = "franchise_erp.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "franchise_erp.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
    "Daily Checklist": "franchise_erp.franchise_erp.doctype.daily_checklist.daily_checklist.get_permission_query_conditions",
    "VM Daily Checklist": "franchise_erp.franchise_erp.doctype.vm_daily_checklist.vm_daily_checklist.get_permission_query_conditions",
    "Leave Application": "franchise_erp.overrides.custom_leave_application.get_permission_query_conditions",
    "HD Ticket": "franchise_erp.overrides.hd_ticket.permission_query",

}

has_permission = {
    "Daily Checklist": "franchise_erp.franchise_erp.doctype.daily_checklist.daily_checklist.has_permission",
    "VM Daily Checklist": "franchise_erp.franchise_erp.doctype.vm_daily_checklist.vm_daily_checklist.has_permission",
    "Leave Application": "franchise_erp.overrides.custom_leave_application.has_permission",
    "HD Ticket": "franchise_erp.overrides.hd_ticket.has_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	# "ToDo": "custom_app.overrides.CustomToDo"
#     "Item Group": "franchise_erp.overrides.item_group.CustomItemGroup"

# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"franchise_erp.tasks.all"
# 	],
# 	"daily": [
# 		"franchise_erp.tasks.daily"
# 	],
# 	"hourly": [
# 		"franchise_erp.tasks.hourly"
# 	],
# 	"weekly": [
# 		"franchise_erp.tasks.weekly"
# 	],
# 	"monthly": [
# 		"franchise_erp.tasks.monthly"
# 	],
# }

# scheduler_events = {
#     "all": [
#         "franchise_erp.biometric_integration.sync_punches_from_server"
#     ]
# }


# Testing
# -------

# before_tests = "franchise_erp.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "franchise_erp.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "franchise_erp.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["franchise_erp.utils.before_request"]
# after_request = ["franchise_erp.utils.after_request"]
before_request = ["franchise_erp.overrides.pos_closing_entry.apply_patch"]
before_job = ["franchise_erp.overrides.pos_closing_entry.apply_patch"]
# Job Events
# ----------
# before_job = ["franchise_erp.utils.before_job"]
# after_job = ["franchise_erp.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------


# auth_hooks = [
#     "franchise_erp.auth.check_single_session"
# ]
# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }
# fixtures = [
#     "Custom Field",
#     "Property Setter",
#     "Client Script",
#     "Server Script",
#     "City",
#     "State"
# ]


# fixtures = [
#     {
#         "dt": "Custom Field",
#         "filters": [["name", "=", "User-company"]],
#     }
# ]
# fixtures = [
#         {"dt": "Property Setter"}
#         ]

# fixtures = [
#     {
#         "dt": "DocType",
#         "filters": [
#             ["module", "=", "Franchise Erp"],
#             ["custom", "=", 0]
#         ]
#     }
# ]

# fixtures = [
#     {
#         "dt": "State",
#         "filters": [
#             ["country", "=", "India"]
#         ]
#     },
#     {
#         "dt": "City",
#         # "filters": [
#         #     ["country", "=", "India"]
#         # ]
#     }
# ]


# fixtures = [
#     {"dt": "Workflow"},
#     {"dt": "Workflow Action Master"},
#     {"dt": "Workflow State"},
#     {"dt": "Role"},
    

#  ]

# fixtures = [
#     {
#         "dt": "Custom Field",
#         "filters": [
#             ["dt", "in", ["Purchase Invoice", "Subcontracting Receipt Item"]],
#             ["fieldname", "in", ["custom_is_credit_note", "custom_is_batch_item"]]
#         ]
#     },
#     {
#     "dt": "Property Setter",
#     "filters": [
#         ["doc_type", "=", "Subcontracting Receipt Item"],
#         ["field_name", "=", "qty"],
#         ["property", "=", "read_only_depends_on"]
#     ]
# }
# ]

# fixtures = [
#     {
#         "dt": "Workflow",
#         "filters": [["name", "=", "Leave Application"]]
#     },
#     {
#         "dt": "Role",
#         "filters": [["name", "in", ["Employee", "Report Manager", "HR Manager"]]]
#     },
#     {
#         "dt": "Custom Field",
#         "filters": [["dt", "=", "Leave Application"]]
#     },
#     {
#         "dt": "Workflow State",
#         "filters": [["name", "in", ["Draft", "Pending Report Manager", "Pending HR Approval", "Approved", "Rejected"]]]
#     },
#     {
#         "dt": "Workflow Action Master",
#         "filters": [["name", "in", ["Submit", "Approve", "Reject"]]]
#     }
# ]

fixtures = [
    {
        "dt": "Client Script",
        "filters": [
            ["dt", "in", ["Leave Application", "Subcontracting Receipt","Journal Entry"]]
        ]
    },
    {
        "dt": "Custom HTML Block",
        "filters": [
            ["name", "in", [
                "Selling Items",
                "Sales vs Stock",
                "Date Range",
                "Export Dashboard"
            ]]
        ]
    },
    {"dt": "Workspace", "filters": [["name", "in", ["Home", "Selling"]]]},
    {
        "dt": "Workflow",
        "filters": [
            ["name", "in", ["Leave Application"]]
        ]
    },
    {
        "dt": "Server Script",
        "filters": [
            ["name", "in", ["Sync Mobile No from Employee"]]
        ]
    },
    {
    "dt": "Property Setter"
},
{
        "dt": "Letter Head",
        "filters": [["name", "in", ["TZU Letterhead"]]]
    },
    {
        "dt": "Print Format",
        "filters": [["name", "in", ["Party General Ledger"]]]
    },
]