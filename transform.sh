set -e
rm -rf data
python client.py
python supplier.py
python product.py
python supplier_message.py
python garment.py
python employee.py
python manufacturing.py
