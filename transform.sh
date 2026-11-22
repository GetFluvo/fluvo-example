set -e
rm -rf data
python client.py
python supplier.py
python product.py
