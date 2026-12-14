from xml.etree import ElementTree as ET


def totals(document):
    return (
        sum(int(r.findtext('order/price')) * int(r.findtext('order/qty'))
            + int(r.attrib['tax']) for r in ET.fromstring(document) if r.tag == 'row'),
        sum(int(r.findtext('order/price')) * int(r.findtext('order/price'))
            for r in ET.fromstring(document) if r.tag == 'row'),
        sum(int(r.findtext('order/qty')) - int(r.attrib['tax'])
            for r in ET.fromstring(document) if r.tag == 'row'),
    )
