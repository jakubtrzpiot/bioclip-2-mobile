"""Downloads what the list is made from into a cache folder: python3 fetch.py <cache>

GBIF (reports, months, reported names, IUCN), Catalogue of Life (names), Wikidata (Polish names).
None of them needs a key. Answers already in the cache are kept: delete a file to ask again.
"""
import collections, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

CACHE = sys.argv[1]
HAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hand.json')
YEARS = f'2006,{time.gmtime().tm_year}'
# Catalogue of Life, the taxonomy GBIF keeps up to date
CHECKLIST = '7ddf754f-d193-4cc9-b351-99906754a03b'
# eBird, iNaturalist, Observation.org, naturgucker: reports made in the field
DATASETS = [
    '4fa7b334-ce0d-4e88-aaae-2e0c138d049e', '50c9509d-22c7-4a22-a47d-8c48425ef4a7',
    '8a863029-f435-446a-821e-275f4f641165', '6ac3f774-d9fb-4796-b3e9-92bf6c81c084']
SEARCH = ('https://api.gbif.org/v1/occurrence/search?country=PL&occurrenceStatus=PRESENT&limit=0'
          f'&year={YEARS}&checklistKey={CHECKLIST}&facetLimit=1000' + ''.join(f'&datasetKey={d}' for d in DATASETS))
PAGE = 1000


def ask(url, data=None):
    for wait in (2, 5, 10, 20, None):
        try:
            request = urllib.request.Request(url, data, {'User-Agent': 'species-list', 'Accept': 'application/json'})
            return json.loads(urllib.request.urlopen(request, timeout=60).read())
        except urllib.error.HTTPError as error:
            if error.code in (400, 404) or wait is None:
                raise
        except Exception:
            if wait is None:
                raise
        time.sleep(wait)


def facet(field, query):
    """How many reports there are, and how many for each value of the field."""
    found, offset = {}, 0
    while True:
        answer = ask(f'{SEARCH}&facet={field}&facetOffset={offset}{query}')
        counts = answer['facets'][0]['counts'] if answer['facets'] else []
        found.update({c['name']: c['count'] for c in counts})
        offset += PAGE
        if len(counts) < PAGE:
            return answer['count'], found


def side_by_side(work, items, threads=8):
    with ThreadPoolExecutor(threads) as pool:
        return list(pool.map(work, items))


def saved(name, make):
    path = os.path.join(CACHE, name)
    if not os.path.exists(path):
        started = time.time()
        value = make()
        json.dump(value, open(path, 'w'), ensure_ascii=False)
        print(name, len(value), f'{time.time() - started:.0f} s', flush=True)
    return json.load(open(path))


def months():
    answers = side_by_side(lambda m: facet('speciesKey', f'&taxonKey=N&month={m}'), range(1, 13))
    counts = collections.defaultdict(lambda: [0] * 12)
    for month, (_, found) in enumerate(answers):
        for key, count in found.items():
            counts[key][month] = count
    totals = {group: [facet('speciesKey', f'&taxonKey={key}&month={m}&facetMincount=1000000000')[0] for m in range(1, 13)]
              for group, key in (('birds', 'V2'), ('mammals', '6224G'))}
    return {'counts': counts, 'totals': totals}


def reported_names():
    """Every name the reports use, in lower case. Asked class by class, insects by order: GBIF refuses deep pages."""
    classes = facet('classKey', '&taxonKey=N')[1]
    groups = [k for k in classes if k != 'H6'] + list(facet('orderKey', '&taxonKey=H6')[1])
    names = collections.Counter()
    for _, found in side_by_side(lambda k: facet('verbatimScientificName', f'&taxonKey={k}'), groups):
        for name, count in found.items():
            names[name.lower()] += count
    return names


def threatened():
    found = {}
    for code in ('NT', 'VU', 'EN', 'CR', 'EW', 'LC', 'DD'):
        for key in facet('speciesKey', f'&taxonKey=N&iucnRedListCategory={code}')[1]:
            found.setdefault(key, code)
    return found


def names_of(key):
    """The Latin name, its synonyms, and the Polish and English names."""
    try:
        info = ask(f'https://api.checklistbank.org/dataset/3LXR/taxon/{key}/info')
    except urllib.error.HTTPError:
        return key, None
    usage = info['usage']
    synonyms = set()
    for group in (info.get('synonyms') or {}).values():
        for item in group:
            for one in item if isinstance(item, list) else [item]:
                name = (one.get('name') or {}).get('scientificName') if isinstance(one, dict) else None
                if name:
                    synonyms.add(name)
    vernacular = info.get('vernacularNames') or []
    return key, {
        'n': usage['name']['scientificName'], 'syn': sorted(synonyms),
        'v': {lang: [v['name'] for v in vernacular if v.get('language') == lang] for lang in ('pol', 'eng')},
        'c': [(c['rank'], c['name']) for c in info.get('classification') or []
              if c.get('rank') in ('phylum', 'class', 'order', 'family')]}


def wikidata(names):
    """Polish names for the Latin ones that Catalogue of Life has none for."""
    def one(batch):
        values = ' '.join(f'"{n}"' for n in batch)
        query = ('SELECT ?k ?l ?c WHERE { VALUES ?k {%s} ?i wdt:P225 ?k. '
                 'OPTIONAL { ?i rdfs:label ?l. FILTER(LANG(?l)="pl") } '
                 'OPTIONAL { ?i wdt:P1843 ?c. FILTER(LANG(?c)="pl") } }' % values)
        body = urllib.parse.urlencode({'query': query, 'format': 'json'}).encode()
        return ask('https://query.wikidata.org/sparql', body)['results']['bindings']
    found = collections.defaultdict(list)
    for rows in side_by_side(one, [names[i:i + 700] for i in range(0, len(names), 700)], 3):
        for row in rows:
            latin = row['k']['value']
            for column in ('c', 'l'):
                name = row.get(column, {}).get('value')
                if name and name.split()[0] != latin.split()[0] and name not in found[latin]:
                    found[latin].append(name)
    return found


if __name__ == '__main__':
    os.makedirs(CACHE, exist_ok=True)
    reports = saved('months.json', months)['counts']
    saved('reported.json', reported_names)
    saved('iucn.json', threatened)
    path = os.path.join(CACHE, 'names.json')
    known = json.load(open(path)) if os.path.exists(path) else {}
    hand = json.load(open(HAND))
    by_hand = [k for keys in hand['keys'].values() for k in keys] + list(hand['by_name'])
    todo = [key for key in {*reports, *by_hand} if known.get(key) is None]
    for i in range(0, len(todo), 500):
        known.update(side_by_side(names_of, todo[i:i + 500], 16))
        json.dump(known, open(path, 'w'), ensure_ascii=False)
    print('names.json', len(known), flush=True)
    two_words = re.compile(r'[A-Z][a-z-]+ [a-z-]+')
    bare = [n for v in known.values() if v and not v['v']['pol'] for n in [re.sub(r' \([A-Z][^)]*\)', '', v['n']), *v['syn'][:12]]
            if two_words.fullmatch(n)]
    saved('wikidata.json', lambda: wikidata(sorted(set(bare))))
