"""Makes the photo model's name table: python3 photo.py <version folder> <previous table> <BioCLIP 2 folder>

The version folder is species/v1/<date> with its species.tsv. Rows of the previous table (photo.table,
or bioclip-2-wide.head the first time) are kept as they are; new names are written by the model's text
half (hf.co/imageomics/bioclip-2). Then writes species/v1/index.json, which makes this version the live one.
Without new names there is no new table: the index keeps pointing at the previous one.

The table: a float32 scale per name, then 768 int8 per name. Score of a photo = scale * (row . photo) / |photo|,
the same number the model's own text half gives, times 100.
"""
import csv, hashlib, json, os, sys
import numpy as np

FOLDER, PREVIOUS, MODEL = sys.argv[1:4]
SIZE = 768


def packed(rows):
    scale = np.abs(rows).max(1, keepdims=True) / 127
    return scale[:, 0].astype('<f4'), np.round(rows / scale).astype(np.int8)


def previous():
    data = open(PREVIOUS, 'rb').read()
    if PREVIOUS.endswith('.table'):
        count = len(data) // (SIZE + 4)
        return np.frombuffer(data, '<f4', count), np.frombuffer(data, np.int8, offset=count * 4).reshape(count, SIZE)
    # The old file is float32 with a bias per name at the end, all zero
    values = np.frombuffer(data, '<f4')
    count = len(values) // (SIZE + 1)
    assert not values[count * SIZE:].any()
    return packed(values[:count * SIZE].reshape(count, SIZE))


def prompt(row):
    english = row['vernacularNameEn']
    return f'a photo of {row["scientificName"]}' + (f' with common name {english}.' if english else '.')


table = os.path.join(FOLDER, 'photo.table')
listed = list(csv.DictReader(open(os.path.join(FOLDER, 'species.tsv')), delimiter='\t', quoting=csv.QUOTE_NONE))
rows = sorted((r for r in listed if r['photo']), key=lambda r: int(r['photo']))
assert [int(r['photo']) for r in rows] == list(range(len(rows)))
scales, values = previous()
new = rows[len(scales):]
if new:
    import open_clip, torch
    model, _, _ = open_clip.create_model_and_transforms(f'local-dir:{MODEL}')
    words = open_clip.get_tokenizer(f'local-dir:{MODEL}')
    model.eval()
    made = []
    with torch.inference_mode():
        for i in range(0, len(new), 64):
            text = model.encode_text(words([prompt(r) for r in new[i:i + 64]]))
            made.append((100 * torch.nn.functional.normalize(text, dim=-1)).float().numpy())
    more = packed(np.concatenate(made))
    scales, values = np.concatenate([scales, more[0]]), np.concatenate([values, more[1]])
assert len(scales) == len(rows)
if new or not PREVIOUS.endswith('.table'):
    with open(table, 'wb') as file:
        file.write(scales.astype('<f4').tobytes() + values.tobytes())
else:
    table = PREVIOUS


def entry(path):
    data = open(path, 'rb').read()
    return {'path': '/'.join(os.path.abspath(path).split(os.sep)[-2:]), 'bytes': len(data), 'md5': hashlib.md5(data).hexdigest()}


version = os.path.basename(os.path.normpath(FOLDER))
index = {'version': version, 'species': entry(os.path.join(FOLDER, 'species.tsv')), 'photo': entry(table)}
with open(os.path.join(os.path.dirname(os.path.normpath(FOLDER)), 'index.json'), 'w') as file:
    file.write(json.dumps(index, indent=2) + '\n')
print(len(rows), 'names,', len(new), 'new')
