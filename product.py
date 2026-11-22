"""Products: categories, templates, vendor prices, attributes and variants."""
import re

from fluvo.lib import mapper
from fluvo.lib.transform import ProductProcessorV10

from common import ORIGIN, out, write_csv
from prefix import (
    ATTRIBUTE_LINE_PREFIX, ATTRIBUTE_PREFIX, ATTRIBUTE_VALUE_PREFIX, CATEGORY_PREFIX,
    PRODUCT_PREFIX, PT_ATTRIBUTE_VALUE_PREFIX, SUPPLIER_INFO_PREFIX, SUPPLIER_PREFIX,
    TEMPLATE_PREFIX,
)

SOURCE = str(ORIGIN / "product.csv")
ATTRIBUTES = ["Color", "Gender", "Size_H", "Size_W"]

# STEP 1: categories. The source has one row per variant, so every mapping
# below yields repeated rows; write_csv keeps each external id once.
parent_category_mapping = {
    "id": mapper.m2o(CATEGORY_PREFIX, "categoy"),
    "name": mapper.val("categoy"),
}
category_mapping = {
    "id": mapper.m2o(CATEGORY_PREFIX, "Sub Category"),
    "parent_id/id": mapper.m2o(CATEGORY_PREFIX, "categoy"),
    "name": mapper.val("Sub Category"),
}

parent_categories = ProductProcessorV10(parent_category_mapping, source_filename=SOURCE,
                                        separator=",")
parent_categories.process(out("product.category.parent.csv"), t="set")
write_csv(parent_categories)

# Read the source once; the other processors reuse the loaded dataframe.
source = parent_categories.dataframe

categories = ProductProcessorV10(category_mapping, dataframe=source)
categories.process(out("product.category.csv"), t="set")
write_csv(categories)

# STEP 2: product templates and their vendor price.
template_mapping = {
    "id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "categ_id/id": mapper.m2o(CATEGORY_PREFIX, "Sub Category"),
    "standard_price": mapper.num("cost"),
    "list_price": mapper.num("public_price"),
    "default_code": mapper.val("ref"),
    "name": mapper.val("name"),
}
templates = ProductProcessorV10(template_mapping, dataframe=source)
templates.process(out("product.template.csv"), t="set")
write_csv(templates)

vendor_mapping = {
    "id": mapper.m2o(SUPPLIER_INFO_PREFIX, "ref"),
    "partner_id/id": mapper.m2o(SUPPLIER_PREFIX, "vendor"),
    "price": mapper.num("public_price"),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
}
vendors = ProductProcessorV10(vendor_mapping, dataframe=source)
vendors.process(out("product.supplierinfo.csv"), t="set")
write_csv(vendors)

# STEP 3: one product.attribute per attribute column.
attributes = ProductProcessorV10({}, dataframe=source)
attributes.process_attribute_data(ATTRIBUTES, ATTRIBUTE_PREFIX, out("product.attribute.csv"), {})
write_csv(attributes)

# STEP 4: the unique (attribute, value) pairs, with external ids
# "<ATTRIBUTE_VALUE_PREFIX>.<attribute>_<value>".
attribute_values = ProductProcessorV10({}, dataframe=source)
attribute_values.process_attribute_value_data(
    ATTRIBUTES, ATTRIBUTE_VALUE_PREFIX, ATTRIBUTE_PREFIX,
    out("product.attribute.value.csv"), {})
write_csv(attribute_values)

# STEP 5: one product.template.attribute.line per (template, attribute).
# m2m=True unpivots the attribute columns: 'm2m_source_column' holds the
# attribute name and 'm2m_source_value' its value. A template has one row per
# variant here, so write_csv merges the values of the rows sharing a line id.
line_mapping = {
    "id": mapper.m2o_map(ATTRIBUTE_LINE_PREFIX, mapper.concat_mapper_all(
        "_", mapper.val("m2m_source_column"), mapper.val("ref"))),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "attribute_id/id": mapper.m2o(ATTRIBUTE_PREFIX, "m2m_source_column"),
    "value_ids/id": mapper.m2o_map(ATTRIBUTE_VALUE_PREFIX, mapper.concat(
        "_", "m2m_source_column", "m2m_source_value")),
}
lines = ProductProcessorV10(line_mapping, dataframe=source)
lines.process(out("product.template.attribute.line.csv"), t="set",
              m2m=True, m2m_columns=ATTRIBUTES)
write_csv(lines, merge=["value_ids/id"])


# STEP 6: variants. The product_template_attribute_value_xmlid addon gives every
# template attribute value the external id
# product_template_attribute_value.<template ref>_<attribute>_<value>,
# so a variant can name its values without looking up database ids.
def template_attribute_values(line, state):
    return ",".join(
        "%s.%s" % (PT_ATTRIBUTE_VALUE_PREFIX,
                   re.sub(r"\W", "_", "%s_%s_%s" % (line["ref"], attribute, line[attribute])))
        for attribute in ATTRIBUTES if line.get(attribute))


variant_mapping = {
    "id": mapper.m2o_map(PRODUCT_PREFIX, mapper.concat("_", "ref", *ATTRIBUTES), skip=True),
    "barcode": mapper.val("barcode"),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "product_template_attribute_value_ids/id": template_attribute_values,
    "default_code": mapper.val("ref"),
    "standard_price": mapper.num("cost"),
}
variants = ProductProcessorV10(variant_mapping, dataframe=source)
variants.process(out("product.product.csv"), t="set")
write_csv(variants)
