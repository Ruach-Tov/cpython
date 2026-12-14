def project(doc):
    return json.dumps([{'name': row['name'], 'total': row['price'] * row['qty']}
                       for row in json.loads(doc) if row['active']])
