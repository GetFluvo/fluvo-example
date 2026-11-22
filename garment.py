"""Web shop collection: translated products with a gallery of images.

Shows two things the bulk catalogue in product.py does not:
* translations: a `field@lang` column holds the value of a translatable field
  in that language, next to the base column;
* several images per product: the first image is the product's main image, the
  others become product.image records (the web shop gallery).
"""
import polars as pl
from fluvo.lib import mapper
from fluvo.lib.transform import Processor

from common import ORIGIN, out, write_csv
from prefix import CATEGORY_PREFIX, PRODUCT_IMAGE_PREFIX, TEMPLATE_PREFIX

SOURCE = str(ORIGIN / "garment.csv")
IMAGES = "origin/img/garments/"

category_mapping = {
    "id": mapper.m2o(CATEGORY_PREFIX, "category"),
    "name": mapper.val("category"),
}

template_mapping = {
    "id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "default_code": mapper.val("ref"),
    "categ_id/id": mapper.m2o(CATEGORY_PREFIX, "category"),
    "name": mapper.val("name"),
    "name@fr_BE": mapper.val("name_fr"),
    "name@nl_NL": mapper.val("name_nl"),
    "description_sale": mapper.val("description"),
    "description_sale@fr_BE": mapper.val("description_fr"),
    "description_sale@nl_NL": mapper.val("description_nl"),
    "list_price": mapper.num("price"),
    "standard_price": mapper.num("cost"),
    "is_published": mapper.const("1"),
    # The main image is the first file of the comma-separated 'images' column.
    "image_1920": mapper.binary("main_image", IMAGES),
}

# One row per extra image; 'image' and 'position' come from the exploded list.
image_mapping = {
    "id": mapper.m2o_map(PRODUCT_IMAGE_PREFIX, mapper.concat("_", "ref", "position")),
    "name": mapper.concat(" ", "name", "position"),
    "product_tmpl_id/id": mapper.m2o(TEMPLATE_PREFIX, "ref"),
    "sequence": mapper.val("position"),
    "image_1920": mapper.binary("image", IMAGES),
}

categories = Processor(category_mapping, source_filename=SOURCE)
categories.process(out("product.category.garment.csv"), t="set")
write_csv(categories)

source = categories.dataframe.with_columns(
    pl.col("images").str.split(",").alias("image"))

templates = Processor(template_mapping, dataframe=source.with_columns(
    pl.col("image").list.first().alias("main_image")))
templates.process(out("product.template.garment.csv"))
write_csv(templates)

gallery = (
    source.with_columns(pl.col("image").list.slice(1))
    .explode("image")
    .with_columns((pl.col("image").cum_count().over("ref") + 1).cast(pl.String).alias("position"))
)
images = Processor(image_mapping, dataframe=gallery)
images.process(out("product.image.csv"))
write_csv(images)
