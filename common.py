"""Shared helpers for the transform scripts.

The transform scripts only turn the files in ``origin/`` into import-ready
CSVs in ``data/``. They never talk to Odoo: what is loaded, in which order
and with which options is described in ``flows.yml``.
"""
from pathlib import Path

import polars as pl

ORIGIN = Path("origin")
DATA = Path("data")


def out(name):
    """Path of an output file, as the string the Processor expects."""
    return str(DATA / name)


def write_csv(processor, merge=()):
    """Write every file the processor has queued to ``data/``.

    Rows without an external id are dropped and each id is kept once, so the
    number of rows in a file is the number of records Odoo will end up with.
    Columns listed in ``merge`` (many2many columns) are combined across the
    rows that share an id instead of keeping only the first row's value.
    """
    DATA.mkdir(exist_ok=True)
    for filename, info in processor.file_to_write.items():
        df = info["dataframe"].filter(pl.col("id").is_not_null() & (pl.col("id") != ""))
        if merge:
            others = [c for c in df.columns if c != "id" and c not in merge]
            df = df.group_by("id", maintain_order=True).agg(
                [pl.col(c).first() for c in others]
                + [pl.col(c).str.split(",").list.explode().unique(maintain_order=True)
                   .str.join(",") for c in merge]
            ).select(df.columns)
        else:
            df = df.unique(subset="id", keep="first", maintain_order=True)
        df.write_csv(filename, separator=";", quote_style="always")
        print("%6d rows  %s" % (df.height, filename))
