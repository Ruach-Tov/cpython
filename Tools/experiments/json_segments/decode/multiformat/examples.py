"""Ordinary Python source, shared by baseline and compiler checks."""
import csv
import io
import json
from xml.etree import ElementTree as ET


def csv_total(document):
    return sum(int(r['price']) * int(r['quantity'])
               for r in csv.DictReader(io.StringIO(document, newline='')))


def json_total(document):
    return sum(r['price'] * r['quantity'] for r in json.loads(document))


def attribute_total(document):
    return sum(int(r.attrib['price']) * int(r.attrib['quantity'])
               for r in ET.fromstring(document) if r.tag == 'row')


def child_total(document):
    return sum(int(r.findtext('price')) * int(r.findtext('quantity'))
               for r in ET.fromstring(document) if r.tag == 'row')
