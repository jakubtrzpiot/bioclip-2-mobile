"""Makes the list: python3 make.py <cache> <previous list> <new folder>

The previous list is a species.tsv, or the app's old species.json the first time. Ids are never
changed or dropped. Stops without writing when a check fails; what changed goes to <cache>/report.md.
"""
import collections, csv, difflib, json, os, re, sys

CACHE, PREVIOUS, OUT = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__))
COLUMNS = ['taxonID', 'scientificName', 'vernacularName', 'vernacularNameEn', 'group', 'order', 'family',
           'taxonomicStatus', 'acceptedNameUsageID', 'aliases', 'synonyms', 'col', 'gbif', 'reports', 'months',
           'iucn', 'common', 'tame', 'photo', 'sound', 'level', 'share']
LISTS = {'aliases', 'synonyms', 'col', 'months'}
# A species needs this many reports for its months to mean something
SEASON_REPORTS = 100
# ... and this many to be a name the photo model may answer with
PHOTO_REPORTS = 5
# Birds and mammals not in the table yet are strays that look like common species, so the model doesn't get them
NO_PHOTO_ROW = {'birds', 'mammals'}
GROUPS = {'Aves': 'birds', 'Mammalia': 'mammals', 'Amphibia': 'amphibians', 'Insecta': 'insects',
          'Squamata': 'reptiles', 'Testudines': 'reptiles', 'Reptilia': 'reptiles'}
FISH = {'Teleostei', 'Actinopterygii', 'Actinopteri', 'Chondrostei', 'Petromyzonti', 'Elasmobranchii', 'Holostei',
        'Cladistii'}
STRICTNESS = ['DD', 'LC', 'NT', 'VU', 'EN', 'CR', 'EW']

read = lambda name: json.load(open(os.path.join(CACHE, name)))
counts, totals = read('months.json').values()
names, iucn, wikidata = read('names.json'), read('iucn.json'), read('wikidata.json')
hand = json.load(open(os.path.join(HERE, 'hand.json')))
# Rarity is worked out apart, from the reports in each of the 380 counties: id -> level, share
levels = read('levels.json') if os.path.exists(os.path.join(CACHE, 'levels.json')) else {}

plain = lambda name: re.sub(r' \([A-Z][^)]*\)', '', name)
species_name = lambda name: bool(re.fullmatch(r'[A-Z][a-z-]+ [a-z-]+', name))
slug = lambda latin: latin.lower().replace(' ', '-')

# "Corvus corone cornix Linnaeus, 1758" counts for "corvus corone"
reported = collections.Counter()
for name, count in read('reported.json').items():
    words = plain(name.capitalize()).lower().split()[:2]
    if len(words) == 2 and '/' not in name and '×' not in name and words[1] != 'x':
        reported[' '.join(words)] += count

# GBIF files these reports under the genus only, so they are counted by name and have no months
for key, latin in hand['by_name'].items():
    counts[key] = [0] * 12


def reports_of(key):
    return sum(counts.get(key, ())) or reported[hand['by_name'].get(key, '').lower()]


def previous():
    if PREVIOUS.endswith('.tsv'):
        rows = list(csv.DictReader(open(PREVIOUS), delimiter='\t', quoting=csv.QUOTE_NONE))
        return [{k: v.split('|') if k in LISTS and v else [] if k in LISTS else v for k, v in r.items()} for r in rows]
    old = json.load(open(PREVIOUS))
    keys = {v['n']: k for k, v in names.items() if v}
    synonym_keys = {plain(s): k for k, v in names.items() if v for s in v['syn']}
    rows = []
    for s in old:
        key = keys.get(s['nameLatin']) or next((k for k, v in names.items() if v and plain(v['n']) == s['nameLatin']), None)
        key = key or synonym_keys.get(s['nameLatin'])
        rows.append({
            'taxonID': s['id'], 'scientificName': s['nameLatin'],
            'vernacularName': '' if s['namePl'] == s['nameLatin'] else ' '.join(s['namePl'].split()), 'vernacularNameEn': s['nameEn'],
            'group': s['group'], 'taxonomicStatus': 'accepted', 'acceptedNameUsageID': '', 'aliases': s.get('aliases', []),
            'synonyms': s.get('synonyms', []), 'col': [key] if key else [], 'gbif': s.get('gbif', ''),
            'months': [str(m) for m in s.get('months', [])], 'iucn': s.get('iucn', ''), 'common': '1' if s.get('common') else '',
            'tame': '1' if s.get('tame') else '', 'photo': s.get('photo', ''), 'sound': s.get('sound', ''), 'level': ''})
    return rows


def polish_names(latin, key, info):
    """The best Polish name first."""
    known = [n for n in info['v']['pol'] if not re.search(r'[();,\d]', n)]
    for name in [latin, plain(info['n']), *info['syn'][:12]]:
        if not known and owner.get(name.lower(), key) == key:
            known += wikidata.get(name, [])
    out = []
    for name in known:
        words = name.strip().split()
        words = [w if w in hand['capitals'] else w.lower() for w in words]
        if words and ' '.join(words) != latin.lower():
            name = ' '.join(words)
            name = name[0].upper() + name[1:]
            if name not in out:
                out.append(name)
    if latin in hand['polish']:
        best = hand['polish'][latin]
        return [best, *[n for n in out if n != best]] if best else []
    return out


def season(months, group):
    """Percent of the busiest month; birds and mammals per report made that month, the rest by plain counts."""
    share = [a / max(b, 1) for a, b in zip(months, totals[group])] if group in totals else months
    return [str(round(100 * x / max(share))) for x in share]


def group_of(info):
    path = dict(info['c'])
    kind = path.get('class')
    if kind in FISH:
        return 'fish'
    if path.get('phylum') == 'Chordata' and kind not in GROUPS:
        raise SystemExit(f'No group for {info["n"]}: {path}')
    return GROUPS.get(kind, 'other')


rows = previous()
before = {r['taxonID']: dict(r) for r in rows}
for row in rows:
    if row['taxonID'] in hand['keys']:
        row['col'] = hand['keys'][row['taxonID']]
taken = {k for r in rows for k in r['col']}

# A name belongs to the species that has it as its own; a synonym two species share belongs to neither
owner = {}
for key, info in names.items():
    for synonym in {plain(s).lower() for s in info['syn']} if info else ():
        owner[synonym] = key if owner.get(synonym, key) == key else None
owner.update({plain(v['n']).lower(): k for k, v in names.items() if v})
ours = {n.lower() for r in rows for n in [r['scientificName'], *r['synonyms']]}
loose = {n: c for n, c in reported.items() if n not in owner and n not in ours}
distinct = set(hand['distinct'])


def names_in_use(key):
    """The other names the reports use for a species, with how often."""
    info = names[key]
    col, total = plain(info['n']), reports_of(key)
    found = {s: reported[s.lower()] for s in map(plain, info['syn'])
             if species_name(s) and s not in distinct and owner.get(s.lower()) == key and s.lower() not in ours}
    # Catalogue of Life bends endings to the genus where the reports don't: Uleiota planatus, planata
    rest = total - sum(found.values()) - reported[col.lower()]
    if rest > total * .3:
        genus, epithet = col.lower().split()[:2]
        for name, count in loose.items():
            if name.split()[0] == genus and abs(count - rest) <= max(1, rest * .2) and \
                    difflib.SequenceMatcher(None, name.split()[1], epithet).ratio() >= .7:
                found[name.capitalize()] = count
    return {n: c for n, c in found.items() if c and n != col}


for row in rows:
    # A species of ours keeps its name; the ones it is reported under are for finding it
    for name in sorted({n for k in row['col'] if names.get(k) for n in names_in_use(k)}):
        if name != row['scientificName'] and name not in row['synonyms']:
            row['synonyms'] = [*row['synonyms'], name]

# New species, the most reported first
fresh = []
for key, months in sorted(counts.items(), key=lambda item: (-reports_of(item[0]), item[0])):
    info = names.get(key)
    if key in taken or not info:
        continue
    col, others = hand['by_name'].get(key) or plain(info['n']), names_in_use(key)
    # The name the reports use, which is also the one people and field guides use
    latin = hand['latin'].get(col) or max([col, *sorted(others)], key=lambda n: reported[n.lower()])
    polish = polish_names(latin, key, info)
    english = [n for n in info['v']['eng'] if not re.search(r'[\[\](),]', n)]
    fresh.append({
        'taxonID': slug(latin), 'scientificName': latin, 'vernacularName': polish[0] if polish else '',
        'vernacularNameEn': next((n for n in english if ' ' in n), english[0] if english else ''), 'group': group_of(info),
        'taxonomicStatus': 'accepted', 'acceptedNameUsageID': '', 'aliases': polish[1:4],
        'synonyms': [n for n in [col, *sorted(others)] if n != latin], 'col': [key],
        'gbif': '', 'months': [], 'iucn': '', 'common': '', 'tame': '', 'photo': '', 'sound': '', 'level': ''})

# A Polish name belongs to one species: ours, then the most reported one
used = {r['vernacularName'].lower() for r in rows if r['vernacularName']}
repeated = []
for row in fresh:
    name = row['vernacularName'].lower()
    if name and name in used:
        repeated.append(f'{row["scientificName"]}: {row["vernacularName"]}')
        row['vernacularName'], row['aliases'] = '', []
    used.add(name)

rows += fresh
for row in rows:
    latin = row['scientificName']
    if latin in hand['polish']:
        row['vernacularName'] = hand['polish'][latin]
        row['aliases'] = [a for a in row['aliases'] if a.lower() != row['vernacularName'].lower()]
    row['aliases'] = [*row['aliases'], *(n for n in hand['also'].get(latin, []) if n not in row['aliases'])]
softer = []
for row in rows:
    own = [counts[k] for k in row['col'] if k in counts]
    months = [sum(m) for m in zip(*own)] if own else [0] * 12
    total = sum(map(reports_of, row['col'])) or reported[row['scientificName'].lower()]
    info = next((names[k] for k in row['col'] if names.get(k)), None)
    path = dict(info['c']) if info else {}
    row['order'], row['family'], row['reports'] = path.get('order', ''), path.get('family', ''), total
    if not row['months'] and sum(months) >= SEASON_REPORTS and not row['tame']:
        row['months'] = season(months, row['group'])
    codes = [c for c in [row['iucn'], *(iucn.get(k, '') for k in row['col'])] if c]
    if codes:
        strictest = max(codes, key=STRICTNESS.index)
        if row['iucn'] and iucn.get((row['col'] or [''])[0], row['iucn']) != strictest:
            softer.append(f'{row["vernacularName"]} ({row["scientificName"]}): kept {strictest}')
        row['iucn'] = strictest

for row in rows:
    row.setdefault('share', '')
    found = levels.get(row['taxonID'])
    if row['scientificName'] in hand['tame']:
        row['tame'], row['months'], row['level'], row['share'] = '1', [], '', ''
    elif found:
        row['level'], row['share'] = found['level'], f'{found["share"]:.10f}'.rstrip('0').rstrip('.') if 'share' in found else ''

photo = max([int(r['photo']) for r in rows if r['photo'] != ''], default=-1)
for row in rows:
    if row['photo'] == '' and row['reports'] >= PHOTO_REPORTS and row['group'] not in NO_PHOTO_ROW:
        photo += 1
        row['photo'] = photo

# --- checks: nothing is written when one fails
problems = []


def once(what, values):
    problems.extend(f'{what} twice: {v}' for v, n in collections.Counter(values).items() if n > 1)


once('id', [r['taxonID'] for r in rows])
once('Latin name', [r['scientificName'].lower() for r in rows])
once('Polish name', [r['vernacularName'].lower() for r in rows if r['vernacularName']])
once('key', [k for r in rows for k in r['col']])
once('photo row', [str(r['photo']) for r in rows if r['photo'] != ''])
once('sound row', [str(r['sound']) for r in rows if r['sound'] != ''])
everything = {r['taxonID']: r for r in rows}
problems += [f'not a species: {r["scientificName"]}' for r in rows if not species_name(r['scientificName'])]
problems += [f'id is gone: {i}' for i in before if i not in everything]
problems += [f'merged into nothing: {r["taxonID"]}' for r in rows
             if r['taxonomicStatus'] == 'synonym' and r['acceptedNameUsageID'] not in everything]
if sorted(int(r['photo']) for r in rows if r['photo'] != '') != list(range(photo + 1)):
    problems.append('photo rows have a gap')
problems += [f'tab or line break in {r["taxonID"]}' for r in rows for c in COLUMNS
             if re.search(r'[\t\n\r]', '|'.join(r[c]) if c in LISTS else str(r[c]))]
latins = {r['scientificName'].lower(): r['taxonID'] for r in rows}
for row in rows:
    row['synonyms'] = [s for s in row['synonyms'] if latins.get(s.lower(), row['taxonID']) == row['taxonID']]
once('synonym', [s.lower() for r in rows for s in set(r['synonyms'])])
if problems:
    raise SystemExit('Nothing written:\n' + '\n'.join(problems))

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, 'species.tsv'), 'w') as file:
    file.write('\t'.join(COLUMNS) + '\n')
    for row in rows:
        file.write('\t'.join('|'.join(row[c]) if c in LISTS else str(row[c]) for c in COLUMNS) + '\n')

new = [r for r in rows if r['taxonID'] not in before]
renamed = [f'{before[i]["scientificName"]} is now {everything[i]["scientificName"]}' for i in before
           if before[i]['scientificName'] != everything[i]['scientificName']]
unkeyed = [f'{r["vernacularName"]} ({r["scientificName"]})' for r in rows if not r['col']]
listed = {n.lower() for r in rows for n in [r['scientificName'], *r['synonyms']]}
unlisted = [f'{n}: {c}' for n, c in sorted(reported.items(), key=lambda item: -item[1])
            if c >= PHOTO_REPORTS and n not in listed and owner.get(n) not in counts and re.fullmatch('[a-z-]+ [a-z-]+', n)]
by_group = collections.Counter(r['group'] for r in new)
named = collections.Counter(r['group'] for r in new if r['vernacularName'])
REPORT = os.path.join(CACHE, 'report.md')
with open(REPORT, 'w') as file:
    file.write(f'# {len(rows)} species, {len(new)} new\n\n| Group | New | With a Polish name |\n|---|---|---|\n')
    file.writelines(f'| {g} | {n} | {named[g]} |\n' for g, n in by_group.most_common())
    file.write(f'\nPolish name: {sum(bool(r["vernacularName"]) for r in rows)}. Photo model: {photo + 1} names.\n')
    for title, lines in (('Renamed', renamed), ('Without a key, so counted by name', unkeyed),
                         ('Polish name left out, another species has it', repeated),
                         ('Reported names that no species has', unlisted),
                         ('Threat category kept, GBIF has a milder one or none', softer)):
        file.write(f'\n## {title}: {len(lines)}\n' + ''.join(f'- {line}\n' for line in lines))
print(open(REPORT).read())
