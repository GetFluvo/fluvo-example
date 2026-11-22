"""Customers: partner tags, fidelity grades and the partners themselves."""
from datetime import datetime

import polars as pl
from fluvo.lib import mapper
from fluvo.lib.transform import Processor

from common import ORIGIN, out, write_csv
from prefix import CLIENT_PREFIX, PARTNER_CATEGORY_PREFIX, country_map, lang_map

SOURCE = str(ORIGIN / "contact.csv")
# Keep the date column a string: Polars would otherwise try to infer a date
# type and reject the '%d/%m/%y' values.
SCHEMA_OVERRIDES = {"Create ON": pl.String}

partner_mapping = {
    "id": mapper.m2o_map(CLIENT_PREFIX, mapper.concat("_", "Client Name", "zip code")),
    "name": mapper.val("Client Name", skip=True),
    "phone": mapper.val("Phone"),
    "street": mapper.val("address1"),
    "city": mapper.val("city"),
    "zip": mapper.val("zip code"),
    "country_id/id": mapper.map_val(country_map, "country"),
    "lang": mapper.map_val(lang_map, "Language"),
    "image_1920": mapper.binary("Image", "origin/img/"),
    # Original author and creation date. Odoo ignores these unless the
    # import_metadata addon is installed and the import runs with the
    # 'write_metadata' context key (see flows.yml).
    "create_uid": mapper.val("Create BY"),
    "create_date": mapper.val(
        "Create ON",
        postprocess=lambda x: datetime.strptime(x, "%d/%m/%y").strftime("%Y-%m-%d 00:00:00"),
    ),
    "category_id/id": mapper.m2m(PARTNER_CATEGORY_PREFIX, "Tag", "Fidelity Grade"),
}

# 'Tag' and 'Fidelity Grade' hold comma-separated values. process_m2m explodes
# them into one res.partner.category row per value.
tag_mapping = {
    "id": mapper.m2o(PARTNER_CATEGORY_PREFIX, "Tag"),
    "name": mapper.val("Tag"),
}
grade_mapping = {
    "id": mapper.m2o(PARTNER_CATEGORY_PREFIX, "Fidelity Grade"),
    "name": mapper.val("Fidelity Grade"),
}

# Read the source once; the other processors reuse the loaded dataframe.
tags = Processor(tag_mapping, source_filename=SOURCE, schema_overrides=SCHEMA_OVERRIDES)
tags.process_m2m(id_column="Tag", m2m_columns=["Tag"],
                 filename_out=out("res.partner.category.csv"))
write_csv(tags)

grades = Processor(grade_mapping, dataframe=tags.dataframe)
grades.process_m2m(id_column="Fidelity Grade", m2m_columns=["Fidelity Grade"],
                   filename_out=out("res.partner.category.grade.csv"))
write_csv(grades)

partners = Processor(partner_mapping, dataframe=tags.dataframe)
partners.process(out("res.partner.csv"))
write_csv(partners)
