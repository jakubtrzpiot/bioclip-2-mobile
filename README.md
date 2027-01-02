# BioCLIP 2 for the browser, and the animals of Poland

- [Photo model](#photo-model): the image part of BioCLIP 2, small enough for a phone's browser
- [Animal list](#animal-list): every animal reported in Poland since 2006, with the names the photo model can answer with

## Photo model

The image encoder of [BioCLIP 2](https://huggingface.co/imageomics/bioclip-2) by the Imageomics Institute, converted to ONNX, shrunk to 4 bits and cut into 8 parts that share one weights file. Each part is short enough for a phone's browser to run on its graphics chip with [ONNX Runtime Web](https://onnxruntime.ai).

The files are in [Releases](../../releases). An app downloads them from there, so published releases and their files must not be deleted or replaced. A new version gets a new release.

| File | Bytes | MD5 |
|---|---|---|
| bioclip-2.data | 193994752 | 4cbdf99b22f22390c5df2e1d4d9d58f9 |
| bioclip-2.8-0.onnx | 35206 | 608dcfb2427d5cb8ca342399b3405307 |
| bioclip-2.8-1.onnx | 33144 | 1604dff4c56d33f935c8caa195804764 |
| bioclip-2.8-2.onnx | 33144 | b1a2c337f24d89b37aeaf0c8ac6e2967 |
| bioclip-2.8-3.onnx | 33449 | 818cc84fc1f98674ca137cbe6ceb3e4b |
| bioclip-2.8-4.onnx | 33636 | 8de24657c256021f453952ce92fa0c47 |
| bioclip-2.8-5.onnx | 33639 | 3f95c5427b93a5ff14f5f6bb9ef2fb1f |
| bioclip-2.8-6.onnx | 33639 | bfd4d6bb1063deeda4f7612b5a64ee1d |
| bioclip-2.8-7.onnx | 34651 | b927940fd7576e8fbb0df773da357097 |

Licence: MIT, see LICENSE. The changes to the original are the conversion, the 4-bit weights and the split.

## Animal list

8,140 species: everything that eBird, iNaturalist, Observation.org and naturgucker reported in Poland since 2006, and some that were on the list before. 4,382 have a Polish name.

An app reads [`species/v1/index.json`](species/v1/index.json) first. It names the newest version, with the path, size and MD5 of its two files. When the names for the photo model stay the same, a new version points at the older `photo.table`. A version's folder is never changed or deleted, a new list gets a new folder. `v1` is the file format: a change that an older app can't read gets `v2` next to it.

### species.tsv

UTF-8, tab-separated, one species a line, no quotes. The first line names the columns, after [Darwin Core](https://dwc.tdwg.org/terms/) where it has a term. Lists are split with `|`. An empty cell means there is nothing known.

| Column | What it holds |
|---|---|
| taxonID | Our id. Never changes and is never removed, also when the Latin name changes |
| scientificName | Latin name, the one most reports use |
| vernacularName, vernacularNameEn | Polish and English name |
| group | birds, mammals, reptiles, amphibians, fish, insects or other |
| order, family | Latin names |
| taxonomicStatus | `accepted`, or `synonym` when the species was merged into another one |
| acceptedNameUsageID | The id it was merged into |
| aliases | More Polish and English names to find it by, a list |
| synonyms | More Latin names it is reported under, a list |
| col | Its keys in Catalogue of Life, a list |
| gbif | Its key in GBIF's older taxonomy, where known |
| reports | Reports in Poland since 2006 |
| months | Twelve numbers, January first: percent of the busiest month. From 100 reports up |
| iucn | IUCN Red List category |
| common, tame | `1` for a common species, and for farm animals and pets |
| photo | Its row in photo.table |
| sound | Its row in the output of BirdNET+ V3.0 |
| level | How rare it is in Poland, from 0 (everywhere) to 4 (exceptional). Birds, mammals, amphibians, reptiles and part of the insects; empty for the others and for tame ones |
| share | What the level comes from: its percent of the reports of its group (birds, mammals, insects, or amphibians and reptiles together), averaged over the 380 counties |

### photo.table

The names the photo model can answer with, written by the text part of BioCLIP 2. For n names: n float32 scales, then n rows of 768 int8 values, little-endian. The score of a photo for a name is `scale * (row . photo) / length(photo)`, and a softmax over all scores gives the chances. Rows are only added at the end.

### Making a new version

```
python3 species/build/fetch.py <cache>
python3 species/build/make.py <cache> species/v1/<last date>/species.tsv species/v1/<today>
python3 species/build/photo.py species/v1/<today> species/v1/<photo path in index.json> <BioCLIP 2 folder>
```

The first downloads what is needed, without any keys. The second makes the list, stops when an id would be lost or used twice, and leaves a report of what changed in the cache folder. The third needs PyTorch, open_clip and the original BioCLIP 2, adds the new names to the table, and points `index.json` at the new version. The levels are worked out apart: `make.py` keeps the ones a species has, and takes new ones from `<cache>/levels.json`. Corrections by hand are in `species/build/hand.json`.

### Sources

- Reports, months and Red List categories: [GBIF](https://www.gbif.org) occurrence counts for four datasets: [eBird](https://www.gbif.org/dataset/4fa7b334-ce0d-4e88-aaae-2e0c138d049e) (CC BY 4.0), [iNaturalist](https://www.gbif.org/dataset/50c9509d-22c7-4a22-a47d-8c48425ef4a7) (CC BY-NC 4.0), [Observation.org](https://www.gbif.org/dataset/8a863029-f435-446a-821e-275f4f641165) (CC BY-NC 4.0) and [naturgucker](https://www.gbif.org/dataset/6ac3f774-d9fb-4796-b3e9-92bf6c81c084) (CC BY 4.0). Only counts are used, no single report, photo or place.
- Names and classification: [Catalogue of Life](https://www.catalogueoflife.org) (CC BY 4.0), changed as described above
- Missing Polish names: [Wikidata](https://www.wikidata.org) (CC0)
- Polish names corrected and added by hand: [Komisja Faunistyczna](https://komisjafaunistyczna.pl/lista) (birds), [lepidoptera.eu](https://lepidoptera.eu) (moths and butterflies) and [Polish Wikipedia](https://pl.wikipedia.org)
- Name table: [BioCLIP 2](https://huggingface.co/imageomics/bioclip-2) (MIT)
