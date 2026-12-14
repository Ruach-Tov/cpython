import csv
import io
import json
from xml.etree import ElementTree as ET


def json_total(doc):
    return sum(r['price'] * r['qty'] for r in json.loads(doc) if r['active'])


def csv_total(doc):
    return sum(int(r['price']) * int(r['qty'])
               for r in csv.DictReader(io.StringIO(doc, newline='')) if int(r['active']))


def xml_total(doc):
    return sum(int(r.findtext('price')) * int(r.findtext('qty'))
               for r in ET.fromstring(doc) if r.tag == 'row' if int(r.findtext('active')))


def attribute_total(doc):
    return sum(int(r.attrib['price']) * int(r.attrib['qty'])
               for r in ET.fromstring(doc) if r.tag == 'row' if int(r.attrib['active']))
