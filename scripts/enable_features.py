# Run through `odoo shell` by setup.sh, after the modules are installed.
# Switches on the settings that make the imported manufacturing data visible:
# lots and serial numbers, and work orders (operations on a BoM).
env["res.config.settings"].create({
    "group_stock_production_lot": True,
    "group_mrp_routings": True,
}).execute()
env.cr.commit()
print("lots / serial numbers and work orders enabled")
