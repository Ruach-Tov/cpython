"""Unmodified Python workload. No Weave references or annotations."""
import json


def total(document):
    return sum(row['price'] * row['quantity'] for row in json.loads(document))


def pairs(document):
    records = json.loads(document)
    return [(record['price'], record['quantity']) for record in records]


def prices(document):
    return sum(record['price'] for record in json.loads(document))


def whole(document):
    return [record for record in json.loads(document)]
