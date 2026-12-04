frappe.listview_settings["Subcontracting Receipt"] = Object.assign(
    frappe.listview_settings["Subcontracting Receipt"] || {},
    {
        refresh(listview) {
            // Re-add "Add" button every time the list refreshes
            listview.page.set_primary_action(
                __("Add {0}", [__("Subcontracting Receipt")]),
                () => frappe.new_doc("Subcontracting Receipt"),
                "add"
            );
        },
    }
);