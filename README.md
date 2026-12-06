This is a demonstration for the usage of [fluvo](https://github.com/GetFluvo/fluvo) and https://github.com/GetFluvo/addons

Choosing the right branch (one branch per Odoo version)
=======================================================
This repository is organised with **one branch per Odoo major version**. Check
out the branch that matches the version of the Odoo server you are importing
into:

| Branch            | Odoo version | Notes                                            |
|-------------------|--------------|--------------------------------------------------|
| `11.0`            | Odoo 11      | Legacy example (uses `ProductProcessorV10`).     |
| `18.0` (default)  | Odoo 18      |                                                  |
| `19.0`            | Odoo 19      | Uses the `json2` protocol.                       |
| `20.0`            | Odoo 20      | **You are here.** Runnable project (uv + OCB).   |

```sh
git checkout 18.0   # for an Odoo 18 server (default)
git checkout 11.0   # for an Odoo 11 server
git checkout 19.0   # for an Odoo 19 server
git checkout 20.0   # for an Odoo 20 server
```

Odoo 19 connection (json2 + API key)
====================================
Odoo 19 deprecates the old JSON-RPC. fluvo connects to Odoo 19+ with the
**`json2`** protocol, which authenticates with an **API key instead of a
password**. In `conf/test_connection.conf` this branch therefore sets:

    protocol = json2
    api_key  = <your-odoo-api-key>

Generate the API key in Odoo: **Settings -> Users -> API Keys** (on your own
user), then paste it into `conf/test_connection.conf` in place of the placeholder.
Keep the `login` set to that same user.

Environments (test / prod)
==========================
This example connects to a local test database, so its connection file is named
**`conf/test_connection.conf`**. Fluvo reads the environment from that prefix and
keeps each environment's fail/recovery files separate — a `test_connection.conf`
run writes failures to `data/test/`, a `prod_connection.conf` run to `data/prod/`.

To promote the same import to production, copy `conf/prod_connection.conf.example`
to `conf/prod_connection.conf`, fill in your credentials, and point your scripts at
it (set `CONFIG = 'conf%sprod_connection.conf' % os.sep`). See the
[Fluvo configuration guide](https://fluvo.readthedocs.io/en/latest/guides/configuration.html#managing-multiple-environments)
for details.

Quick start (Odoo 20)
=====================
Odoo 20 comes from OCB (`20.0`) as a uv git dependency; the extra addons
(`product_template_attribute_value_xmlid`, OCA `partner_title`) come from PyPI. Needs `uv`,
and `podman` or `docker` (compose) for Postgres (host port 5434). Odoo 20 needs
PostgreSQL 16 or newer.

```sh
git clone <this repo> && cd fluvo-example   # branch 20.0
uv sync                      # installs Odoo 20 (OCB) + fluvo (slow the first time)
./scripts/setup.sh           # Postgres, db "load", users, API key -> conf/test_connection.conf,
                             # sale_management/purchase/addon via `fluvo module install`, languages
uv run odoo -c odoo.conf -d load    # Odoo on http://localhost:20069 (admin/admin)
sh transform.sh && uv run fluvo --flow-file flows.yml   # in another terminal
```
`setup.sh` writes a generated API key into `conf/test_connection.conf`; do not commit it.
`RESET=1 ./scripts/setup.sh` recreates the database.

Run the example
===============

```sh
sh transform.sh                   # origin/*.csv -> import-ready CSVs in data/
fluvo --flow-file flows.yml       # load everything, in order
```

The transform scripts (`client.py`, `supplier.py`, `supplier_message.py`,
`product.py`, `garment.py`, `employee.py`) only build the
CSVs in `data/`; they never talk to Odoo. What gets loaded, in which order and
with which options lives in `flows.yml`:

```sh
fluvo --flow-file flows.yml --dry-run        # print the resolved commands, load nothing
fluvo --flow-file flows.yml --run products   # run a single flow
fluvo --flow-file flows.yml --var env=prod   # use conf/prod_connection.conf
```

Records that Odoo rejects are written to `data/<env>/<model>_fail.csv` with the
reason in the last column. Re-running the flow is safe: every record has an
external id, so a second run updates instead of duplicating.

Check the result with `./scripts/verify.sh`. It fails on any rejected record and
runs `fluvo compare --fail-on-difference` for each area: Odoo against the
generated files (matched on external id) and against the source files
(`--map` for column names, `24,95` read as a number). The same script closes the
CI run in `.github/workflows/ci.yml`, which boots Odoo 20 and loads everything
from an empty database.

What each flow shows:

| Flow | Script | Shows |
|------|--------|-------|
| `partners` | `client.py`, `supplier.py` | many2many tags, images, parent/child contacts, original author and creation date |
| `products` | `product.py` | 622 templates with 999 variants over four attributes, vendor prices |
| `chatter` | `supplier_message.py` | e-mails on the supplier's chatter, with PDF attachments inside the messages, and planned activities (to-dos, calls) with deadline and assignee |
| `employees` | `employee.py` | departments and an org chart: records that refer to each other, loaded in two passes (`deferred_fields`) |
| `manufacturing` | `manufacturing.py` | bills of materials with operations and work centers, a BoM line for one variant only, lot and serial tracking, and opening stock that is applied on import (`inventory_quantity_auto_apply`, no "Apply" button) |
| `webshop` | `garment.py` | translated names and descriptions (`name@fr_BE`), a gallery of images per product, published on the web shop |

The garment photos in `origin/img/garments/` are from Burst by Shopify; see
`origin/img/garments/SOURCES.md`.

Addons the example relies on (all installed by `scripts/setup.sh`, from PyPI):

| Addon | Why |
|-------|-----|
| `product_template_attribute_value_xmlid` | predictable external ids for variant attribute values |
| `partner_title` (OCA) | contact titles, which left Odoo core |
| `import_metadata` | keep the source's `create_uid` / `create_date` (context `write_metadata`) |
| `import_res_id` | attach chatter messages and files to a record by external id (`res_external_id`) |
