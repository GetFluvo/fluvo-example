"""Manufacturing: components, work centers, bills of materials, operations,
lots / serial numbers and opening stock.

The hard part of a manufacturing load is the order and the cross-references:

    products -> work centers -> BoMs -> operations -> BoM lines
             -> lots / serials -> stock on hand

Every record gets an external id, so a later file can point at an earlier one
without knowing a database id. Three things worth copying:

* a BoM line that only applies to one variant (the jacket needs more canvas in
  size L) names the template attribute value by external id, the same way the
  variants in product.py do;
* a BoM line is consumed in an operation (`operation_id/id`), so operations
  are loaded before the lines;
* stock on hand is written to `inventory_quantity_auto_apply`: Odoo then
  applies the count itself, there is no "Apply" button to press afterwards
  (see the `stock` step in flows.yml).
"""
import re

import polars as pl
from fluvo.lib import mapper
from fluvo.lib.transform import Processor

from common import ORIGIN, out, write_csv
from prefix import (
    ATTRIBUTE_LINE_PREFIX, ATTRIBUTE_PREFIX, ATTRIBUTE_VALUE_PREFIX, BOM_LINE_PREFIX,
    BOM_PREFIX, LOT_PREFIX, OPERATION_PREFIX, PRODUCT_PREFIX, PT_ATTRIBUTE_VALUE_PREFIX,
    QUANT_PREFIX, TEMPLATE_PREFIX, WORKCENTER_PREFIX,
)

SOURCE = ORIGIN / "manufacturing"
# The size attribute and its values already exist: the products flow made them.
SIZE = "Size_H"
uom_map = {"m": "uom.product_uom_meter", "pcs": "uom.product_uom_unit"}


def variant(ref="ref", size="size"):
    """External id of a variant: PRODUCT_PRODUCT.<ref>[_<size>]."""
    return mapper.m2o_map(PRODUCT_PREFIX, mapper.concat("_", ref, size))


def size_value(template):
    """External id of a template attribute value, as product.py builds it."""
    def fun(line, state):
        if not line.get("size"):
            return ""
        name = "%s_%s_%s" % (line[template], SIZE, line["size"])
        return "%s.%s" % (PT_ATTRIBUTE_VALUE_PREFIX, re.sub(r"\W", "_", name))
    return fun


# STEP 1: components and the finished jacket. Tracked products must be storable.
template_mapping = {
    "id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "default_code": mapper.val("ref"),
    "name": mapper.val("name"),
    "is_storable": mapper.const("1"),
    # lot, serial or empty: Odoo 20 has no "none" value any more.
    "tracking": mapper.val("tracking"),
    "uom_id/id": mapper.map_val(uom_map, "uom"),
    "standard_price": mapper.num("cost"),
    "list_price": mapper.num("price", default=0),
}
templates = Processor(template_mapping, source_filename=str(SOURCE / "item.csv"))
templates.process(out("product.template.manufacturing.csv"))
write_csv(templates)

# One row per size; items without sizes keep a single row with an empty size.
items = templates.dataframe.with_columns(
    pl.col("sizes").fill_null("").str.split(",").alias("size")).explode("size")
sized = items.filter(pl.col("size") != "")

size_line_mapping = {
    "id": mapper.m2o_map(ATTRIBUTE_LINE_PREFIX, mapper.concat("_", mapper.const(SIZE), "ref")),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "attribute_id/id": mapper.const("%s.%s" % (ATTRIBUTE_PREFIX, SIZE)),
    "value_ids/id": mapper.m2o_map(ATTRIBUTE_VALUE_PREFIX, mapper.concat("_", mapper.const(SIZE), "size")),
}
size_lines = Processor(size_line_mapping, dataframe=sized)
size_lines.process(out("product.template.attribute.line.manufacturing.csv"))
write_csv(size_lines, merge=["value_ids/id"])

variant_mapping = {
    "id": variant(),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "product_template_attribute_value_ids/id": size_value("ref"),
    "default_code": mapper.concat("-", "ref", "size"),
}
variants = Processor(variant_mapping, dataframe=items)
variants.process(out("product.product.manufacturing.csv"))
write_csv(variants)

# STEP 2: work centers.
workcenter_mapping = {
    "id": mapper.m2o(WORKCENTER_PREFIX, "code"),
    "name": mapper.val("name"),
    "code": mapper.val("code"),
    "costs_hour": mapper.num("cost_hour"),
    "time_efficiency": mapper.num("efficiency"),
    "time_start": mapper.num("setup_minutes"),
    "time_stop": mapper.num("cleanup_minutes"),
}
workcenters = Processor(workcenter_mapping, source_filename=str(SOURCE / "workcenter.csv"))
workcenters.process(out("mrp.workcenter.csv"))
write_csv(workcenters)

# STEP 3: BoMs. The source has one row per component; the header is the set of
# distinct BoM codes.
bom_mapping = {
    "id": mapper.m2o(BOM_PREFIX, "bom"),
    "code": mapper.val("bom"),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "product"),
    "product_qty": mapper.const("1"),
    "type": mapper.const("normal"),
}
boms = Processor(bom_mapping, source_filename=str(SOURCE / "bom.csv"))
boms.process(out("mrp.bom.csv"), t="set")
write_csv(boms)

# STEP 4: operations, each on a work center.
operation_mapping = {
    "id": mapper.m2o_map(OPERATION_PREFIX, mapper.concat("_", "bom", "operation")),
    "name": mapper.val("operation"),
    "bom_id/id": mapper.m2o(BOM_PREFIX, "bom"),
    "workcenter_id/id": mapper.m2o(WORKCENTER_PREFIX, "workcenter"),
    "sequence": mapper.val("sequence"),
    "time_cycle_manual": mapper.num("minutes"),
}
operations = Processor(operation_mapping, source_filename=str(SOURCE / "operation.csv"))
operations.process(out("mrp.routing.workcenter.csv"))
write_csv(operations)

# STEP 5: BoM lines. A line with a size only applies to that variant.
bom_line_mapping = {
    "id": mapper.m2o_map(BOM_LINE_PREFIX, mapper.concat("_", "bom", "component", "size")),
    "bom_id/id": mapper.m2o(BOM_PREFIX, "bom"),
    "product_id/id": variant("component", mapper.const("")),
    "product_qty": mapper.num("quantity"),
    "bom_product_template_attribute_value_ids/id": size_value("product"),
    "operation_id/id": mapper.m2o_map(OPERATION_PREFIX, mapper.concat("_", "bom", "operation")),
}
bom_lines = Processor(bom_line_mapping, dataframe=boms.dataframe)
bom_lines.process(out("mrp.bom.line.csv"))
write_csv(bom_lines)

# STEP 6: lots and serial numbers. A serial number is a lot holding one unit.
lot_mapping = {
    "id": mapper.m2o_map(LOT_PREFIX, mapper.concat("_", "item", "lot")),
    "name": mapper.val("lot"),
    "product_id/id": variant("item"),
}
stock = Processor(lot_mapping, source_filename=str(SOURCE / "stock.csv"))
lots = Processor(lot_mapping, dataframe=stock.dataframe.filter(
    pl.col("lot").is_not_null() & (pl.col("lot") != "")))
lots.process(out("stock.lot.csv"))
write_csv(lots)


# STEP 7: stock on hand, one quant per (product, location, lot).
def lot_id(line, state):
    return "%s.%s_%s" % (LOT_PREFIX, line["item"], line["lot"]) if line.get("lot") else ""


quant_mapping = {
    "id": mapper.m2o_map(QUANT_PREFIX, mapper.concat("_", "item", "size", "lot")),
    "product_id/id": variant("item"),
    "location_id/id": mapper.const("stock.stock_location_stock"),
    "lot_id/id": lot_id,
    "inventory_quantity_auto_apply": mapper.num("quantity"),
}
quants = Processor(quant_mapping, dataframe=stock.dataframe)
quants.process(out("stock.quant.csv"))
write_csv(quants)

# Odoo refuses to rewrite the product, location or lot of an existing quant, so
# a correction of quantities is a second file with the id and the count only.
count_mapping = {k: quant_mapping[k] for k in ("id", "inventory_quantity_auto_apply")}
counts = Processor(count_mapping, dataframe=stock.dataframe)
counts.process(out("stock.quant.count.csv"))
write_csv(counts)
