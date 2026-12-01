"""Random spectrum / bond-graph pilot. The only label reader is score()."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import statistics
import subprocess
import sys
import time
import tempfile

import torch
from torch import nn
from torch.nn import functional as F
from torch.nn.utils.rnn import pad_sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'outputs/fold0_fp_prior_validation_20261110_01/inputs/casmi26-v3-models/code'))
from casmi import chem

CONFIG = dict(seed=20261202, batch=32, steps=2000, temperature=.1, lr=3e-4, wd=.01)
OFFICIAL_SHA = '9423f90ec08b941a9646b535bf0606183e86ff0c5a297978f5a70693d41bcd98'
AUTHORITY = ROOT/'outputs/fold0_fp_prior_validation_20261110_01/inputs/casmi26-identity-disjoint-validation-folds/structures.parquet'
AUTHORITY_SHA = '7c16c4968a15956e94eba58e3ff94d4a6c2f6899b10a2f2824047601a46bd6c8'
SOURCE = Path(__file__).resolve()
UNITS = ('eV', 'NCE', 'V', 'unknown', 'missing')
# Additional precursor adducts observed in the selected official training rows.
EXTRA_CHARGES = {'[M+Na2]2+': 2, '[M+C2H3NNa]+': 1, '[3M+Ca]2+': 2}
ADDUCT_VOCAB = (*chem.ADDUCT_LIST, *EXTRA_CHARGES)
SPEC_FIELDS = {'precursor_mz', 'charge', 'adduct', 'ce_value', 'ce_unit', 'mz', 'intensity'}
BIND = ('row_id', 'smiles', 'score_key', 'identity_group', 'component_id', 'source', 'fold', 'split')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def ref(path):
    return dict(path=path.name, sha256=sha(path))


def checked(root, binding):
    path = root / binding['path']
    require(sha(path) == binding['sha256'], f'SHA mismatch: {path}')
    return path


def jsonlines(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def manifest(path):
    m = read(path)
    require(m.get('status') == 'CPU_READY', f"CPU_READY manifest required, received {m.get('status')!r}")
    require(m.get('schema') == 'own_graph_v1' and m['purpose'] in ('fixture', 'production'),
            'unknown manifest schema or purpose')
    return m


def check_native_prep(m, root):
    if m['purpose'] == 'production':
        require('native_prep' in m, 'missing native prep binding')
        path = checked(root, m['native_prep'])
        native = read(path)
        require(native['status'] == 'CPU_READY' and native['decision'] != 'NO_GO',
                'native prep manifest has not cleared the fresh split')
        ready_sha = native['artifacts']['CPU_READY.json']['sha256']
        ready = read(checked(path.parent, dict(path='CPU_READY.json', sha256=ready_sha)))
        require(ready['status'] == 'CPU_READY' and ready['decision'] != 'NO_GO'
                and ready['fresh_split_ready'] is True and ready['training_candidates_ready'] is True,
                'native prep readiness receipt incomplete')


@lru_cache(maxsize=32768)
def molecule(smiles):
    import rdkit
    from rdkit import Chem
    from rdkit.Chem import rdMolDescriptors
    from baseline import TAUTOMERS, canonical_key

    require(rdkit.__version__ == '2026.03.3', 'use the project canonicalization environment')
    key = canonical_key(smiles)
    require(key and key == chem.score_key(smiles), 'unresolved official score key')
    mol = Chem.MolFromSmiles(smiles)
    Chem.RemoveStereochemistry(mol)
    mol = TAUTOMERS.Canonicalize(mol)
    return key, rdMolDescriptors.CalcMolFormula(mol), mol


def identity_token(field, value):
    return hashlib.sha256(f'{field}:{value}'.encode()).hexdigest()


def identity_pair(row):
    if 'score_key_token' in row:
        pair = row['score_key_token'], row['identity_group_token']
        require(all(re.fullmatch('[0-9a-f]{64}', v) for v in pair), 'invalid opaque identity')
        return pair
    require(re.fullmatch('[A-Z]{14}', row['score_key']) and type(row['identity_group']) is int,
            'invalid score_key or identity_group')
    return tuple(identity_token(f, row[f]) for f in ('score_key', 'identity_group'))


def check_isolation(rows):
    owners = {}
    components = {}
    for r in rows:
        split, component = r['split'], r['component_id']
        require(split in ('train', 'dev', 'lockedtest', 'history') and
                isinstance(component, str) and component, 'invalid split or component')
        for field, value in zip(('score_key', 'identity_group', 'component_id'), (*identity_pair(r), component)):
            token = field, value
            require(owners.setdefault(token, split) == split, f'cross-split identity: {field}')
            require(components.setdefault(token, component) == component, 'fragmented identity component')


def mine_negatives(rows):
    from rdkit import DataStructs
    from rdkit.Chem import rdFingerprintGenerator

    check_isolation(rows)
    family, owner, fingerprints = defaultdict(dict), {}, {}
    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    seen, counts = set(), Counter()
    for r in rows:
        require(set(r) == set(BIND), 'unexpected training identity or supervision fields')
        key, formula, mol = molecule(r['smiles'])
        require(r['score_key'] == key and r['split'] == 'train' and type(r['fold']) is int
                and r['fold'] in (0, 2, 3, 4) and r['source'] in ('gnps', 'riken'),
                'invalid training source/fold/key')
        idx = r['row_id']
        require(type(idx) is int and idx >= 0 and idx not in seen, 'invalid or duplicate physical row')
        seen.add(idx)
        comp = r['component_id']
        counts[comp] += 1
        require(counts[comp] <= 4 and len(counts) <= 8192, 'training identity cap exceeded')
        owner[key] = comp
        if key not in fingerprints:
            fingerprints[key] = generator.GetFingerprint(mol)
            family[formula][key] = comp
    result = {}
    for members in family.values():
        keys = sorted(members)
        fps = [fingerprints[k] for k in keys]
        for key in keys:
            similarities = DataStructs.BulkTanimotoSimilarity(fingerprints[key], fps)
            used, hard = {owner[key]}, []
            for _, k in sorted(zip(similarities, keys), key=lambda pair: (-pair[0], pair[1])):
                if owner[k] not in used:
                    used.add(owner[k])
                    hard.append(k)
                    if len(hard) == 7:
                        break
            if len(hard) >= 2:
                result[key] = hard
    return result


def signed_charge(adduct):
    if adduct in EXTRA_CHARGES:
        return EXTRA_CHARGES[adduct]
    require(adduct in chem.ADDUCTS, 'unresolved precursor adduct')
    _, z, _, sign = chem.ADDUCTS[adduct]
    return sign * z


def spectrum_features(s):
    require(set(s) == SPEC_FIELDS, 'unexpected spectral fields')
    precursor, adduct = s['precursor_mz'], s['adduct']
    require(math.isfinite(precursor) and precursor > 0, 'invalid precursor')
    charge = signed_charge(adduct)
    require(s['charge'] == charge, 'charge and adduct disagree')
    require(len(s['mz']) == len(s['intensity']), 'unaligned peaks')
    peaks = [(m, i) for m, i in zip(s['mz'], s['intensity'])
             if math.isfinite(m) and math.isfinite(i) and m > 0 and i > 0]
    peaks.sort(key=lambda pair: -pair[1])
    require(peaks, 'spectrum has no usable peaks')
    base = peaks[0][1]
    # Both mass channels are in Th / 1000. Delta m/z is a loss proxy for multicharged ions.
    x = torch.tensor([[m / 1000, (precursor - m) / 1000, math.sqrt(i / base)]
                      for m, i in peaks[:100]], dtype=torch.float32)
    unit, value = s['ce_unit'], s['ce_value']
    require(unit in UNITS and (value is None or math.isfinite(value)) and
            (unit != 'missing' or value is None), 'invalid collision energy')
    meta = [precursor / 1000, charge, 0. if value is None else value / 100,
            float(value is None)] + [float(unit == u) for u in UNITS]
    meta.extend(float(adduct == a) for a in ADDUCT_VOCAB)
    return x, torch.tensor(meta, dtype=torch.float32)


def batch_spectra(rows):
    peaks, meta = zip(*rows)
    x = pad_sequence(peaks, batch_first=True)
    mask = torch.arange(x.shape[1])[None, :] < torch.tensor([len(p) for p in peaks])[:, None]
    return x, mask, torch.stack(meta)


def graph_features(smiles):
    mol = molecule(smiles)[2]
    atoms = [[a.GetAtomicNum(), a.GetFormalCharge(), int(a.GetIsAromatic())] for a in mol.GetAtoms()]
    require(atoms, 'empty molecular graph')
    edges, bonds = [], []
    for bond in mol.GetBonds():
        i, j = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        edges.extend([(i, j), (j, i)])
        bonds.extend([[bond.GetBondTypeAsDouble(), float(bond.GetIsAromatic())]] * 2)
    return (torch.tensor(atoms, dtype=torch.long), torch.tensor(edges, dtype=torch.long).reshape(-1, 2).T,
            torch.tensor(bonds, dtype=torch.float32).reshape(-1, 2))


def batch_graphs(graphs):
    atoms, edges, bonds, ids = [], [], [], []
    offset = 0
    for i, (a, e, b) in enumerate(graphs):
        atoms.append(a)
        edges.append(e + offset)
        bonds.append(b)
        ids.append(torch.full((len(a),), i, dtype=torch.long))
        offset += len(a)
    return torch.cat(atoms), torch.cat(edges, 1), torch.cat(bonds), torch.cat(ids), len(graphs)


class DualEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        n_meta = 4 + len(UNITS) + len(ADDUCT_VOCAB)
        self.peaks = nn.Sequential(nn.Linear(3 + n_meta, 128), nn.SiLU(), nn.Linear(128, 128), nn.SiLU())
        self.attention = nn.Linear(128, 1)
        self.elements = nn.Embedding(119, 128)
        self.atom_state = nn.Linear(2, 128)
        self.messages = nn.ModuleList(nn.Linear(130, 128) for _ in range(3))
        self.updates = nn.ModuleList(nn.Linear(256, 128) for _ in range(3))

    def spectrum(self, batch):
        x, mask, meta = batch
        h = self.peaks(torch.cat((x, meta[:, None, :].expand(-1, x.size(1), -1)), dim=-1))
        weights = self.attention(h).squeeze(-1).masked_fill(~mask, -torch.inf).softmax(1)
        return F.normalize((h * weights.unsqueeze(-1)).sum(1))

    def graph(self, batch):
        atoms, (src, dst), bonds, ids, n = batch
        h = self.elements(atoms[:, 0]) + self.atom_state(atoms[:, 1:].float())
        for message, update in zip(self.messages, self.updates):
            m = F.silu(message(torch.cat((h[src], bonds), dim=1)))
            agg = torch.zeros_like(h).index_add_(0, dst, m)
            h = h + F.silu(update(torch.cat((h, agg), dim=1)))
        pooled = h.new_zeros(n, 128).index_add_(0, ids, h)
        return F.normalize(pooled)

    def forward(self, spectra, graphs):
        return self.spectrum(spectra), self.graph(graphs)


def candidate_fields(items):
    keys, formulas = [], []
    for c in items:
        require(set(c) == {'score_key', 'smiles', 'source'} and c['source'] in ('pool', 'pubchem'),
                'unexpected candidate fields/source')
        k, formula, _ = molecule(c['smiles'])
        require(k == c['score_key'], 'candidate official key mismatch')
        keys.append(k)
        formulas.append(formula)
    require(len(set(keys)) == len(keys) <= 25, 'duplicate or oversized candidate list')
    return keys, formulas


def permute(keys, formulas, scores):
    require(len(keys) == len(scores) and all(math.isfinite(s) for s in scores), 'invalid cosine scores')
    groups = defaultdict(list)
    for i, formula in enumerate(formulas):
        groups[formula].append(i)
    order = keys.copy()
    for slots in groups.values():
        for dest, src in zip(slots, sorted(slots, key=lambda i: -scores[i])):
            order[dest] = keys[src]
    return order


def rerank(items, scores):
    return permute(*candidate_fields(items), scores)


def native_spectrum(raw):
    adduct = raw['adduct']
    charge = signed_charge(adduct)
    require(raw['ionization_mode'] == ('positive' if charge > 0 else 'negative'), 'row polarity mismatch')
    ev = [v for v in (raw['collision_energy_ev'] or []) if v is not None and math.isfinite(v)]
    if ev:
        value, unit = statistics.median(ev), 'eV'
    else:
        original, unit = raw['collision_energy_orig'], raw['collision_energy_orig_units'] or 'missing'
        unit = unit if unit in UNITS else 'unknown'
        match = re.fullmatch(r'([+-]?(?:\d+\.?\d*|\.\d+))\s*(eV|V|NCE|%)?',
                             original.strip(), re.IGNORECASE) if original is not None else None
        value = None
        if match and unit != 'missing':
            suffix = (match[2] or '').upper()
            if not suffix or suffix == unit.upper() or (suffix == '%' and unit == 'NCE'):
                value = float(match[1])
    return dict(precursor_mz=raw['precursor_mz'], charge=charge, adduct=adduct,
                mz=raw['ms2_mzs'], intensity=raw['ms2_normalized_intensities'], ce_unit=unit, ce_value=value)


def check_native_membership(path, rows):
    import pyarrow.parquet as pq
    fields = ['physical_row', 'scorekey', 'identity_group', 'ingest_lib']
    table = pq.read_table(path, columns=fields, use_threads=False)
    bound = Counter(zip(*(table[name].to_pylist() for name in fields)))
    actual = Counter((r['row_id'], r['score_key'], r['identity_group'], r['source']) for r in rows)
    require(actual == bound, 'native training membership differs from normalized rows')


def verify_training_authority(rows, authority):
    import pyarrow.parquet as pq
    smiles = sorted({r['smiles'] for r in rows})
    fields = ['smiles', 'scorer_key', 'identity_group', 'fold_identity']
    selected = pq.read_table(authority, columns=fields, filters=[('smiles', 'in', smiles)], use_threads=False)
    identities = defaultdict(set)
    for r in selected.to_pylist():
        identities[r['smiles']].add((r['scorer_key'], r['identity_group'], r['fold_identity']))
    for r in rows:
        require(identities[r['smiles']] == {(r['score_key'], r['identity_group'], r['fold'])},
                f"training identity differs from exact-SMILES authority at row {r['row_id']}")


PHYSICAL = ['ingest_lib', 'ionization_mode', 'adduct', 'precursor_mz', 'ms2_mzs',
            'ms2_normalized_intensities', 'collision_energy_ev', 'collision_energy_orig',
            'collision_energy_orig_units']


def physical_rows(path, ids, columns):
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(path)
    wanted = sorted(ids)
    offset = cursor = 0
    for group in range(pf.num_row_groups):
        end = offset + pf.metadata.row_group(group).num_rows
        if cursor < len(wanted) and wanted[cursor] < end:
            for batch in pf.iter_batches(batch_size=1024, row_groups=[group], columns=columns, use_threads=False):
                while cursor < len(wanted) and wanted[cursor] < offset + len(batch):
                    idx = wanted[cursor]
                    raw = batch.slice(idx - offset, 1).to_pylist()[0]
                    yield idx, raw
                    cursor += 1
                offset += len(batch)
        offset = end
    require(cursor == len(wanted), 'physical row outside official table')


def training_spectra(path, rows):
    by_row = {r['row_id']: r for r in rows}
    spectra = {}
    for idx, raw in physical_rows(path, by_row, PHYSICAL + ['normalized_smiles']):
        r = by_row[idx]
        require(raw['ingest_lib'] == r['source'] and raw['normalized_smiles'] == r['smiles'],
                f'physical row source/structure mismatch: {idx}')
        spectra[idx] = spectrum_features(native_spectrum(raw))
    return spectra


def blind_provenance(path, queries, allocation):
    ids = {str(q['query_id']): [s['row_id'] for s in q['spectra']] for q in queries}
    require(ids == allocation, 'physical query allocation differs from isolation audit')
    by_row = {s['row_id']: s for q in queries for s in q['spectra']}
    sources = {}
    # The physical projection excludes structures, formula, identity and labels.
    for idx, raw in physical_rows(path, by_row, PHYSICAL):
        given = spectrum_features({k: by_row[idx][k] for k in SPEC_FIELDS})
        native = spectrum_features(native_spectrum(raw))
        require(all(torch.equal(a, b) for a, b in zip(given, native)), f'blind physical spectrum mismatch: {idx}')
        sources[idx] = raw['ingest_lib']
    return sources


def data_path(m, root):
    binding = m['train_data']
    path = (root / binding['path']).resolve()
    st = path.stat()
    require(st.st_size == binding['bytes'] and st.st_mtime_ns == binding['mtime_ns'], 'train table stat changed')
    if m['purpose'] == 'production':
        require(path == (ROOT/'data/train.parquet').resolve() and binding['sha256'] == OFFICIAL_SHA
                and (st.st_size, st.st_mtime_ns) == (3033286496, 1789454015000000000),
                'official train table identity mismatch')
    return path


def blind_queries(m, root, split):
    queries = jsonlines(checked(root, m['queries'][split]))
    seen, seen_rows = set(), set()
    for q in queries:
        require(set(q) == {'query_id', 'spectra', 'candidates'} and type(q['query_id']) is int
                and q['query_id'] not in seen, 'invalid or duplicate blind query')
        seen.add(q['query_id'])
        require(q['spectra'] or not q['candidates'], 'candidates with no observed spectra')
        for s in q['spectra']:
            require(set(s) == SPEC_FIELDS | {'row_id'} and type(s['row_id']) is int
                    and s['row_id'] >= 0 and s['row_id'] not in seen_rows, 'invalid blind physical row')
            seen_rows.add(s['row_id'])
        candidate_fields(q['candidates'])
    if m['purpose'] == 'production':
        from importlib.util import module_from_spec, spec_from_file_location
        spec = spec_from_file_location('own_frozen_policy', ROOT/'outputs/candidate_fusion_20261119_01/evaluate.py')
        policy = module_from_spec(spec)
        spec.loader.exec_module(policy)
        source = jsonlines(checked(root, m['baseline_candidates'][split]))
        generation = read(checked(root, m['generation'][split]))
        require(generation['candidate_sha256'] == m['baseline_candidates'][split]['sha256']
                and generation['labels_opened'] is False and generation['fold'] == 'fold1',
                'candidate generation receipt mismatch')
        if split == 'history':
            require(generation['candidate_sha256'] == 'adb9df88208996752ab1a07f80a42c689ff6dd467d43fd83761e53827d18a3c6',
                    'historical candidates changed')
        else:
            require(generation['ruler2_pool'] and generation['ood_removal_verified'] is True and
                    all(r['pool_ppm'] == 10 for r in source), 'expected explicit OOD pool and 10 ppm')
            pool = (root / generation['ruler2_pool']).resolve()
            audit = read(checked(root, generation['pool_audit']))
            require(audit['split'] == split and audit['queries_sha256'] == m['queries'][split]['sha256']
                    and audit['query_ids'] == [q['query_id'] for q in queries] and audit['excluded_ood_overlap'] == 0,
                    'split pool receipt differs from measured queries or OOD membership')
            require(set(audit['files']) == {'pool_meta.parquet', 'pool_fp.npy', 'fp_bits.npy'},
                    'incomplete reduced pool')
            for name, binding in audit['files'].items():
                require(binding['path'] == name, 'wrong reduced pool filename')
                checked(pool, binding)
        original = {r['query_id']: policy.rank('alternate2_1', r) for r in source}
        sources = {}
        for r in source:
            origins = {}
            # The native policy returns keys only. Bind source at the first selected appearance.
            pool, pc = r['a_top25'], r['pubchem_shortlist']
            for lane, origin in ((pool, 'pool'), (pc, 'pubchem')):
                require(all(tag == origin for _, _, tag in lane), 'invalid native candidate origin')
            for i in range(25):
                for key, _, origin in pool[2*i:2*i+2] + pc[i:i+1]:
                    origins.setdefault(key, origin)
            sources[r['query_id']] = origins
        skipped = set(generation['skipped'])
        require(len(original) == len(source) and not skipped.intersection(original)
                and set(original) | skipped == seen, 'candidate generator query mismatch')
        for q in queries:
            qid = q['query_id']
            require(original.get(qid, []) == [c['score_key'] for c in q['candidates']] and
                    all(sources[qid][c['score_key']] == c['source'] for c in q['candidates']),
                    'candidate set/order/source differs from frozen alternate2_1')
    return queries


def packed_query(q):
    items = q['candidates']
    keys, formulas = candidate_fields(items)
    return dict(query_id=q['query_id'], row_ids=[s['row_id'] for s in q['spectra']], keys=keys, formulas=formulas,
                spectra=[spectrum_features({k: s[k] for k in SPEC_FIELDS}) for s in q['spectra']],
                graphs=[graph_features(c['smiles']) for c in items])


def prepare(path, out):
    m, root = manifest(path), path.parent
    check_native_prep(m, root)
    rows = jsonlines(checked(root, m['train_rows']))
    iso = jsonlines(checked(root, m['isolation']))
    check_isolation(iso)
    if m['purpose'] == 'production':
        fields = {'score_key_token', 'identity_group_token', 'component_id', 'split', 'fold', 'arm', 'query_ids'}
        require(all(set(r) == fields for r in iso), 'isolation inventory requires opaque identifiers')
    inventory = {(*identity_pair(r), r['component_id'], r['split']) for r in iso}
    require(all((*identity_pair(r), r['component_id'], 'train') in inventory for r in rows),
            'training row missing from bound isolation inventory')
    table = data_path(m, root)
    if m['purpose'] == 'production':
        require(sha(table) == OFFICIAL_SHA, 'official physical train table SHA mismatch')
        require(sha(AUTHORITY) == AUTHORITY_SHA, 'official structure authority changed')
        native_path = checked(root, m['native_prep'])
        row_sha = read(native_path)['artifacts']['train_rows.parquet']['sha256']
        check_native_membership(checked(native_path.parent, dict(path='train_rows.parquet', sha256=row_sha)), rows)
        verify_training_authority(rows, AUTHORITY)
    negatives = mine_negatives(rows)
    spectra = training_spectra(table, rows)
    graphs = {}
    groups = defaultdict(list)
    for r in rows:
        k = r['score_key']
        if k not in graphs:
            graphs[k] = graph_features(r['smiles'])
        if k in negatives:
            groups[r['component_id']].append((r['row_id'], k))
    require(groups, 'no eligible anchor identities')
    if m['purpose'] == 'production':
        audit = read(checked(root, m['isolation_audit']))
        require(audit['historical_sources_complete'] is True and audit['all_components_verified'] is True
                and audit['manifest_train_rows_sha256'] == m['train_rows']['sha256']
                and audit['inventory_sha256'] == m['isolation']['sha256'], 'incomplete isolation audit')
        for split, n in [('dev', 128), ('lockedtest', 512)]:
            parts = [r for r in iso if r['split'] == split]
            arms = {arm: {r['component_id'] for r in parts if r['arm'] == arm} for arm in ('control', 'ood')}
            owners = {}
            for r in parts:
                require(r['query_ids'] and all(owners.setdefault(qid, r['component_id']) == r['component_id']
                        for qid in r['query_ids']), 'ambiguous or missing query allocation')
            require(all(r['fold'] == 1 and r['arm'] in arms for r in parts) and
                    all(len(v) == n for v in arms.values()) and not arms['control'] & arms['ood'],
                    f'invalid {split} cohort')
        require(len(groups) >= CONFIG['batch'] and {'dev', 'lockedtest'} <= set(m['queries']),
                'incomplete production training or blind cohorts')
    # Only label-free metadata and spectra enter these caches, including for the locked split.
    blind = {}
    seen_row_ids = set(spectra)
    for split in m['queries']:
        require(split in ('dev', 'lockedtest', 'history'), 'unknown blind partition')
        queries = blind_queries(m, root, split)
        blind[split] = [packed_query(q) for q in queries]
        if m['purpose'] == 'production':
            sources = blind_provenance(table, queries, audit['physical_rows'][split])
            for q in blind[split]:
                q['row_sources'] = [sources[i] for i in q['row_ids']]
            expected = {i for r in iso if r['split'] == split for i in r['query_ids']}
            require(expected == {q['query_id'] for q in blind[split]}, 'incomplete blind query inventory')
        ids = {i for q in blind[split] for i in q['row_ids']}
        require(not ids & seen_row_ids, 'physical rows overlap between partitions')
        seen_row_ids.update(ids)
    out.mkdir(parents=True, exist_ok=False)
    pack = out/'training.pt'
    torch.save(dict(graphs=graphs, spectra=spectra, groups=dict(groups), negatives=negatives,
                    rows=[{k: r[k] for k in BIND} for r in rows]), pack)
    qrefs = {}
    for split, queries in blind.items():
        qp = out/f'{split}_blind.pt'
        torch.save(queries, qp)
        qrefs[split] = ref(qp)
    write(out/'VERIFIED.json', dict(schema='own_graph_verified_v1', purpose=m['purpose'],
          manifest_sha256=sha(path), code_sha256=sha(SOURCE), config=CONFIG, rows=len(rows), anchors=len(groups),
          training=ref(pack), blind=qrefs, blind_counts={s: len(q) for s, q in blind.items()}))


def verified(path, receipt):
    m, v = manifest(path), read(receipt)
    require(v['schema'] == 'own_graph_verified_v1' and v['manifest_sha256'] == sha(path)
            and v['config'] == CONFIG and v['code_sha256'] == sha(SOURCE) and v['purpose'] == m['purpose'],
            'verified receipt differs from manifest/config/code')
    check_native_prep(m, path.parent)
    return m, v


def training_gate(path, receipt, approval, mode):
    m, v = verified(path, receipt)
    require(m['purpose'] == 'production', 'fixture cannot authorize production GPU use')
    require(mode in ('train', 'probe'), 'unknown approval scope')
    a = read(approval)
    require(a['approved'] is True and a['mode'] == mode and a['approved_by'] and
            a['manifest_sha256'] == sha(path) and a['verified_sha256'] == sha(receipt) and
            a['gpu_uuid'].startswith('GPU-') and a['other_reserved_mib'] >= 0 and a['headroom_mib'] > 0
            and a['peak_mib'] > 0 and
            datetime.fromisoformat(a['expires_utc'].replace('Z', '+00:00')) > datetime.now(timezone.utc),
            'GPU resource approval invalid, stale or not scoped to this run')
    data_path(m, path.parent)
    require(sha(AUTHORITY) == AUTHORITY_SHA, 'official structure authority changed')
    for field in ('isolation', 'train_rows', 'isolation_audit'):
        checked(path.parent, m[field])
    for split in m['queries']:
        checked(path.parent, m['queries'][split])
        checked(path.parent, m['baseline_candidates'][split])
        checked(path.parent, m['generation'][split])
    checked(receipt.parent, v['training'])
    for b in v['blind'].values():
        checked(receipt.parent, b)
    if mode == 'train':
        probe = read(checked(approval.parent, a['probe']))
        require(probe['schema'] == 'own_graph_probe_v1' and probe['pass'] is True and
                probe['verified_sha256'] == sha(receipt) and probe['gpu_uuid'] == a['gpu_uuid'] and
                probe['peak_process_mib'] <= a['peak_mib'], 'probe does not support this training allocation')
    return v, a


def on_device(batch, device):
    return tuple(t.to(device) if isinstance(t, torch.Tensor) else t for t in batch)


def training_batch(pack, rng, stress=None):
    groups, hard = pack['groups'], pack['negatives']
    pairs = stress if stress is not None else [
        rng.choice(groups[c]) for c in rng.sample(list(groups), CONFIG['batch'])]
    rows = [pack['spectra'][i] for i, _ in pairs]
    choices = [[key, *hard[key]] for _, key in pairs]
    graph_keys = list(dict.fromkeys(key for keys in choices for key in keys))
    index = {key: i for i, key in enumerate(graph_keys)}
    indices = pad_sequence([torch.tensor([index[k] for k in keys]) for keys in choices],
                           batch_first=True, padding_value=-1)
    return batch_spectra(rows), batch_graphs([pack['graphs'][k] for k in graph_keys]), indices


def stress_batch(pack):
    def size(pair):
        _, key = pair
        keys = [key, *pack['negatives'][key]]
        return len(keys), sum(len(pack['graphs'][k][0]) for k in keys)
    largest = sorted((max(rows, key=size) for rows in pack['groups'].values()), key=size, reverse=True)
    require(size(largest[0])[0] == 8, 'probe needs anchors with seven hard negatives')
    return largest[:CONFIG['batch']]


def step(model, optimizer, pack, rng, device, stress=None):
    s, g, indices = training_batch(pack, rng, stress)
    indices = indices.to(device)
    spectra, graphs = model(on_device(s, device), on_device(g, device))
    scores = (spectra[:, None, :] * graphs[indices.clamp_min(0)]).sum(-1) / CONFIG['temperature']
    scores = scores.masked_fill(indices < 0, -torch.inf)
    loss = F.cross_entropy(scores, torch.zeros(len(scores), device=device, dtype=torch.long))
    require(torch.isfinite(loss).item(), 'nonfinite training loss')
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    optimizer.step()
    return loss.item()


@torch.inference_mode()
def infer_scores(model, q, device):
    if not q['keys']:
        return []
    s, g = model(on_device(batch_spectra(q['spectra']), device), on_device(batch_graphs(q['graphs']), device))
    return (s @ g.T).mean(0).cpu().tolist()


def rank_record(model, q, device):
    scores = infer_scores(model, q, device)
    return dict(query_id=q['query_id'], row_ids=q['row_ids'], baseline_keys=q['keys'], scores=scores,
                ranked_keys=permute(q['keys'], q['formulas'], scores),
                **({'row_sources': q['row_sources']} if 'row_sources' in q else {}))


def smi(fields, selector):
    return subprocess.check_output(['nvidia-smi', f'--query-{selector}={fields}',
                                    '--format=csv,noheader,nounits'], text=True).splitlines()


def free_memory(uuid):
    for row in smi('uuid,memory.free', 'gpu'):
        gpu, free = map(str.strip, row.split(','))
        if gpu == uuid:
            return int(free)
    raise ValueError('approved GPU UUID not visible to NVML')


def probe_run(model, opt, pack, rng, dev, v, receipt, a, out):
    import numpy as np
    queries = torch.load(checked(receipt.parent, v['blind']['dev']), map_location='cpu', weights_only=True)
    require(queries, 'empty ranking workload')
    large = stress_batch(pack)
    times, ranking = [], []
    peak, min_free = 0, free_memory(a['gpu_uuid'])
    start = time.monotonic()
    def observe():
        nonlocal peak, min_free
        for row in smi('pid,used_gpu_memory,gpu_uuid', 'compute-apps'):
            pid, used, uuid = map(str.strip, row.split(','))
            if pid == str(os.getpid()) and uuid == a['gpu_uuid']:
                peak = max(peak, int(used))
        min_free = min(min_free, free_memory(a['gpu_uuid']))
    while time.monotonic() - start < 240:
        tick = time.monotonic()
        step(model, opt, pack, rng, dev, large if len(times) % 2 == 0 else None)
        torch.cuda.synchronize(dev)
        times.append(time.monotonic() - tick)
        observe()
    # The production ranking command runs on CPU. Measure that exact device and output encoding.
    model.to('cpu').eval()
    shuffled = list(queries)
    rng.shuffle(shuffled)
    with tempfile.TemporaryFile(mode='w+', dir=out, buffering=1) as log:
        while time.monotonic() - start < 300:
            q = shuffled[len(ranking) % len(shuffled)]
            tick = time.monotonic()
            payload = json.dumps(rank_record(model, q, 'cpu'), allow_nan=False)
            log.seek(0)
            log.write(payload + '\n')
            ranking.append(time.monotonic() - tick)
    require(times and ranking and peak, 'incomplete training/ranking/NVML probe')
    p95 = float(np.quantile(times, .95))
    rank_seconds = sum(v['blind_counts'].values()) * float(np.quantile(ranking, .95))
    passed = (CONFIG['steps'] * p95 <= 6000 and rank_seconds <= 900 and peak <= a['peak_mib'] and
              min_free >= a['other_reserved_mib'] + a['headroom_mib'])
    write(out/'probe.json', {'schema': 'own_graph_probe_v1', 'pass': passed, 'verified_sha256': sha(receipt),
          'gpu_uuid': a['gpu_uuid'], 'peak_process_mib': peak, 'minimum_free_mib': min_free,
          'other_reserved_mib': a['other_reserved_mib'], 'headroom_mib': a['headroom_mib'],
          'steps': len(times), 'step_seconds_p95': p95, 'rank_samples': len(ranking),
          'rank_device': 'cpu', 'rank_queries_per_second': len(ranking)/sum(ranking), 'rank_projected_seconds': rank_seconds,
          'elapsed_seconds': time.monotonic() - start})
    require(passed, 'probe did not pass resource/time thresholds')


def train(path, receipt, approval, out, probe):
    v, a = training_gate(path, receipt, approval, 'probe' if probe else 'train')
    # Bind logical cuda:0 to the externally allocated physical GPU before initialization.
    require(os.environ.get('CUDA_VISIBLE_DEVICES') == a['gpu_uuid'], 'CUDA_VISIBLE_DEVICES must equal approved UUID')
    require(free_memory(a['gpu_uuid']) >= a['peak_mib'] + a['other_reserved_mib'] + a['headroom_mib'],
            'insufficient current GPU headroom')
    pack = torch.load(receipt.parent / v['training']['path'], weights_only=True, map_location='cpu')
    out.mkdir(parents=True, exist_ok=False)
    device = torch.device('cuda:0')
    rng = random.Random(CONFIG['seed'])
    torch.manual_seed(CONFIG['seed'])
    model = DualEncoder().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=CONFIG['lr'], weight_decay=CONFIG['wd'])
    if probe:
        probe_run(model, opt, pack, rng, device, v, receipt, a, out)
        return
    with (out/'train.jsonl').open('x', buffering=1) as log:
        for i in range(1, CONFIG['steps'] + 1):
            loss = step(model, opt, pack, rng, device)
            log.write(json.dumps(dict(step=i, loss=loss)) + '\n')
    torch.save(model.state_dict(), out/'final.pt')
    write(out/'TRAINED.json', dict(schema='own_graph_trained_v1', verified_sha256=sha(receipt),
          approval_sha256=sha(approval), steps=CONFIG['steps'], config=CONFIG, checkpoint=ref(out/'final.pt')))


def freeze_rank(model, queries, path, split, out, device, bindings):
    m = manifest(path)
    out.mkdir(parents=True, exist_ok=False)
    model.eval()
    with (out/'rankings.jsonl').open('x') as f:
        for q in queries:
            f.write(json.dumps(rank_record(model, q, device), allow_nan=False) + '\n')
    write(out/'RANKED.json', dict(schema='own_graph_ranked_v1', purpose=m['purpose'], split=split,
          manifest_sha256=sha(path), code_sha256=sha(SOURCE), query_sha256=m['queries'][split]['sha256'],
          rankings=ref(out/'rankings.jsonl'), **bindings))


def rank_fixture(path, out, split='dev'):
    m = manifest(path)
    require(m['purpose'] == 'fixture', 'random fixture ranking only')
    queries = [packed_query(q) for q in blind_queries(m, path.parent, split)]
    torch.manual_seed(CONFIG['seed'])
    freeze_rank(DualEncoder(), queries, path, split, out, 'cpu', dict(fixture_seed=CONFIG['seed']))


def last_checkpoint(verified_path, trained_path):
    tr = read(trained_path)
    require(tr['schema'] == 'own_graph_trained_v1' and tr['config'] == CONFIG and tr['steps'] == CONFIG['steps']
            and tr['checkpoint']['path'] == 'final.pt' and tr['verified_sha256'] == sha(verified_path),
            'rank requires matching last-step training receipt')
    return checked(trained_path.parent, tr['checkpoint'])


def rank(path, verified_path, trained_path, split, out):
    m, v = verified(path, verified_path)
    require(m['purpose'] == 'production', 'production rank requires production data')
    checkpoint = last_checkpoint(verified_path, trained_path)
    checked(path.parent, m['queries'][split])
    checked(path.parent, m['baseline_candidates'][split])
    qp = checked(verified_path.parent, v['blind'][split])
    model = DualEncoder()
    model.load_state_dict(torch.load(checkpoint, weights_only=True, map_location='cpu'))
    queries = torch.load(qp, weights_only=True, map_location='cpu')
    bindings = {name: dict(path=os.path.relpath(p, out), sha256=sha(p))
                for name, p in [('verified_receipt', verified_path), ('trained_receipt', trained_path)]}
    freeze_rank(model, queries, path, split, out, 'cpu', dict(**bindings, checkpoint_sha256=sha(checkpoint)))


def centered_correlation(groups, comparator):
    """Ranks centered within formula. Each structure, query and usable group has equal weight at its level."""
    import numpy as np
    def rankdata(values):
        _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
        return (np.cumsum(counts) - (counts - 1) / 2)[inverse]
    counts = Counter(dict(effective=0, singleton=0, constant=0, missing=0))
    moments = []
    for queries in groups.values():
        q_moments = []
        for q, result in queries:
            keys, formulas = candidate_fields(q['candidates'])
            by_formula = defaultdict(list)
            for i, formula in enumerate(formulas):
                by_formula[formula].append(i)
            group_moments = []
            external = comparator.get(q['query_id'], {})
            for indices in by_formula.values():
                if len(indices) < 2:
                    counts['singleton'] += 1
                    continue
                if any(keys[i] not in external or not math.isfinite(external[keys[i]]) for i in indices):
                    counts['missing'] += 1
                    continue
                x = rankdata([result['scores'][i] for i in indices])
                y = rankdata([external[keys[i]] for i in indices])
                x, y = x - x.mean(), y - y.mean()
                if not x.any() or not y.any():
                    counts['constant'] += 1
                    continue
                counts['effective'] += 1
                group_moments.append([np.mean(x*y), np.mean(x*x), np.mean(y*y)])
            if group_moments:
                q_moments.append(np.mean(group_moments, axis=0))
        if q_moments:
            moments.append(np.mean(q_moments, axis=0))
    rho = None
    if moments:
        xy, xx, yy = np.mean(moments, axis=0)
        rho = float(xy/math.sqrt(xx*yy))
    return dict(rho=rho, structures=len(moments), **counts)


def arm_metrics(records):
    import numpy as np
    vals = np.asarray([np.mean(v, axis=0) for v in records.values()])
    delta = vals[:, 0] - vals[:, 1]
    rng = np.random.default_rng(CONFIG['seed'])
    boot = [rng.choice(delta, size=len(delta), replace=True).mean() for _ in range(2000)]
    return dict(structures=len(vals), mrr25=float(vals[:, 0].mean()), baseline_mrr25=float(vals[:, 1].mean()),
                recall25=float(vals[:, 2].mean()), delta=float(delta.mean()),
                delta_ci95=np.quantile(boot, [.025, .975]).tolist())


def score(path, out, split):
    require(split == 'dev', 'score is development-only; lockedtest stays closed')
    m = manifest(path)
    r = read(out/'RANKED.json')
    require(r['schema'] == 'own_graph_ranked_v1' and r['purpose'] == m['purpose'] and r['split'] == split
            and r['manifest_sha256'] == sha(path) and r['code_sha256'] == sha(SOURCE) and
            r['query_sha256'] == m['queries'][split]['sha256'], 'ranking is not frozen for this manifest')
    if m['purpose'] == 'production':
        require({'verified_receipt', 'trained_receipt', 'checkpoint_sha256'} <= r.keys(),
                'missing production training receipts')
        verified_path = checked(out, r['verified_receipt'])
        _, v = verified(path, verified_path)
        checkpoint = last_checkpoint(verified_path, checked(out, r['trained_receipt']))
        require(sha(checkpoint) == r['checkpoint_sha256'], 'ranking checkpoint differs from training receipt')
        cache = torch.load(checked(verified_path.parent, v['blind'][split]), weights_only=True, map_location='cpu')
        sources = {q['query_id']: (q['row_ids'], q['row_sources']) for q in cache}
    else:
        require(r.get('fixture_seed') == CONFIG['seed'], 'missing fixture provenance')
    records = jsonlines(checked(out, r['rankings']))
    queries = blind_queries(m, path.parent, split)
    require(len(records) == len(queries), 'candidate query count changed')
    by_id = {}
    for result, q in zip(records, queries):
        keys, formulas = candidate_fields(q['candidates'])
        require(result['query_id'] == q['query_id'] and result['row_ids'] == [s['row_id'] for s in q['spectra']]
                and result['baseline_keys'] == keys and result['ranked_keys'] == permute(keys, formulas, result['scores']),
                'candidate permutation or physical query identity changed')
        if m['purpose'] == 'production':
            require(sources[q['query_id']] == (result['row_ids'], result['row_sources']),
                    'ranked physical sources differ from verified cache')
        by_id[q['query_id']] = q, result
    # First and only label open. The manifest exposes only the independently frozen development-label binding.
    if m['purpose'] == 'production':
        write(verified_path.parent/'DEV_LABEL_OPEN.json', dict(manifest_sha256=sha(path),
              ranked_sha256=sha(out/'RANKED.json'), labels_sha256=m['dev_labels']['sha256']))
    labels = jsonlines(checked(path.parent, m['dev_labels']))
    require(len(labels) == len(queries) and {l['query_id'] for l in labels} == set(by_id), 'dev label ids mismatch')
    grouped = defaultdict(lambda: defaultdict(list))
    comparisons = defaultdict(list)
    if m['purpose'] == 'production':
        iso = jsonlines(checked(path.parent, m['isolation']))
        lab_binding = {(qid, r['arm'], r['identity_group_token'], r['score_key_token']): r['component_id']
                       for r in iso if r['split'] == 'dev' for qid in r['query_ids']}
    for l in labels:
        q, result = by_id[l['query_id']]
        truth, group, arm = l['truth_key'], l['identity_group'], l['arm']
        require(arm in ('ood', 'control') and type(group) is int and re.fullmatch('[A-Z]{14}', truth),
                'invalid development label')
        if m['purpose'] == 'production':
            group = lab_binding[(q['query_id'], arm, identity_token('identity_group', group),
                                 identity_token('score_key', truth))]
        comparisons[group].append((q, result))
        def rr(keys):
            return 1/(1+keys.index(truth)) if truth in keys else 0.
        a, b = rr(result['ranked_keys']), rr(result['baseline_keys'])
        grouped[arm][group].append((a, b, int(bool(a))))
    diagnostics = {}
    refs = m.get('dev_comparators', {})
    for name in ('v80', 'x1full'):
        comp = {}
        if name in refs:
            for row in jsonlines(checked(path.parent, refs[name])):
                qid = row['query_id']
                require(qid in by_id and qid not in comp and set(row['scores']) <= set(by_id[qid][1]['baseline_keys']),
                        'invalid reference candidate identities')
                comp[qid] = row['scores']
        diagnostics[name] = centered_correlation(comparisons, comp)
    return dict(split='dev', purpose=m['purpose'], queries=len(queries), rankings_sha256=r['rankings']['sha256'],
                labels_sha256=m['dev_labels']['sha256'], without_candidates=sum(not q['candidates'] for q in queries),
                arms={arm: arm_metrics(rows) for arm, rows in grouped.items()}, correlations=diagnostics,
                correlation_gate=all(d['rho'] is not None and abs(d['rho']) <= .80 for d in diagnostics.values()),
                independence='unverified')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('prepare', 'train', 'rank', 'score'):
        p = sub.add_parser(action)
        p.add_argument('--manifest', type=Path, required=True)
        p.add_argument('--output', type=Path, required=True, help='new directory, or new JSON file for score')
        if action == 'train':
            p.add_argument('--verified', type=Path, required=True)
            p.add_argument('--gpu-approval', type=Path, required=True)
            p.add_argument('--probe-five-minutes', action='store_true')
        if action == 'rank':
            p.add_argument('--verified', type=Path)
            p.add_argument('--trained', type=Path)
            p.add_argument('--fixture', action='store_true')
        if action in ('rank', 'score'):
            p.add_argument('--split', choices=['dev', 'lockedtest', 'history'], required=True)
        if action == 'score':
            p.add_argument('--ranked', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == 'prepare':
        prepare(args.manifest, args.output)
    elif args.action == 'train':
        train(args.manifest, args.verified, args.gpu_approval, args.output, args.probe_five_minutes)
    elif args.action == 'rank':
        if args.fixture:
            rank_fixture(args.manifest, args.output, args.split)
        else:
            require(args.verified and args.trained, 'production rank requires --verified and --trained')
            rank(args.manifest, args.verified, args.trained, args.split, args.output)
    else:
        write(args.output, score(args.manifest, args.ranked, args.split))


if __name__ == '__main__':
    main()
