#!/bin/sh
# Verify the load: does Odoo hold what the files say? Read-only.
# Run after `fluvo --flow-file flows.yml`, with Odoo running. Exits 1 on any
# rejected record or difference, so CI can rely on it.
set -u
cd "$(dirname "$0")/.."

ENV=${ENV:-test}
CONF=conf/${ENV}_connection.conf
status=0

# 1) Records Odoo rejected during the load end up in data/<env>/*_fail.csv.
for f in data/"$ENV"/*_fail.csv; do
    [ -e "$f" ] || continue
    rejected=$(($(wc -l < "$f") - 1))
    if [ "$rejected" -gt 0 ]; then
        echo "FAIL  $rejected rejected record(s) in $f"
        status=1
    fi
done

# 2) Compare Odoo with the files. $1 = label, the rest = `fluvo compare` options.
check() {
    label=$1; shift
    if uv run fluvo compare --connection-file "$CONF" --fail-on-difference "$@" > compare.log 2>&1; then
        echo "ok    $label"
    else
        echo "FAIL  $label"
        grep -E "│|rror" compare.log | grep -v " 0 │"
        status=1
    fi
}

# Against the generated files, matched on the external id (--key id).
# The domain limits the Odoo side to the records the file is about: without it
# every other record of the model is reported as "only in Odoo".
generated() {  # label, model, file, fields, domain
    check "$1" --model "$2" --file "data/$3" -s ';' --locale anglo --key id --fields "$4" \
        --domain "${5:-[]}"
}
generated "customers"         res.partner     res.partner.csv           name,city,zip,phone \
    "[('create_date', '<', '2017-01-01')]"   # they kept their 2016 creation dates
generated "suppliers"         res.partner     res.partner.supplier.csv  name,city,zip,phone,vat \
    "[('is_company', '=', True), ('user_id', '!=', False)]"
generated "product variants"  product.product product.product.csv       barcode,default_code,standard_price \
    "[('barcode', '!=', False)]"
generated "supplier e-mails"  mail.message    mail.message.csv          subject,email_from,date \
    "[('message_type', '=', 'email'), ('model', '=', 'res.partner')]"
generated "activities"        mail.activity   mail.activity.csv         summary,date_deadline
generated "BoM lines"         mrp.bom.line    mrp.bom.line.csv          product_qty
generated "lots and serials"  stock.lot       stock.lot.csv             name

# Stock on hand: the file's counted quantity against the quantity Odoo holds.
check "stock on hand" --model stock.quant --file data/stock.quant.count.csv -s ';' \
    --locale anglo --key id --map inventory_quantity_auto_apply=quantity --fields quantity \
    --domain "[('location_id.usage', '=', 'internal')]"

# Against the source files themselves: --map names the Odoo field a source
# column holds, and the default locale reads the source's 24,95 as 24.95.
check "garments vs source" --model product.template --file origin/garment.csv -s ';' \
    --key default_code --map ref=default_code --map price=list_price --map cost=standard_price \
    --map description=description_sale --fields name,list_price,standard_price,description_sale \
    --domain "[('default_code', 'like', 'G-')]"
check "employees vs source" --model hr.employee --file origin/employee.csv -s ';' \
    --key work_email --map "Work Email=work_email" --map Job=job_id --fields job_id

rm -f compare.log
[ $status -eq 0 ] && echo "verified: Odoo matches the files" || echo "verification failed"
exit $status
