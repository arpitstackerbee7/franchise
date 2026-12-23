// Copyright (c) 2026, Franchise Erp and contributors
// For license information, please see license.txt

// Copyright (c) 2026, Franchise Erp and contributors
// For license information, please see license.txt

// Copyright (c) 2026, Franchise Erp and contributors
// For license information, please see license.txt

frappe.query_reports["Custom SIS Consolidated Debit Note Report"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{
			fieldname: "company",
			label: __("SIS Counter"),
			fieldtype: "MultiSelectList",
			get_data: (txt) => frappe.db.get_link_options("Company", txt),
		},
		{
			fieldname: "discount",
			label: __("Discount %"),
			fieldtype: "Select",
			options: ["All", "<= 10%", "> 10%"],
			default: "All",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && data.bold) {
			value = `<b>${value}</b>`;
		}
		return value;
	},

	onload(report) {
		const download = (file_format) => {
			const filters = report.get_values();
			if (!filters) return;

			const method =
				"franchise_erp.franchise_erp.report.custom_sis_consolidated_debit_note_report" +
				".custom_sis_consolidated_debit_note_report.download";
			const params = new URLSearchParams({
				filters: JSON.stringify(filters),
				file_format: file_format,
			});
			window.open(`/api/method/${method}?${params.toString()}`);
		};

		report.page.add_inner_button(__("Party-wise PDF"), () => download("PDF"));
		report.page.add_inner_button(__("Party-wise Excel"), () => download("Excel"));
	},
};