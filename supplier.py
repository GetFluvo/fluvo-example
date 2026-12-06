"""Suppliers: contact titles, supplier companies and their contact persons."""
from fluvo.lib import mapper
from fluvo.lib.transform import Processor

from common import ORIGIN, out, write_csv
from prefix import SUPPLIER_CONTACT_PREFIX, SUPPLIER_PREFIX, TITLE_PREFIX, country_map

SOURCE = str(ORIGIN / "supplier.csv")

# res.partner.title left Odoo core; the OCA partner_title addon brings it back
# and links it to the partner through title_id.
title_mapping = {
    "id": mapper.m2o(TITLE_PREFIX, "Contact Title"),
    "name": mapper.val("Contact Title", skip=True),
    "shortcut": mapper.val("Contact Title"),
}

supplier_mapping = {
    "id": mapper.m2o(SUPPLIER_PREFIX, "Company_ID"),
    "name": mapper.val("Company_Name"),
    # Odoo 20 computes "is a company" from the VAT number: is_company itself is
    # read-only, so a supplier without a VAT number is imported as a person.
    "vat": mapper.val("VAT"),
    "phone": mapper.val("Phone"),
    "street": mapper.val("address1"),
    "city": mapper.val("city"),
    "zip": mapper.val("zip code"),
    "country_id/id": mapper.map_val(country_map, "country"),
    "user_id": mapper.val("Account_Manager"),
}

contact_mapping = {
    "id": mapper.m2o(SUPPLIER_CONTACT_PREFIX, "Contact Email"),
    "parent_id/id": mapper.m2o(SUPPLIER_PREFIX, "Company_ID"),
    "email": mapper.val("Contact Email"),
    "name": mapper.concat(" ", "Contact First Name", "Contact Last Name"),
    "title_id/id": mapper.m2o(TITLE_PREFIX, "Contact Title"),
}

# Read the source once; the other processors reuse the loaded dataframe.
titles = Processor(title_mapping, source_filename=SOURCE)
titles.process(out("res.partner.title.csv"), t="set")
write_csv(titles)

suppliers = Processor(supplier_mapping, dataframe=titles.dataframe)
suppliers.process(out("res.partner.supplier.csv"))
write_csv(suppliers)

contacts = Processor(contact_mapping, dataframe=titles.dataframe)
contacts.process(out("res.partner.supplier.contact.csv"))
write_csv(contacts)
