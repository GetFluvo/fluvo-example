"""Chatter: e-mails exchanged with suppliers, and the files attached to them.

A message or attachment points at its record through a model name plus a
database id, which an import file cannot know. The import_res_id addon adds
`res_external_id`, so the target is named by its external id like any other
relation. Attachments are loaded first; the messages then list them in
`attachment_ids/id`, which puts each file inside its message in the chatter.
"""
from datetime import datetime

import polars as pl
from fluvo.lib import mapper
from fluvo.lib.transform import Processor

from common import ORIGIN, out, write_csv
from prefix import (
    ATTACHMENT_PREFIX, MESSAGE_PREFIX, SUPPLIER_CONTACT_PREFIX, SUPPLIER_PREFIX,
)

SOURCE = str(ORIGIN / "message.csv")
# Keep the date a string: Polars would otherwise reject '02/03/17 12:05:00'.
SCHEMA_OVERRIDES = {"Date": pl.String}


def parse_date(value):
    return datetime.strptime(value, "%d/%m/%y %H:%M:%S")


# 'Attachment' holds comma-separated file names; process_m2m yields one row per
# file. Messages without a file give a row without id, which write_csv drops.
attachment_mapping = {
    "id": mapper.m2o(ATTACHMENT_PREFIX, "Attachment"),
    "name": mapper.val("Attachment"),
    # Odoo 20 takes the file content in `raw` (base64); Odoo 19 and older use `datas`.
    "raw": mapper.binary("Attachment", "origin/attachments/"),
    "res_external_id": mapper.m2o(SUPPLIER_PREFIX, "Company_ID"),
}

message_mapping = {
    # A stable id makes the import re-runnable: supplier + timestamp.
    "id": mapper.m2o_map(MESSAGE_PREFIX, mapper.concat(
        "_", "Company_ID",
        mapper.val("Date", postprocess=lambda x: parse_date(x).strftime("%Y%m%d%H%M%S")))),
    "res_external_id": mapper.m2o(SUPPLIER_PREFIX, "Company_ID"),
    "message_type": mapper.const("email"),
    "subtype_id/id": mapper.const("mail.mt_comment"),
    "author_id/id": mapper.m2o(SUPPLIER_CONTACT_PREFIX, "from"),
    "email_from": mapper.val("from"),
    "subject": mapper.val("subject"),
    "body": mapper.val("body", postprocess=lambda x: "<p>%s</p>" % x),
    "date": mapper.val("Date", postprocess=lambda x: parse_date(x).strftime("%Y-%m-%d %H:%M:%S")),
    "attachment_ids/id": mapper.m2m(ATTACHMENT_PREFIX, "Attachment"),
}

attachments = Processor(attachment_mapping, source_filename=SOURCE,
                        schema_overrides=SCHEMA_OVERRIDES)
attachments.process_m2m(id_column="Attachment", m2m_columns=["Attachment"],
                        filename_out=out("ir.attachment.csv"))
write_csv(attachments)

messages = Processor(message_mapping, dataframe=attachments.dataframe)
messages.process(out("mail.message.csv"))
write_csv(messages)
