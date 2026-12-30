"""Draws amsterdam.png, the map under the bicycle of fiets-of-ov.py: the centre of Amsterdam at 1 to 7500.

    uv run --with pillow studio/pictures/amsterdam.py

The data comes from the Dutch Kadaster, through PDOK. Its records in https://nationaalgeoregister.nl put these sets under the
Public Domain Mark 1.0, without conditions, so the site shows no credit (read on 30 December 2026):
    water                      Hydrografie, INSPIRE harmonised               record 1c3afc74-cc34-44b7-938a-963e2350795a
    streets, railways, parks   Bodemgebruik - Land Cover, INSPIRE harmonised  record 1689d1b7-ef22-417a-becd-d8d9a8a90a10
    buildings                  Basisregistratie Adressen en Gebouwen (BAG)   record aa3b5e6e-7baa-40c0-8972-3353e927ec2f
The points of ROUTE are the shortest way along the street lines of the Nationaal Wegenbestand of Rijkswaterstaat, CC0 1.0,
record a9b7026e-0a81-4813-93bd-ba49e6f28502. The BGT, the most detailed map of the country, is left out: its record asks for
a credit. The first run fetches 35 MB into studio/textures/amsterdam, and takes two minutes.
"""
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = os.path.dirname(os.path.abspath(__file__))
PICTURE = os.path.join(HERE, 'amsterdam.png')
DATA = os.path.join(HERE, '..', 'textures', 'amsterdam')
ACROSS, DOWN, SCALE = 600, 450, 7500  # the sheet in millimetres, and how many millimetres of the city go in one
MIDDLE = 121350, 487100  # the middle of the sheet, in metres of the Dutch grid (EPSG:28992)
BOX = '118700,485100,124100,489300'  # the part of the city to fetch, in the same metres: a little more than the sheet
FINE = 8  # pixels for a millimetre of the sheet
# From the Rozengracht over the Dam to Artis, in metres of the Dutch grid.
ROUTE = [(120050, 487217), (120212, 487271), (120285, 487313), (120584, 487437), (120650, 487459), (120690, 487482), (120821, 487469),
         (120853, 487455), (120890, 487422), (120917, 487410), (121042, 487386), (121119, 487385), (121168, 487377), (121180, 487370),
         (121183, 487308), (121235, 487318), (121324, 487323), (121404, 487298), (121619, 487175), (121860, 487069), (121868, 487020),
         (121884, 486978), (121920, 486963), (122123, 486825), (122328, 486710), (122394, 486725), (122449, 486719), (122468, 486702),
         (123064, 486361), (123104, 486305)]


def paper(east, north):
    """Millimetres from the middle of the sheet, for a place in the city."""
    return (east - MIDDLE[0]) * 1000 / SCALE, (north - MIDDLE[1]) * 1000 / SCALE


def fetch(name, address, **query):
    """Everything that one set has in the box. It comes in pages, and is kept in studio/textures/amsterdam."""
    path = os.path.join(DATA, name + '.json')
    if not os.path.exists(path):
        found, url = [], f'https://{address}?{urlencode(query)}'
        while url:
            with urlopen(Request(url, headers={'User-Agent': 'studio/1.0'}), timeout=120) as answer:
                page = json.load(answer)
            found += page['features']
            url = next((link['href'] for link in page.get('links', []) if link['rel'] == 'next'), None)
            if 'startIndex' in query and len(page['features']) == query['count']:
                query['startIndex'] += query['count']
                url = f'https://{address}?{urlencode(query)}'
        os.makedirs(DATA, exist_ok=True)
        with open(path, 'w') as kept:
            json.dump(found, kept)
    with open(path) as kept:
        return json.load(kept)


def draw():
    from PIL import Image, ImageDraw
    grid = {'f': 'json', 'limit': 1000, 'bbox': BOX, **dict.fromkeys(('bbox-crs', 'crs'), 'http://www.opengis.net/def/crs/EPSG/0/28992')}
    items = 'api.pdok.nl/kadaster/brt-{}/ogc/v1/collections/{}/items'
    water = [area for name in ('watercourse_polygon', 'standingwater') for area in fetch(name, items.format('hydrografie', name), **grid)]
    land = fetch('landcoverunit', items.format('bodemgebruik', 'landcoverunit'), **grid)
    kind = lambda name: [area for area in land if area['properties']['land_cover_observation_class'].endswith(name)]
    houses = fetch('pand', 'service.pdok.nl/lv/bag/wfs/v2_0', service='WFS', version='2.0.0', request='GetFeature', typeNames='bag:pand',
                   propertyName='geom', outputFormat='application/json', srsName='EPSG:28992', count=1000, startIndex=0,
                   bbox=BOX + ',urn:ogc:def:crs:EPSG::28992')
    big = 2 * FINE  # drawn at twice the size and then made smaller, for smooth edges
    sheet = Image.new('RGB', (ACROSS * big, DOWN * big), '#EFE8DA')
    pen = ImageDraw.Draw(sheet)
    spots = lambda line: [((x + ACROSS / 2) * big, (DOWN / 2 - y) * big) for x, y in (paper(*place[:2]) for place in line)]
    for areas, colour, edge in (  # the edge is in millimetres, and joins what lies side by side
            (kind('pastures'), '#CFE4B8', 0), (kind('broad-leaved forest'), '#B9D8A0', 0),
            (houses, '#C9B99C', 0.28), (houses, '#E6D8BF', 0.1), (water, '#4C9CCB', 0.9), (water, '#7CC3EA', 0.55),
            (kind('road and rail networks and associated land'), '#CBBFA8', 0.22), (kind('road and rail networks and associated land'), '#FFFFFF', 0)):
        for line in (spots(area['geometry']['coordinates'][0]) for area in areas):
            pen.polygon(line, fill=colour)
            if edge:
                pen.line(line + line[:1], fill=colour, width=round(edge * big), joint='curve')
    for wide, colour in ((4.4, '#FFFFFF'), (3.2, '#059669')):  # the green that the app gives to a ride by bicycle
        pen.line(spots(ROUTE), fill=colour, width=round(wide * big), joint='curve')
        for x, y in spots(ROUTE):
            pen.circle((x, y), wide * big / 2, fill=colour)
    sheet.resize((ACROSS * FINE, DOWN * FINE), Image.LANCZOS).quantize(128, dither=0).save(PICTURE, optimize=True)


if __name__ == '__main__':
    draw()
