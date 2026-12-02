"""Random spectrum / bond-graph pilot. The only label reader is score()."""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from functools import lru_cache, partial
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import random
import re
import signal
import stat
import statistics
import subprocess
import sys
import time
import tempfile
from types import ModuleType
from uuid import UUID

import torch
from torch import nn
from torch.nn import functional as F
from torch.nn.utils.rnn import pad_sequence

ROOT = Path(__file__).resolve().parents[1]
CHEM_PATH = ROOT/'outputs/fold0_fp_prior_validation_20261110_01/inputs/casmi26-v3-models/code/casmi/chem.py'
CHEM_SHA = '99474f23d8a67040b0c0f8c70e73592a6f7f656f50103e350ca473451e2169f1'
BASELINE_PATH = ROOT/'src/baseline.py'
_score_chemistry = ContextVar('score_chemistry', default=None)


@lru_cache(maxsize=1)
def training_chem():
    return module_from_bytes(CHEM_PATH, CHEM_PATH.read_bytes())


class _Chemistry:
    # Ordered model columns from CHEM_SHA. The score gate can start without importing project code.
    ADDUCT_LIST = (
        '[M+H]+', '[M+NH4]+', '[M-H2O+H]+', '[M-2H2O+H]+', '[M+Na]+', '[M+K]+', '[M-H]-', '[M-H2O-H]-',
        '[M+CH2O2-H]-', '[M+Cl]-', '[M+Li]+', '[M-H2O]+', '[M]+', '[M+2H]2+', '[M+3H]3+', '[M+H+Na]2+',
        '[M+HNa]2+', '[M+2Na]2+', '[M+2Na-H]+', '[M+Ca]2+', '[M+CH3OH+H]+', '[M+CH3CN+H]+',
        '[M+CH3CN+Na]+', '[M+C2H4N]+', '[M+CH5O]+', '[M-H2N]+', '[M-NH3+H]+', '[M-H5O3]+', '[M-CH3]+',
        '[M+H-CH3]+', '[M-2H]-', '[M-2H]2-', '[M-H2]2-', '[M]-', '[M+HCOO]-', '[M+C2H4O2-H]-',
        '[M+CH3COO]-', '[M+Br]-', '[M+Na-2H]-', '[M+K-2H]-', '[M+Na-H2]-', '[M+K-H2]-', '[M-CH3]-',
        '[M-C3H6NO2]-', '[M+C2F3O2]-', '[M+CF3COO]-', '[2M+H]+', '[2M+Na]+', '[2M+K]+', '[2M+NH4]+',
        '[2M+Ca]2+', '[2M-H]-', '[2M+CH2O2-H]-', '[2M+C2H4O2-H]-', '[2M+Na-2H]-', '[2M+Cl]-',
        '[3M+H]+', '[3M+Na]+', '[3M-H]-', '<unk>',
    )

    def __getattr__(self, name):
        scope = _score_chemistry.get()
        return getattr(training_chem() if scope is None else scope[0], name)


chem = _Chemistry()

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
STRICT_CONTRACT = 'own_graph_strict_v1'
ION_CONTRACT = 'own_graph_ion_v2'
CE_RAW = ('collision_energy_ev', 'collision_energy_orig', 'collision_energy_orig_units')
ION_FIELDS = SPEC_FIELDS | {'raw_mode', 'raw_adduct', 'ion_reason', *CE_RAW}
BIND = ('row_id', 'smiles', 'score_key', 'identity_group', 'component_id', 'source', 'fold', 'split')

# Independent publications. No real protocol or development-label release has been enrolled.
# Keys are absolute manifest paths. Fixture tests install synthetic pins in process only.
TRAIN_RELEASES = {
    Path('/home/yuanyn/jyx/Competition/EnvedaCASMI2026/outputs/own_graph_release_20261202_01/preparer/train_projection/'
         'train_inputs.json'): (
        '4ff9f6632b7e40871b78a0dc4b87191c2b84e930f23a30529958c7d28c81742c',
        Path('/home/yuanyn/jyx/Competition/EnvedaCASMI2026/outputs/own_graph_release_20261202_01/preparer/train_projection/'
             'publication.json'),
        '3f066a36c2b5171b27da2e302c92526287f396ec9ec4adbf300f172003c67e0f',
    ),
}
# Read-only for pilot processes. The independent preparer publishes one record per input manifest.
TRAIN_CUSTODY = ROOT/'outputs/own_graph_train_custody'
BASELINE_SHA = '6ca77ff438fba8804bcf966cecd48189ad3ee908418bfd6e367a4480d3564ea9'
# Fixed executor-side directory administered by the independent resource custodian.
PROBE_AUTHORITY = Path('/etc/casmi-own-graph/probe-train')
PROBE_CLAIMS = Path('/var/lib/casmi-own-graph/probe-claims')
TRAIN_INPUTS = ('train_data', 'train_rows', 'allocation', 'authority', 'native_members',
                'negatives', 'isolation', 'draft_metadata', 'observations')
BLIND_RELEASES = {}
DEV_RELEASES = {}
SCOPE = 'prospective_exploratory_historical_exposure_unknown'
DECISION = 'GO_EXPLORATORY_CPU_PREPARE'
PREP = ROOT/'outputs/own_graph_prep_20261202_01'
NEGATIVE_SHA = 'bdde21cee96e3dbfc777069c907fd867b3b7273cf2a4657d2b5830df28b5f4f8'
GENERATOR = ROOT/'outputs/ruler_v2_20261123_01/generate_candidates_v2.py'
GENERATOR_SHA = 'f0d40d393e4311c7d49cbd3b7f2320b69f21d9d68c6996b1e07dfbe3cbda267e'
POLICY = ROOT/'outputs/candidate_fusion_20261119_01/evaluate.py'
POLICY_SHA = 'a4d38eb18d2721c5c4aa1f64b28395bb52eac1a6819dc99e2788d69f8d5a2b8b'
STATS = ROOT.parent/'records/task-inbox/casmi-gold-20261202-prospective/MAIN_eval_stats.py'
STATS_SHA = '45d9d7531904a13334bd733846a2a974219a355e0cddebbdb3884c854723c038'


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


def bound_bytes(path, digest):
    data = Path(path).read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f'SHA mismatch: {path}')
    return data


def payload_bytes(root, binding):
    return bound_bytes(root / binding['path'], binding['sha256'])


def payload_lines(root, binding):
    return [json.loads(line) for line in io.BytesIO(payload_bytes(root, binding))]


def frozen_module(path, digest):
    return module_from_bytes(path, bound_bytes(path, digest))


def manifest(path):
    pin = BLIND_RELEASES.get(path.absolute())
    require(pin is not None, 'NO_GO: no independent blind preparation receipt for manifest')
    digest, receipt, receipt_sha = pin
    m = json.loads(bound_bytes(path, digest))
    validate_manifest_header(m)
    return validate_publication(m, json.loads(bound_bytes(receipt, receipt_sha)), digest)


def validate_manifest_header(m):
    require(m.get('status') == 'CPU_READY', 'CPU_READY manifest required')
    require(m.get('purpose') in ('fixture', 'production') and
            (m.get('schema') == 'own_graph_v3' or
             (m.get('schema') == 'own_graph_v2' and m['purpose'] == 'fixture')),
            'legacy or unknown manifest schema')
    fields = {'schema', 'status', 'purpose', 'protocol', 'validation_scope', 'decision',
              'global_fresh_certified', 'historical_exposure', 'train_data', 'train_rows', 'allocation',
              'queries', 'baseline_candidates', 'generation', 'dev_comparators'}
    if m['schema'] == 'own_graph_v3':
        fields.update(('spectrum_contract', 'model_spectra', 'candidate_execution'))
        require(m.get('spectrum_contract') == ION_CONTRACT and all(
            isinstance(m.get(k), dict) and set(m[k]) == set(m['queries'])
            for k in ('model_spectra', 'candidate_execution', 'generation', 'baseline_candidates')),
            'incomplete versioned model or candidate bindings')
    if m['purpose'] == 'fixture':
        fields.add('dev_labels')
    require(set(m) <= fields, 'unexpected blind manifest fields')


def validate_publication(m, publication, digest):
    check_native_prep(m, publication)
    require(publication['manifest_sha256'] == digest and publication['purpose'] == m['purpose']
            and publication['authority_sha256'] == AUTHORITY_SHA
            and publication['train_rows_sha256'] == m['train_rows']['sha256']
            and publication['allocation_sha256'] == m['allocation']['sha256']
            and publication['component_basis'] == 'full_identity_graph_including_intermediate_nodes'
            and publication['excluded_mapped_history'] is True
            and publication['split_intersections'] == {'train_dev': 0, 'train_lockedtest': 0, 'dev_lockedtest': 0}
            and all(type(v) is int for v in publication['split_intersections'].values()),
            'independent component or manifest binding mismatch')
    if m['purpose'] == 'production':
        require(publication['cohort_components'] == {'dev': {'ood': 128, 'control': 128},
                'lockedtest': {'ood': 512, 'control': 512}} and set(m['queries']) == {'dev', 'lockedtest'},
                'incomplete production cohorts')
    return m


def check_native_prep(m, publication):
    for record in (m, publication):
        require(record.get('protocol') == 'exploratory_v2' and record.get('validation_scope') == SCOPE
                and record.get('status') == 'CPU_READY' and record.get('decision') == DECISION
                and record.get('global_fresh_certified') is False and record.get('historical_exposure') == 'unknown'
                and 'historical_sources_complete' not in record and 'fresh_split_ready' not in record,
                'native prep decision/scope did not authorize exploratory CPU prepare')


def allocation_rows(root, m, *, rows=None):
    by_row, owners, query_groups = {}, {}, {}
    for r in (payload_lines(root, m['allocation']) if rows is None else rows):
        require(set(r) == {'row_id', 'component_id', 'query_id', 'split'}, 'unexpected blind allocation fields')
        row, component, qid, split = (r[k] for k in ('row_id', 'component_id', 'query_id', 'split'))
        require(isinstance(component, str) and str(UUID(component)) == component and UUID(component).version == 4,
                'component must be an independently assigned UUID4')
        require(type(row) is int and row >= 0 and row not in by_row and split in ('train', 'dev', 'lockedtest')
                and (qid is None if split == 'train' else type(qid) is int), 'invalid physical allocation')
        require(owners.setdefault(component, split) == split, 'component crosses splits')
        if qid is not None:
            require(query_groups.setdefault(qid, (component, split)) == (component, split),
                    'ambiguous blind query allocation')
        by_row[row] = (component, qid, split)
    return by_row


def canonical_molecule(smiles, chemistry, baseline):
    import rdkit
    from rdkit import Chem
    from rdkit.Chem import rdMolDescriptors

    require(rdkit.__version__ == '2026.03.3', 'use the project canonicalization environment')
    key = baseline.canonical_key(smiles)
    require(key and key == chemistry.score_key(smiles), 'unresolved official score key')
    mol = Chem.MolFromSmiles(smiles)
    Chem.RemoveStereochemistry(mol)
    mol = baseline.TAUTOMERS.Canonicalize(mol)
    return key, rdMolDescriptors.CalcMolFormula(mol), mol


@lru_cache(maxsize=32768)
def training_molecule(smiles):
    import baseline
    return canonical_molecule(smiles, training_chem(), baseline)


def molecule(smiles):
    scope = _score_chemistry.get()
    return training_molecule(smiles) if scope is None else scope[1](smiles)


def check_isolation(rows):
    owners, components = {}, {}
    for r in rows:
        require(set(r) == set(BIND) and re.fullmatch('[A-Z]{14}', r['score_key'])
                and type(r['identity_group']) is int, 'invalid training identity')
        for field in ('score_key', 'identity_group', 'component_id'):
            token = field, r[field]
            require(owners.setdefault(token, r['split']) == r['split'], f'cross-split identity: {field}')
            require(components.setdefault(token, r['component_id']) == r['component_id'], 'fragmented identity')


def training_members(rows):
    check_isolation(rows)
    members = {}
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
        entry = (r['identity_group'], comp, formula, mol)
        require(key not in members or members[key][:3] == entry[:3], 'ambiguous training identity')
        members[key] = entry
    return members


def mine_negatives(rows):
    # Fixture builder. Production consumes the independently frozen ranked pairs.
    from rdkit import DataStructs
    from rdkit.Chem import rdFingerprintGenerator
    generator = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)
    members = training_members(rows)
    family = defaultdict(list)
    for key, (_, _, formula, mol) in members.items():
        family[formula].append((key, generator.GetFingerprint(mol)))
    result = {}
    for family_members in family.values():
        keys, fps = zip(*family_members)
        for key, fp in family_members:
            sims = DataStructs.BulkTanimotoSimilarity(fp, fps)
            used, hard = {members[key][1]}, []
            for _, k in sorted(zip(sims, keys), key=lambda pair: (-pair[0], members[pair[1]][0])):
                component = members[k][1]
                if component not in used:
                    used.add(component)
                    hard.append(k)
                    if len(hard) == 7:
                        break
            if len(hard) >= 2:
                result[key] = hard
    return result


def frozen_negatives(rows):
    return frozen_pair_keys(training_members(rows))


def frozen_pair_keys(members):
    path = checked(PREP, dict(path='train_negatives.parquet', sha256=NEGATIVE_SHA))
    require(len(members) == 8192, 'frozen training counts differ')
    return ordered_pair_keys(members, path, 44112)


def ordered_pair_keys(members, path, count):
    import pyarrow.parquet as pq
    pairs = pq.read_table(path, use_threads=False).to_pylist()
    require(len(pairs) == count, 'frozen training counts differ')
    result = defaultdict(list)
    order = {}
    for pair in pairs:
        key, neg = pair['anchor_scorekey'], pair['negative_scorekey']
        require(key in members and neg in members, 'unknown frozen negative endpoint')
        group, comp, formula, _ = members[key]
        other, other_comp, other_formula, _ = members[neg]
        ranked = result[key]
        position = (-pair['tanimoto'], other)
        require((group, other) == (pair['anchor_group'], pair['negative_group'])
                and formula == other_formula == pair['formula'] and comp != other_comp
                and all(members[k][1] != other_comp for k in ranked)
                and pair['rank'] == len(ranked)+1 and (not ranked or order[key] < position),
                'frozen negative pair inconsistent with selected training identities')
        ranked.append(neg)
        order[key] = position
    require(set(result) == set(members) and all(2 <= len(v) <= 7 for v in result.values()),
            'incomplete frozen anchors')
    return dict(result)


def signed_charge(adduct):
    if adduct in EXTRA_CHARGES:
        return EXTRA_CHARGES[adduct]
    require(adduct in chem.ADDUCTS, 'unresolved precursor adduct')
    _, z, _, sign = chem.ADDUCTS[adduct]
    return sign * z


def ion_projection(mode, adduct):
    require(mode in ('positive', 'negative'), 'invalid published ionization mode')
    require(adduct is None or isinstance(adduct, str), 'invalid published adduct')
    if adduct not in chem.ADDUCTS and adduct not in EXTRA_CHARGES:
        return '<unk>', 0, 'unknown_adduct'
    charge = signed_charge(adduct)
    if (mode == 'positive') != (charge > 0):
        return '<unk>', 0, 'polarity_conflict'
    return adduct, charge, 'observed'


def spectrum_fields(contract):
    if contract == STRICT_CONTRACT:
        return SPEC_FIELDS
    require(contract == ION_CONTRACT, 'unknown observation contract')
    require(chem.ADDUCT_LIST.count('<unk>') == ADDUCT_VOCAB.count('<unk>') == 1,
            'expected one existing unknown adduct column')
    return ION_FIELDS


def validate_ion_numbers(s):
    # JSON booleans compare equal to 0/1, including inside lists.
    def finite_number(value):
        return type(value) in (int, float) and math.isfinite(value)

    require(finite_number(s['precursor_mz']), 'invalid precursor_mz')
    require(type(s['charge']) is int, 'invalid charge')
    require(s['ce_value'] is None or finite_number(s['ce_value']), 'invalid ce_value')
    for name in ('mz', 'intensity', 'collision_energy_ev'):
        values = s[name]
        if name == 'collision_energy_ev' and values is None:
            continue
        require(isinstance(values, list) and all(finite_number(v) or v in WIRE_MISSING for v in values),
                f'invalid {name} array')
    for name in ('collision_energy_orig', 'collision_energy_orig_units'):
        require(s[name] is None or isinstance(s[name], str), f'invalid {name}')


def spectrum_features(s, contract=STRICT_CONTRACT):
    require(set(s) == spectrum_fields(contract), 'unexpected spectral fields')
    if contract == ION_CONTRACT:
        validate_ion_numbers(s)
    precursor, adduct = s['precursor_mz'], s['adduct']
    require(precursor is not None and math.isfinite(precursor) and precursor > 0, 'invalid precursor')
    if contract == ION_CONTRACT:
        expected, charge, reason = ion_projection(s['raw_mode'], s['raw_adduct'])
        require((adduct, s['ion_reason']) == (expected, reason), 'model adduct or ion reason mismatch')
        require((s['ce_value'], s['ce_unit']) == selected_ce(s, wire=True), 'selected collision energy mismatch')
    else:
        charge = signed_charge(adduct)
    require(s['charge'] == charge, 'charge and adduct disagree')
    require(len(s['mz']) == len(s['intensity']), 'unaligned peaks')
    pairs = zip(s['mz'], s['intensity'])
    if contract == ION_CONTRACT:
        pairs = ((m, i) for m, i in pairs if m not in WIRE_MISSING and i not in WIRE_MISSING)
    peaks = [(m, i) for m, i in pairs if math.isfinite(m) and math.isfinite(i) and m > 0 and i > 0]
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


WIRE_MISSING = (None, 'nan', 'inf', '-inf')


def selected_ce(raw, *, wire=False):
    values = raw['collision_energy_ev'] or []
    if wire:
        values = (v for v in values if v not in WIRE_MISSING)
    ev = [v for v in values if v is not None and math.isfinite(v)]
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
    return value, unit


def wire_numbers(values):
    # Preserve null, order and IEEE special values in strict JSON sidecars.
    if values is None:
        return None
    return [v if v is None or math.isfinite(v) else str(v) for v in values]


def validate_release_numbers(s):
    require(type(s['precursor_mz']) in (int, float) and math.isfinite(s['precursor_mz']),
            'invalid original release precursor_mz')
    require(type(s['charge']) is int, 'invalid original release charge')
    ce = s['ce_value']
    require(ce is None or (type(ce) in (int, float) and math.isfinite(ce)), 'invalid original release ce_value')
    for name in ('mz', 'intensity'):
        # Published peaks retain raw nulls and IEEE values until wire_numbers.
        require(isinstance(s[name], list) and all(v is None or type(v) in (int, float) for v in s[name]),
                f'invalid original release {name}')


def raw_observation(raw):
    return dict(raw_mode=raw['ionization_mode'], raw_adduct=raw['adduct'],
                precursor_mz=raw['precursor_mz'], mz=wire_numbers(raw['ms2_mzs']),
                intensity=wire_numbers(raw['ms2_normalized_intensities']),
                collision_energy_ev=wire_numbers(raw['collision_energy_ev']),
                collision_energy_orig=raw['collision_energy_orig'],
                collision_energy_orig_units=raw['collision_energy_orig_units'])


def native_spectrum(raw, contract=STRICT_CONTRACT):
    spectrum_fields(contract)
    adduct = raw['adduct']
    value, unit = selected_ce(raw)
    if contract == ION_CONTRACT:
        projected, charge, reason = ion_projection(raw['ionization_mode'], adduct)
        return dict(raw_observation(raw), charge=charge, adduct=projected, ion_reason=reason,
                    ce_unit=unit, ce_value=value)
    charge = signed_charge(adduct)
    require(raw['ionization_mode'] == ('positive' if charge > 0 else 'negative'), 'row polarity mismatch')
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


def training_spectra(path, rows, contract=STRICT_CONTRACT, observations=None):
    by_row = {r['row_id']: r for r in rows}
    require(len(rows) == len(by_row), 'duplicate training physical row')
    spectra = {}
    for idx, raw in physical_rows(path, by_row, PHYSICAL + ['normalized_smiles']):
        r = by_row[idx]
        require(raw['ingest_lib'] == r['source'] and raw['normalized_smiles'] == r['smiles'],
                f'physical row source/structure mismatch: {idx}')
        spec = native_spectrum(raw, contract)
        spectra[idx] = spectrum_features(spec, contract)
        if observations is not None:
            observations[idx] = dict(spec, row_id=idx, query_id=None)
    return spectra


def blind_provenance(path, queries, allocation, contract=STRICT_CONTRACT):
    ids = {str(q['query_id']): sorted(s['row_id'] for s in q['spectra']) for q in queries}
    require(ids == allocation, 'physical query allocation differs from isolation audit')
    by_row = {s['row_id']: s for q in queries for s in q['spectra']}
    require(len(ids) == len(queries) and len(by_row) == sum(len(q['spectra']) for q in queries),
            'duplicate query or physical row')
    sources = {}
    # The physical projection excludes structures, formula, identity and labels.
    for idx, raw in physical_rows(path, by_row, PHYSICAL):
        spec = {k: v for k, v in by_row[idx].items() if k != 'row_id'}
        given = spectrum_features(spec, contract)
        if contract == ION_CONTRACT:
            require(all(spec[k] == v for k, v in raw_observation(raw).items()),
                    f'blind physical raw observation mismatch: {idx}')
        native = spectrum_features(native_spectrum(raw, contract), contract)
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


@contextmanager
def train_table(m, root):
    path = data_path(m, root)
    binding = m['train_data']
    if m['purpose'] == 'fixture':
        with io.BytesIO(bound_bytes(path, binding['sha256'])) as table:
            yield table
        return

    # Stream the official table and let Parquet consume the same open file.
    with path.open('rb') as table:
        before = os.fstat(table.fileno())
        require((before.st_size, before.st_mtime_ns) == (binding['bytes'], binding['mtime_ns']),
                'official physical table stat changed before verification')
        require(hashlib.file_digest(table, 'sha256').hexdigest() == OFFICIAL_SHA,
                'official physical table SHA mismatch')
        table.seek(0)
        yield table
        after = os.fstat(table.fileno())
        require((after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                == (before.st_size, before.st_mtime_ns, before.st_ctime_ns),
                'official physical table changed during preparation')


def make_model_sidecar(physical_table, queries, split, inputs):
    pairs = [(q['query_id'], s['row_id']) for q in queries for s in q['spectra']]
    ids = {i for _, i in pairs}
    require(len(ids) == len(pairs), 'duplicate physical row in model sidecar')
    rows = {i: native_spectrum(raw, ION_CONTRACT) for i, raw in physical_rows(physical_table, ids, PHYSICAL)}
    return dict(schema=ION_CONTRACT, split=split, inputs=inputs,
                spectra=[dict(rows[i], query_id=qid, row_id=i) for qid, i in pairs])


def historical_inputs(root, old, contract, split, receipts, reader=None):
    def load(role, kind='json'):
        return blind_input('frozen33', role, root, old[role], kind, reader=reader)
    verified = load('verification')['artifacts_sha256']
    freeze = load('freeze')
    probe = load('probe', 'check')
    probe_key = str(probe if reader is not None else probe.resolve())
    require(old['verification']['sha256'] == contract['previous'] and
            verified['FREEZE.json'] == old['freeze']['sha256'] and freeze['labels_opened'] is False and
            freeze['split'] == split, 'historical candidate verification mismatch')
    frozen = freeze['artifacts_sha256']
    inputs = {'measured.parquet': old['measured']['sha256'], 'queries.json': old['queries']['sha256']}
    shared = dict(inputs, **{'input_binding.json': old['input_binding']['sha256'],
                             'effective_config.json': old['effective_config']['sha256']})
    binding, cfg = load('input_binding'), load('effective_config')
    require(all(verified[k] == frozen[k] == v for k, v in shared.items()) and binding['split'] == split and
            all(binding['input_sha256'][k] == v for k, v in inputs.items()) and
            cfg['input_binding_sha256'] == old['input_binding']['sha256'] and
            contract['original_config'] == old['effective_config']['sha256'] and
            probe.name == 'probe.py' and cfg['source_sha256'][probe_key] == old['probe']['sha256'],
            'historical candidate execution identity mismatch')
    queries = load('queries')
    require([q['query_id'] for q in queries] == freeze['ids_in_order'] and
            len(queries) == len(receipts) and set(freeze['ids_in_order']) == set(receipts),
            'historical candidate query membership mismatch')
    for q in queries:
        qid = q['query_id']
        receipt = receipts[qid]
        require(all(q[k] == v for k, v in receipt['query'].items()) and
                set(receipt['files']) == {f'{kind}_{qid}.json' for kind in ('pool', 'raw', 'structures')} and
                all(frozen[k] == verified[k] == v for k, v in receipt['files'].items()),
                'historical per-query candidate receipt mismatch')
    return dict(verification_sha256=old['verification']['sha256'], freeze_sha256=old['freeze']['sha256'],
                candidate_queries_sha256=inputs['queries.json'], measured_sha256=inputs['measured.parquet'],
                executed_generator_sha256=old['probe']['sha256']), load('measured', 'table')


def validate_lane_scores(lane):
    require(isinstance(lane, list) and all(isinstance(entry, list) and len(entry) == 3
            and type(entry[1]) in (int, float) for entry in lane), 'invalid candidate lane score')


def verify_cpu_candidates(directory, receipt, released, baseline, reader=None):
    oid = receipt['query']['query_id']
    names = [f'{kind}_{oid}.json' for kind in ('pool', 'raw', 'structures')]
    logits = f'z_{oid}.npy'
    auxiliary = [logits, 'claim.json', 'raw_sha.json', 'recovery.json']
    hashes = receipt.get('files')
    require(isinstance(hashes, dict) and set(hashes) == set(names + auxiliary), 'invalid CPU per-query files')
    def load(name, kind):
        return blind_input('receipt', name, directory, dict(path=name, sha256=hashes[name]), kind, oid, reader=reader)
    for name in auxiliary:
        load(name, 'check')
    pool, raw, recovered = [load(name, 'bound_json') for name in names]
    require(all(type(record['query_id']) is int and record['query_id'] == oid for record in (pool, raw, recovered))
            and recovered['raw_sha256'] == hashes[names[1]] and pool['logits_sha256'] == hashes[logits],
            'CPU per-query output identity mismatch')
    for lane in (pool['a_top25'], raw['a_top25'], raw['pubchem_shortlist']):
        validate_lane_scores(lane)
    require(pool['a_top25'] == raw['a_top25'] == baseline['a_top25']
            and pool['source_pids'] == raw['source_pids'] and raw['pubchem_shortlist'] == baseline['pubchem_shortlist'],
            'CPU candidate lanes differ from release')
    keys = raw['alternate2_1']
    require(keys == [c['score_key'] for c in released] and type(receipt['positions']) is int
            and len(keys) == receipt['positions'], 'CPU candidate order differs from release')
    fused = {key: i for i, key in enumerate(keys, 1)}
    rows = recovered['structures']
    require(type(receipt['structures']) is int and receipt['structures'] == len(rows)
            == len(raw['a_top25']) + len(raw['pubchem_shortlist']), 'CPU structure count mismatch')
    structures = iter(rows)
    by_source = {}
    for source, lane, locations in [('pool', raw['a_top25'], raw['source_pids']),
                                    ('pubchem', raw['pubchem_shortlist'], raw['pubchem_returned_smiles'])]:
        for i, ((key, _, tag), location) in enumerate(zip(lane, locations, strict=True), 1):
            row = next(structures)
            require(tag == row['source'] == source and row['status'] == 'recovered'
                    and type(row['source_rank']) is int and row['source_rank'] == i
                    and (row['fused_rank'] is None or type(row['fused_rank']) is int)
                    and row['fused_rank'] == fused.get(key) and row['recalculated_key'] == row['candidate_key'] == key,
                    'CPU structure order or identity mismatch')
            if source == 'pool':
                require(type(location) is int and row['locations'] == [['pool', location]]
                        and type(row['locations'][0][1]) is int, 'CPU pool candidate location mismatch')
            else:
                require(row['locations'] and row['smiles'] == location, 'CPU PubChem candidate location mismatch')
            by_source.setdefault((key, source), row['smiles'])
    require(all(by_source.get((c['score_key'], c['source'])) == c['smiles'] for c in released),
            'CPU candidate projection differs from release')


def bind_model_queries(m, root, split, queries, cfg, baseline, reader=None):
    # The worker reads a native queries.json and measured.parquet. The release
    # query is a separate serialization, and may use an independent opaque ID.
    execution = m['candidate_execution'][split]
    native = blind_input('execution', 'queries', root, execution['queries'], reader=reader)
    binding = blind_input('execution', 'input_binding', root, execution['input_binding'], reader=reader)
    effective = blind_input('execution', 'effective_config', root, execution['effective_config'], reader=reader)
    contract = blind_input('execution', 'contract', root, execution['contract'], reader=reader)
    measured = blind_input('execution', 'measured', root, execution['measured'], 'table', reader=reader)
    inputs = {'queries.json': execution['queries']['sha256'], 'measured.parquet': execution['measured']['sha256']}
    shared = dict(inputs, **{'input_binding.json': execution['input_binding']['sha256'],
                              'effective_config.json': execution['effective_config']['sha256']})
    worker_name, draw_offset = 'worker.py', 0
    if split == 'lockedtest':
        worker_name, draw_offset = 'entry.py', effective['draw_order_offset']
        require(effective['split'] == split and effective['actual_adapters'] == contract['adapters'] and
                type(draw_offset) is int and draw_offset >= 0, 'locked candidate adapter binding mismatch')
    require(binding['split'] == split and all(binding['input_sha256'][k] == v for k, v in inputs.items())
            and effective['input_binding_sha256'] == execution['input_binding']['sha256']
            and all(contract['shared'][k] == v for k, v in shared.items())
            and contract['adapters'][worker_name] == cfg['effective_generator']['sha256'],
            'native candidate execution input or worker SHA mismatch')
    source = dict(physical_table_sha256=m['train_data']['sha256'],
                  release_queries_sha256=m['queries'][split]['sha256'],
                  generation_sha256=m['generation'][split]['sha256'],
                  release_feature_sha256=cfg['feature_table']['sha256'],
                  candidate_queries_sha256=inputs['queries.json'], measured_sha256=inputs['measured.parquet'],
                  execution_contract_sha256=execution['contract']['sha256'])
    sidecar = blind_input('manifest', 'model_spectra', root, m['model_spectra'][split], reader=reader)
    require(set(sidecar) == {'schema', 'split', 'inputs', 'spectra'} and sidecar['schema'] == ION_CONTRACT
            and sidecar['split'] == split, 'model sidecar schema mismatch')

    historical = {}
    new_cpu = {}
    native_groups = {}
    receipts = execution['receipts']
    require(set(receipts) == {str(entry['query_id']) for entry in native},
            'missing per-query candidate execution receipt')
    for index, entry in enumerate(native):
        require(set(entry) == {'query_id', 'draw_order', 'physical_rows'} and type(entry['draw_order']) is int
                and entry['draw_order'] == draw_offset + index
                and type(entry['query_id']) is int and all(type(i) is int for i in entry['physical_rows']),
                'invalid native candidate query')
        receipt_binding = receipts[str(entry['query_id'])]
        path = root / receipt_binding['path']
        receipt = blind_input('execution', 'receipt', root, receipt_binding, 'bound_json', qid=entry['query_id'], reader=reader)
        if reader is not None:
            path = Path(reader.entry('execution', 'receipt', entry['query_id'])['path'])
        # Nested query/row/draw IDs must retain their JSON integer type.
        require(json.dumps(receipt['query'], sort_keys=True) == json.dumps(entry, sort_keys=True)
                and receipt['contract_sha256'] == execution['contract']['sha256']
                and receipt['origin'] in ('new_cpu', 'frozen33'), 'candidate receipt needs its actual execution origin')
        if receipt['origin'] == 'frozen33':
            historical[entry['query_id']] = receipt
        else:
            new_cpu[entry['query_id']] = path.parent, receipt
        native_groups[tuple(entry['physical_rows'])] = entry['query_id']
    require(len(native) == len(queries) == len(native_groups) == len(set(native_groups.values())),
            'native candidate query membership mismatch')
    require(bool(historical) == ('previous' in contract) == ('frozen33' in execution),
            'missing or unexpected historical execution bindings')
    if historical:
        source['frozen33'], old_measured = historical_inputs(root, execution['frozen33'], contract, split, historical, reader)
    require(sidecar['inputs'] == source, 'model sidecar input binding mismatch')
    expected = [(q['query_id'], s['row_id']) for q in queries for s in q['spectra']]
    model = sidecar['spectra']
    require(all(set(s) == ION_FIELDS | {'query_id', 'row_id'} and
                type(s['query_id']) is type(s['row_id']) is int for s in model)
            and [(s['query_id'], s['row_id']) for s in model] == expected, 'model sidecar physical order mismatch')
    cursor = iter(model)
    native_ids = {}
    result = []
    for q in queries:
        rows = tuple(s['row_id'] for s in q['spectra'])
        require(rows in native_groups, 'native candidate physical group differs from release')
        oid = native_groups[rows]
        native_ids[q['query_id']] = oid
        if oid in new_cpu:
            directory, receipt = new_cpu[oid]
            verify_cpu_candidates(directory, receipt, q['candidates'], baseline[q['query_id']], reader)
        spectra = []
        for original in q['spectra']:
            spec = dict(next(cursor))
            del spec['query_id']
            spectrum_features({k: spec[k] for k in ION_FIELDS}, ION_CONTRACT)
            validate_release_numbers(original)
            require(all(original[k] == spec[k] for k in ('precursor_mz', 'ce_value', 'ce_unit'))
                    and all(wire_numbers(original[k]) == spec[k] for k in ('mz', 'intensity')),
                    'original release observation differs from model spectrum')
            spectra.append(spec)
        result.append(dict(q, spectra=spectra))
    if historical:
        subset = [q for q in result if native_ids[q['query_id']] in historical]
        validate_features(old_measured, subset, contract=ION_CONTRACT, native_ids=native_ids)
    validate_features(measured, result, contract=ION_CONTRACT, native_ids=native_ids)
    return result


def validate_features(path, queries, physical_table=None, contract=STRICT_CONTRACT, native_ids=None):
    import pyarrow as pa
    import pyarrow.parquet as pq
    schema = pa.schema([('ionization_mode', pa.string()), ('adduct', pa.string()), ('precursor_mz', pa.float64()),
                        ('collision_energy_ev', pa.list_(pa.float64())), ('ms2_mzs', pa.list_(pa.float64())),
                        ('ms2_normalized_intensities', pa.list_(pa.float64())),
                        ('query_id', pa.int64()), ('physical_row', pa.int64())])
    require(pq.read_schema(path).equals(schema), 'unexpected measured feature schema')
    rows = pq.read_table(path, use_threads=False).to_pylist()
    measured = {((native_ids[q['query_id']] if native_ids is not None else q['query_id']), s['row_id']): s
                for q in queries for s in q['spectra']}
    require(len(rows) == len(measured) and {(r['query_id'], r['physical_row']) for r in rows} == set(measured),
            'physical generator feature allocation mismatch')
    if physical_table is not None:
        by_row = {r['physical_row']: r for r in rows}
        columns = [name for name in schema.names if name not in ('query_id', 'physical_row')]
        for idx, raw in physical_rows(physical_table, by_row, columns):
            for name in columns:
                # Arrow can preserve missing numeric observations as IEEE NaN.
                expected, value = raw[name], by_row[idx][name]
                if contract == ION_CONTRACT and name in ('collision_energy_ev', 'ms2_mzs', 'ms2_normalized_intensities'):
                    require(wire_numbers(expected) == wire_numbers(value), f'physical generator column mismatch: {name}')
                elif name == 'collision_energy_ev' and expected is not None and value is not None:
                    require(len(expected) == len(value) and all(a == b or
                            (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
                            for a, b in zip(expected, value)), 'physical generator collision energy mismatch')
                else:
                    require(expected == value, f'physical generator column mismatch: {name}')
    for r in rows:
        spec = measured[r['query_id'], r['physical_row']]
        if contract == ION_CONTRACT:
            require((r['ionization_mode'], r['adduct'], r['precursor_mz'], wire_numbers(r['ms2_mzs']),
                     wire_numbers(r['ms2_normalized_intensities']), wire_numbers(r['collision_energy_ev']))
                    == (spec['raw_mode'], spec['raw_adduct'], spec['precursor_mz'], spec['mz'],
                        spec['intensity'], spec['collision_energy_ev']), 'physical generator raw observation mismatch')
            continue
        ev = [n for n in (r['collision_energy_ev'] or []) if n is not None and math.isfinite(n)]
        if ev:
            require((spec['ce_unit'], spec['ce_value']) == ('eV', statistics.median(ev)),
                    'physical generator collision energy mismatch')
        require(r['ionization_mode'] == ('positive' if spec['charge'] > 0 else 'negative')
                and (r['adduct'], r['precursor_mz'], r['ms2_mzs'], r['ms2_normalized_intensities'])
                == (spec['adduct'], spec['precursor_mz'], spec['mz'], spec['intensity']),
                'physical generator feature values mismatch')


def blind_queries(m, root, split, physical_table=None, *, reader=None):
    queries = blind_input('manifest', 'queries', root, m['queries'][split], 'lines', reader=reader)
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
    if m['purpose'] == 'production' or 'generation' in m:
        source = blind_input('manifest', 'baseline_candidates', root, m['baseline_candidates'][split], 'lines', reader=reader)
        generation = blind_input('manifest', 'generation', root, m['generation'][split], reader=reader)
        cfg = blind_input('generation', 'run_config', root, generation['run_config'], reader=reader)
        features = blind_input('run_config', 'feature_table', root, cfg['feature_table'], 'table', reader=reader)
        adapter = blind_input('run_config', 'effective_generator', root, cfg['effective_generator'], 'check', reader=reader)
        blind_input('generation', 'generator', root, dict(path=str(GENERATOR), sha256=GENERATOR_SHA), 'check', reader=reader)
        require(generation['completed'] is True and generation['labels_opened'] is False
                and generation['fold'] == 'fold1' and generation['split'] == cfg['split'] == split
                and generation['candidate_sha256'] == m['baseline_candidates'][split]['sha256']
                and generation['queries_sha256'] == m['queries'][split]['sha256']
                and generation['upstream_sha256'] == GENERATOR_SHA
                and generation['executed_generator_sha256'] == cfg['effective_generator']['sha256'] != GENERATOR_SHA
                and (reader is not None or adapter.is_file()) and generation['policy_sha256'] == POLICY_SHA
                and cfg['mass_window_ppm'] == 10 and cfg['fallback_30ppm'] is False
                and cfg['policy'] == 'alternate2_1' and generation['skipped'] == []
                and all(set(r) == {'query_id', 'pool_ppm', 'a_top25', 'pubchem_shortlist'}
                        and r['pool_ppm'] == 10 for r in source), 'candidate generation receipt/config mismatch')
        require(len(source) == len(seen) and {r['query_id'] for r in source} == seen,
                'candidate generator query mismatch; emit explicit empty results')
        for row in source:
            validate_lane_scores(row['a_top25'])
            validate_lane_scores(row['pubchem_shortlist'])
        contract = m.get('spectrum_contract', STRICT_CONTRACT)
        if contract == ION_CONTRACT:
            require(all(type(r['query_id']) is int for r in source), 'invalid baseline query ID')
            queries = bind_model_queries(m, root, split, queries, cfg, {r['query_id']: r for r in source}, reader)
        validate_features(features, queries, physical_table, contract)
        pool = root / cfg['ruler2_pool']
        if reader is not None:
            meta = reader.entry('pool_audit', 'pool_meta.parquet')
            approved_pool = Path(meta['path']).parent
            require(cfg['ruler2_pool'] == meta['pool_directory']
                    and cfg['ruler2_pool'] in (str(approved_pool), os.path.relpath(approved_pool, root)),
                    'unauthorized reduced pool directory')
            pool = approved_pool
        audit = blind_input('run_config', 'pool_audit', root, cfg['pool_audit'], reader=reader)
        require(audit['split'] == split and audit['queries_sha256'] == generation['queries_sha256']
                and audit['feature_sha256'] == cfg['feature_table']['sha256']
                and audit['query_ids'] == [q['query_id'] for q in queries] and audit['excluded_ood_overlap'] == 0,
                'split pool receipt differs from measured queries or OOD membership')
        require(set(audit['files']) == {'pool_meta.parquet', 'pool_fp.npy', 'fp_bits.npy'}, 'incomplete reduced pool')
        for name, binding in audit['files'].items():
            require(binding['path'] == name, 'wrong reduced pool filename')
            blind_input('pool_audit', name, pool, binding, 'check', reader=reader)
        policy = blind_input('generation', 'policy', root, dict(path=str(POLICY), sha256=POLICY_SHA), 'module', reader=reader)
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
        for q in queries:
            qid = q['query_id']
            require(original.get(qid, []) == [c['score_key'] for c in q['candidates']] and
                    all(sources[qid][c['score_key']] == c['source'] for c in q['candidates']),
                    'candidate set/order/source differs from frozen alternate2_1')
    return queries


def packed_query(q, contract=STRICT_CONTRACT):
    items = q['candidates']
    keys, formulas = candidate_fields(items)
    fields = spectrum_fields(contract)
    observations = {}
    if contract == ION_CONTRACT:
        observations = dict(spectrum_contract=contract,
                            observations=[dict(s, query_id=q['query_id']) for s in q['spectra']])
    return dict(**observations, query_id=q['query_id'], row_ids=[s['row_id'] for s in q['spectra']], keys=keys, formulas=formulas,
                spectra=[spectrum_features({k: s[k] for k in fields}, contract) for s in q['spectra']],
                graphs=[graph_features(c['smiles']) for c in items])


def training_allocation(m, root):
    rows = payload_lines(root, m['train_rows'])
    allocation = allocation_rows(root, m)
    require({r['row_id']: r['component_id'] for r in rows}
            == {i: c for i, (c, _, split) in allocation.items() if split == 'train'},
            'training components differ from independent physical allocation')
    return rows, allocation


def build_training_cache(m, root, rows, allocation, table, *, negative_count=None):
    if negative_count is not None:
        check_native_membership(io.BytesIO(payload_bytes(root, m['native_members'])), rows)
        verify_training_authority(rows, io.BytesIO(payload_bytes(root, m['authority'])))
        negatives = ordered_pair_keys(training_members(rows), io.BytesIO(payload_bytes(root, m['negatives'])),
                                      negative_count)
    elif m['purpose'] == 'production':
        require(sha(table) == OFFICIAL_SHA, 'official physical train table SHA mismatch')
        require(sha(AUTHORITY) == AUTHORITY_SHA, 'official structure authority changed')
        native = checked(PREP, dict(path='train_rows.parquet',
                         sha256='b8601a8d458ce7670a61bf84db88d2c012983c533640813c6322595aefc4b3c3'))
        check_native_membership(native, rows)
        verify_training_authority(rows, AUTHORITY)
        negatives = frozen_negatives(rows)
    else:
        negatives = mine_negatives(rows)
    contract = m.get('spectrum_contract', STRICT_CONTRACT)
    observations = {} if contract == ION_CONTRACT else None
    if observations is not None and m['purpose'] == 'fixture' and negative_count is None:
        require(sha(table) == m['train_data']['sha256'], 'fixture physical table SHA mismatch')
    spectra = training_spectra(table, rows, contract, observations)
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
        for split, count in [('dev', 256), ('lockedtest', 1024)]:
            require(len({c for c, _, part in allocation.values() if part == split}) == count,
                    f'invalid {split} component count')
        require(len(groups) >= CONFIG['batch'], 'incomplete production training cohorts')
    metadata = dict(spectrum_contract=contract, observations=observations) if observations is not None else {}
    return dict(**metadata, graphs=graphs, spectra=spectra, groups=dict(groups), negatives=negatives,
                rows=[{k: r[k] for k in BIND} for r in rows])


def train_manifest(path):
    path = path.resolve()
    pin = TRAIN_RELEASES.get(path)
    require(pin is not None, 'NO_GO: no independent training publication for manifest')
    digest, publication, publication_sha = pin
    m = json.loads(bound_bytes(path, digest))
    pub = json.loads(bound_bytes(publication, publication_sha))
    protocol = {'protocol', 'validation_scope', 'status', 'decision', 'historical_exposure',
                'global_fresh_certified'}
    require(set(m) == protocol | set(TRAIN_INPUTS) | {'schema', 'stage', 'purpose', 'spectrum_contract'}
            and m['schema'] == 'own_graph_train_inputs_v1' and m['stage'] == 'prepare-train'
            and m['purpose'] in ('production', 'fixture') and m['spectrum_contract'] == ION_CONTRACT,
            'invalid training manifest fields, stage or purpose')
    check_native_prep(m, pub)
    require(pub.get('schema') == 'own_graph_train_publication_v1' and pub.get('stage') == m['stage']
            and pub.get('purpose') == m['purpose'] and pub.get('manifest_path') == str(path.resolve())
            and pub.get('manifest_sha256') == digest, 'independent training publication mismatch')
    if m['purpose'] == 'production':
        frozen = dict(train_data=OFFICIAL_SHA, authority=AUTHORITY_SHA, negatives=NEGATIVE_SHA,
            native_members='b8601a8d458ce7670a61bf84db88d2c012983c533640813c6322595aefc4b3c3',
            train_rows='3d6a17d1ff5779ca35d05ea74eb7a23eb6b382c907074fdda48d3cfea940fcdf',
            allocation='df2614c4f84e47a18e649e7f15b6f4364b97a041a73c3e9d3ce5c4cdd19e1c60',
            isolation='5b42a6864f0d367dd18e69a22abbc51838eeea0b0d4c5b1bf8dff7564eb97f11',
            observations='0b2aa2d7bb0543a543f4787a0a79aa164325f33861d338be34e9e15eaf8dda65')
        require(all(m[k]['sha256'] == v for k, v in frozen.items()), 'frozen training identity changed')
    return path, m, digest, publication_sha


def check_train_proof(m, root, allocation):
    proof = json.loads(payload_bytes(root, m['isolation']))
    checks = {'complete alias graph', 'all selected full aliases including intermediates',
              'frozen draw order and arm counts', 'original query membership, order and minimum physical number',
              'disjoint cohorts and mapped history', 'all frozen negative endpoints rank and formula'}
    require(proof['component_basis'] == 'full_identity_graph_including_intermediate_nodes'
            and checks <= set(proof['checks']), 'incomplete independent alias graph proof')
    for key, names in [('split_intersections', ('train_dev', 'train_lockedtest', 'dev_lockedtest')),
                       ('mapped_history_intersections', ('dev', 'lockedtest', 'train'))]:
        counts = proof[key]
        require(set(counts) == set(names) and all(type(v) is int and v == 0 for v in counts.values()),
                'alias or mapped history crosses splits')
    partitions = defaultdict(list)
    for component, qid, split in allocation.values():
        partitions[split].append((component, qid))
    actual = {split: dict(rows=len(items), components=len({c for c, _ in items}))
              for split, items in partitions.items()}
    require(set(actual) == {'train', 'dev', 'lockedtest'} and actual == proof['splits'],
            'independent split allocation counts differ')
    if m['purpose'] == 'production':
        require(actual['train'] == dict(rows=20005, components=8192)
                and proof['cohort_components'] == dict(dev=dict(ood=128, control=128),
                                                       lockedtest=dict(ood=512, control=512))
                and all(len({qid for _, qid in partitions[s]}) == n
                        for s, n in [('dev', 256), ('lockedtest', 1024)]),
                'frozen training membership or evaluation draw differs')
        return 44112
    count = proof['negative_pairs']
    require(type(count) is int and count > 0, 'invalid fixture negative count')
    return count


def raw_helper_hashes():
    names = set('ADDUCT_VOCAB BIND CE_RAW EXTRA_CHARGES ION_CONTRACT ION_FIELDS PHYSICAL SPEC_FIELDS '
                'STRICT_CONTRACT UNITS WIRE_MISSING ion_projection native_spectrum physical_rows '
                'raw_observation require selected_ce signed_charge spectrum_fields wire_numbers'.split())
    hashes = {}
    for node in ast.parse(SOURCE.read_bytes()).body:
        if isinstance(node, ast.FunctionDef):
            name = node.name
        elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        else:
            continue
        if name in names:
            hashes[name] = hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
    require(set(hashes) == names, 'incomplete final raw helper identity')
    return hashes


def check_train_draft(m, root, rows, observations):
    metadata = json.loads(payload_bytes(root, m['draft_metadata']))
    binding = metadata['binding']
    draft = payload_bytes(root, m['observations'])
    require(metadata['status'] == 'DRAFT_NOT_REGISTERED'
            and metadata['official']['receipt_sha256'] == m['train_data']['sha256']
            and metadata['train_rows']['sha256'] == m['train_rows']['sha256']
            and metadata['output']['sha256'] == m['observations']['sha256']
            and metadata['output']['bytes'] == len(draft)
            and metadata['output']['rows'] == len(rows)
            and binding['ast_sha256'] == raw_helper_hashes()
            and binding['chem_sha256'] == sha(chem.__file__)
            and binding['ion_contract'] == ION_CONTRACT and binding['observation_fields'] == sorted(ION_FIELDS)
            and binding['official_columns'] == PHYSICAL + ['normalized_smiles'], 'draft physical/helper binding mismatch')
    with io.BytesIO(draft) as source:
        for line, row in zip(source, rows, strict=True):
            actual = json.loads(line)
            expected = observations[row['row_id']]
            # JSON comparison also distinguishes booleans from numeric values.
            require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                    json.dumps(expected, sort_keys=True, allow_nan=False), 'draft differs from physical observation')


def train_encoding():
    from importlib.util import find_spec
    expected = ROOT/'src/baseline.py'
    spec = find_spec('baseline')
    require(spec is not None and spec.origin and Path(spec.origin).resolve() == expected,
            'unexpected graph dependency origin')
    if 'baseline' not in sys.modules:
        require(sha(expected) == BASELINE_SHA, 'graph dependency identity changed before import')
    import baseline
    actual = Path(baseline.__file__).resolve()
    require(actual == expected and sha(actual) == BASELINE_SHA, 'graph dependency identity changed')
    return dict(contract=ION_CONTRACT, adduct_vocab=list(ADDUCT_VOCAB), ce_units=list(UNITS),
                peak_limit=100, chem_sha256=sha(chem.__file__),
                graph_dependency=dict(path=str(actual), sha256=BASELINE_SHA))


def train_environment():
    from importlib.metadata import version
    return dict(python=platform.python_version(), packages={k: version(k) for k in
                ('torch', 'pyarrow', 'rdkit', 'numpy')})


def prepare_train(path, out):
    path, m, digest, publication_sha = train_manifest(path)
    root = path.parent
    encoding = train_encoding()
    rows, allocation = training_allocation(m, root)
    count = check_train_proof(m, root, allocation)
    with train_table(m, root) as table:
        pack = build_training_cache(m, root, rows, allocation, table, negative_count=count)
    check_train_draft(m, root, rows, pack['observations'])
    out.mkdir(parents=True, exist_ok=False)
    cache = out/'training.pt'
    torch.save(pack, cache)
    sizes = [len(ids) for ids in pack['groups'].values()]
    write(out/'TRAIN_INPUT_VERIFIED.json', dict(schema='own_graph_train_verified_v1', stage='TRAIN_INPUT_VERIFIED',
          purpose=m['purpose'], manifest_sha256=digest, publication_sha256=publication_sha,
          inputs={k: m[k]['sha256'] for k in TRAIN_INPUTS}, config=CONFIG, code_sha256=sha(SOURCE),
          encoding=encoding, rows=len(rows), components=len(sizes), historical_exposure='unknown',
          global_fresh_certified=False, training=dict(**ref(cache), bytes=cache.stat().st_size),
          sampling=dict(component='uniform_without_replacement', within_component='uniform_physical_row',
                        ordered_members_sha256=m['train_rows']['sha256'], multiplicities=dict(Counter(sizes))),
          environment=train_environment()))


def verified_train_cache(path, receipt):
    path, m, digest, publication_sha = train_manifest(path)
    custody = TRAIN_CUSTODY / (digest + '.json')
    require(custody.resolve() == custody and custody.is_file(), 'NO_GO: independent training custody required')
    record = read(custody)
    receipt = receipt.resolve()
    cache = receipt.parent/'training.pt'
    inputs = {k: m[k]['sha256'] for k in TRAIN_INPUTS}
    identity = dict(stage='TRAIN_INPUT_VERIFIED', purpose=m['purpose'], manifest_sha256=digest,
                    publication_sha256=publication_sha, inputs=inputs, code_sha256=sha(SOURCE),
                    environment=train_environment())
    require(record.get('schema') == 'own_graph_train_custody_v1'
            and all(record.get(k) == expected for k, expected in identity.items())
            and record.get('manifest_path') == str(path) and receipt.name == 'TRAIN_INPUT_VERIFIED.json'
            and record.get('receipt_path') == str(receipt) and record.get('cache_path') == str(cache)
            and cache.resolve() == cache, 'training custody identity or output path mismatch')
    v = json.loads(bound_bytes(receipt, record['receipt_sha256']))
    training = dict(path='training.pt', sha256=record['cache_sha256'], bytes=record['cache_bytes'])
    require(v.get('schema') == 'own_graph_train_verified_v1' and v.get('training') == training
            and all(v.get(k) == expected for k, expected in identity.items())
            and all(v.get(k) == record[k] for k in ('sampling', 'rows', 'components'))
            and v.get('config') == CONFIG and v.get('encoding') == train_encoding()
            and v.get('historical_exposure') == 'unknown' and v.get('global_fresh_certified') is False,
            'training receipt differs from independent custody or implementation')
    sampling = v['sampling']
    histogram = sampling['multiplicities']
    require(sampling['component'] == 'uniform_without_replacement'
            and sampling['within_component'] == 'uniform_physical_row'
            and sampling['ordered_members_sha256'] == inputs['train_rows']
            and all(re.fullmatch(r'[1-9][0-9]*', n) and type(k) is int and k > 0 for n, k in histogram.items())
            and sum(histogram.values()) == v['components']
            and sum(int(n)*k for n, k in histogram.items()) == v['rows']
            and (m['purpose'] != 'production' or (v['rows'], v['components']) == (20005, 8192)),
            'training custody sampling or membership mismatch')
    data = bound_bytes(cache, training['sha256'])
    require(len(data) == training['bytes'], 'training custody cache size mismatch')
    return v, record['receipt_sha256'], data


def verified_train(path, receipt):
    return verified_train_cache(path, receipt)[0]


def probe_approval(path, receipt, approval, *, claim=False):
    v, receipt_sha, _ = verified_train_cache(path, receipt)
    approval = approval.resolve()
    run = approval.stem
    require(re.fullmatch(r'[0-9a-f-]{36}', run) and str(UUID(run)) == run and UUID(run).version == 4
            and approval == PROBE_AUTHORITY / f'{run}.json', 'NO_GO: independent probe approval required')
    payload = approval.read_bytes()
    a = json.loads(payload)
    require(a.get('schema') == 'own_graph_resource_approval_v1' and a.get('stage') == 'probe-train'
            and a.get('purpose') == v['purpose'] and a.get('approved') is True and a.get('approved_by')
            and a.get('run_id') == run and a.get('executor') == platform.node()
            and a.get('gpu_uuid') and re.fullmatch(r'GPU-[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', a['gpu_uuid'])
            and a.get('receipt_sha256') == receipt_sha and a.get('manifest_sha256') == v['manifest_sha256']
            and a.get('source_sha256') == v['code_sha256'] and a.get('cache_sha256') == v['training']['sha256'],
            'NO_GO: probe approval identity mismatch')
    expiry = datetime.fromisoformat(a['expires_utc'])
    require(expiry.tzinfo is not None and expiry > datetime.now(timezone.utc), 'NO_GO: expired probe approval')
    require(type(a.get('wall_seconds')) is int and a['wall_seconds'] == 300 and
            all(type(a.get(k)) is int and a[k] > 0 for k in ('peak_mib', 'headroom_mib', 'rss_mib', 'as_mib'))
            and type(a.get('other_reserved_mib')) is int and a['other_reserved_mib'] >= 0
            and type(a.get('sample_seconds')) in (float, int) and 0 < a['sample_seconds'] <= 1
            and type(a.get('allocator_fraction')) in (float, int) and 0 < a['allocator_fraction'] <= 1,
            'NO_GO: invalid probe resource limits')
    if claim:
        # Separate custodian-controlled input and persistent single-use claim directories.
        write(PROBE_CLAIMS / f'{run}.claimed', dict(run_id=run, approval_sha256=hashlib.sha256(payload).hexdigest()))
    return a


def probe_train(path, receipt, approval, out):
    a = probe_approval(path, receipt, approval)
    require(a['purpose'] == 'production', 'NO_GO: fixture cannot authorize a GPU diagnostic')
    raise ValueError('NO_GO: target executor GPU monitor and resource release have not been qualified')


def group_rss(pid):
    pages = live = 0
    for entry in Path('/proc').iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            fields = (entry/'stat').read_text().rsplit(') ', 1)[1].split()
        except (FileNotFoundError, ProcessLookupError):
            continue  # A process exited between enumeration and sampling.
        if int(fields[2]) == pid and fields[0] != 'Z':
            pages += int(fields[21])
            live += 1
    return pages * os.sysconf('SC_PAGE_SIZE'), live


def supervise_probe_group(argv, wall_seconds, rss_mib, interval, monitor):
    # CPU-tested supervisor for cooperating children which stay in the worker's PGID.
    start = time.monotonic()
    deadline = start + wall_seconds
    proc = subprocess.Popen(argv, start_new_session=True)
    peak = samples = 0
    try:
        while True:
            require(time.monotonic() < deadline, 'probe wall timeout')
            rss, live = group_rss(proc.pid)
            peak = max(peak, rss)
            require(rss <= rss_mib * 2**20, 'probe group RSS limit exceeded')
            monitor(proc.pid)  # Backend errors must propagate through group cleanup.
            samples += 1
            remaining = deadline - time.monotonic()
            require(remaining > 0, 'probe wall timeout')
            status = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
            if status is not None:
                require(status.si_code == os.CLD_EXITED and status.si_status == 0, 'probe worker failed')
                require(group_rss(proc.pid)[1] == 0, 'probe worker left live descendants')
                break
            time.sleep(min(interval, remaining))
    finally:
        # Keep the leader unreaped until the signal, so its PID/PGID cannot be recycled.
        os.killpg(proc.pid, signal.SIGKILL)
        try:
            # WNOWAIT keeps the PGID pinned while descendants finish handling SIGKILL.
            cleanup_deadline = time.monotonic() + 1
            while group_rss(proc.pid)[1]:
                require(time.monotonic() < cleanup_deadline, 'probe group cleanup timed out')
                time.sleep(.01)
        finally:
            proc.wait()
    return dict(pid=proc.pid, sample_interval_seconds=interval, samples=samples,
                elapsed_seconds=time.monotonic()-start, sampled_group_rss_peak_bytes=peak, budget_verified=False)


def diagnostic_batches(pack, run_step, synchronize, save_reload):
    # Private worker protocol. The CLI stays closed until the GPU supervisor is qualified.
    rng = random.Random(CONFIG['seed'])
    stress = stress_batch(pack)
    times = []
    for batch in (stress, None, stress, None):
        start = time.monotonic()
        run_step(pack, rng, batch)
        synchronize()
        times.append(time.monotonic()-start)
    save_reload()
    return dict(stage='PROBE_TRAIN_DIAGNOSTIC', budget_verified=False, step_seconds=times,
                median_step_seconds=statistics.median(times), max_step_seconds=max(times),
                projected_training_seconds_at_sample_max=max(times)*CONFIG['steps'])


def _diagnose_training_cache(path, receipt, scratch, device):
    start = time.monotonic()
    _, _, cache = verified_train_cache(path, receipt)
    pack = torch.load(io.BytesIO(cache), weights_only=True, map_location='cpu')
    del cache
    load_seconds = time.monotonic()-start
    torch.manual_seed(CONFIG['seed'])
    model = DualEncoder().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=CONFIG['lr'], weight_decay=CONFIG['wd'])
    def run(pack, rng, batch):
        step(model, opt, pack, rng, device, batch)
    def save_reload():
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            path = Path(directory)/'diagnostic.pt'
            torch.save(model.state_dict(), path)
            model.load_state_dict(torch.load(path, weights_only=True, map_location=device))
            torch.cuda.synchronize(device)
    result = diagnostic_batches(pack, run, lambda: torch.cuda.synchronize(device), save_reload)
    return dict(result, cold_load_seconds=load_seconds)


def prepare(path, out):
    m, root = manifest(path), path.parent
    rows, allocation = training_allocation(m, root)
    require(set(m['queries']) == {split for _, _, split in allocation.values() if split != 'train'},
            'blind partitions differ from allocation')
    table = data_path(m, root)
    training = build_training_cache(m, root, rows, allocation, table)
    contract = m.get('spectrum_contract', STRICT_CONTRACT)
    observations = training.get('observations')
    # Only label-free metadata and spectra enter these caches, including for the locked split.
    blind = {}
    seen_row_ids = set(training['spectra'])
    for split in m['queries']:
        require(split in ('dev', 'lockedtest'), 'unknown blind partition')
        queries = blind_queries(m, root, split, table if m['purpose'] == 'production' or contract == ION_CONTRACT else None)
        expected = {(i, qid) for i, (_, qid, part) in allocation.items() if part == split}
        require(all(q['spectra'] for q in queries) and expected ==
                {(s['row_id'], q['query_id']) for q in queries for s in q['spectra']},
                'blind query rows differ from independent allocation')
        if m['purpose'] == 'production' or contract == ION_CONTRACT:
            by_query = defaultdict(list)
            for i, qid in sorted(expected):
                by_query[str(qid)].append(i)
            sources = blind_provenance(table, queries, by_query, contract)
        else:
            sources = {}
        blind[split] = [packed_query(q, contract) for q in queries]
        if sources:
            for q in blind[split]:
                q['row_sources'] = [sources[i] for i in q['row_ids']]
        ids = {i for q in blind[split] for i in q['row_ids']}
        require(not ids & seen_row_ids, 'physical rows overlap between partitions')
        seen_row_ids.update(ids)
    out.mkdir(parents=True, exist_ok=False)
    pack = out/'training.pt'
    torch.save(training, pack)
    qrefs = {}
    for split, queries in blind.items():
        qp = out/f'{split}_blind.pt'
        torch.save(queries, qp)
        qrefs[split] = ref(qp)
    write(out/'VERIFIED.json', dict(schema='own_graph_verified_v2' if observations is not None else 'own_graph_verified_v1',
          **({'spectrum_contract': contract} if observations is not None else {}), purpose=m['purpose'],
          manifest_sha256=sha(path), code_sha256=sha(SOURCE), config=CONFIG, rows=len(rows), anchors=len(training['groups']),
          training=ref(pack), blind=qrefs, blind_counts={s: len(q) for s, q in blind.items()}))


def verified(path, receipt):
    m, v = manifest(path), read(receipt)
    validate_verified(m, v, sha(path), sha(SOURCE))
    return m, v


def validate_verified(m, v, manifest_sha, code_sha):
    version = 'own_graph_verified_v2' if m['schema'] == 'own_graph_v3' else 'own_graph_verified_v1'
    require(v['schema'] == version and v.get('spectrum_contract') == m.get('spectrum_contract')
            and v['manifest_sha256'] == manifest_sha
            and v['config'] == CONFIG and v['code_sha256'] == code_sha and v['purpose'] == m['purpose'],
            'verified receipt differs from manifest/config/code')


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
    # The preparer attests source inputs. Blind workers receive only verified caches.
    checked(receipt.parent, v['training'])
    for b in v['blind'].values():
        checked(receipt.parent, b)
    if mode == 'train':
        raise ValueError('NO_GO: sampled resource probe cannot authorize a production training budget')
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
    sizes = {key: len(g[0]) + len(g[2]) for key, g in pack['graphs'].items()}
    choices = {}
    for group, rows in pack['groups'].items():
        longest = {}
        for row, key in rows:
            peaks = len(pack['spectra'][row][0])
            if key not in longest or peaks > longest[key][0]:
                longest[key] = (peaks, row)
        choices[group] = [(row, key, peaks, {key, *pack['negatives'][key]})
                          for key, (peaks, row) in longest.items()]
    require(len(choices) >= CONFIG['batch'], 'incomplete component stress batch')
    seen, selected = set(), []
    while len(selected) < CONFIG['batch']:
        # Include the longest padded spectrum, then maximize additional atom/bond work.
        def pressure(entry):
            _, (_, _, peaks, keys) = entry
            cost = sum(sizes[k] for k in keys if k not in seen)
            return (cost, peaks) if selected else (peaks, cost)
        group, (row, key, _, keys) = max(((g, x) for g, xs in choices.items() for x in xs), key=pressure)
        selected.append((row, key))
        seen.update(keys)
        del choices[group]
    return selected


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


def probe_partition(model, root, binding, count, out):
    tick = time.monotonic()
    queries = torch.load(checked(root, binding), map_location='cpu', weights_only=True)
    require(len(queries) == count and count > 0, 'incomplete blind probe partition')
    load_seconds = time.monotonic() - tick
    work = [(len(q['keys']), len(q['spectra']) * max(len(s[0]) for s in q['spectra']),
             sum(len(g[0]) + len(g[2]) for g in q['graphs'])) for q in queries]
    chosen = set()
    for axis in range(3):
        order = sorted(range(count), key=lambda i: work[i][axis])
        chosen.update(order[(count-1)*j//4] for j in range(5))
    sampled, times = {}, []
    for i in sorted(chosen):
        begin = time.monotonic()
        sampled[i] = rank_record(model, queries[i], 'cpu')
        times.append(time.monotonic() - begin)
    # Exercise whole-partition sequential JSON I/O. Unsampled scores are size proxies only.
    begin = time.monotonic()
    with tempfile.TemporaryFile(mode='w+', dir=out) as log:
        for i, q in enumerate(queries):
            record = sampled.get(i)
            if record is None:
                record = dict(query_id=q['query_id'], row_ids=q['row_ids'], baseline_keys=q['keys'],
                              ranked_keys=q['keys'], scores=[-0.12345678901234568]*len(q['keys']))
                if 'row_sources' in q:
                    record['row_sources'] = q['row_sources']
            log.write(json.dumps(record, allow_nan=False) + '\n')
        log.flush()
        os.fsync(log.fileno())
        written = log.tell()
    elapsed = time.monotonic() - tick
    return dict(queries=count, rows_written=count, written_bytes=written, load_seconds=load_seconds,
                sequential_write_seconds=time.monotonic()-begin, sample_query_ids=[queries[i]['query_id'] for i in sorted(chosen)],
                sampled_seconds=times, workload_maxima=[max(v[j] for v in work) for j in range(3)],
                projected_seconds=elapsed + (count-len(chosen))*max(times))


def probe_run(model, opt, pack, rng, dev, v, receipt, a, out):
    import numpy as np
    require(set(v['blind']) == set(v['blind_counts']) == {'dev', 'lockedtest'}, 'both blind partitions required')
    start = time.monotonic()
    large = stress_batch(pack)
    times = []
    peak, min_free = 0, free_memory(a['gpu_uuid'])
    torch.cuda.reset_peak_memory_stats(dev)
    while time.monotonic() - start < 240:
        tick = time.monotonic()
        step(model, opt, pack, rng, dev, large if len(times) % 2 == 0 else None)
        torch.cuda.synchronize(dev)
        times.append(time.monotonic() - tick)
        for row in smi('pid,used_gpu_memory,gpu_uuid', 'compute-apps'):
            pid, used, uuid = map(str.strip, row.split(','))
            if pid == str(os.getpid()) and uuid == a['gpu_uuid']:
                peak = max(peak, int(used))
        min_free = min(min_free, free_memory(a['gpu_uuid']))
    require(times and peak, 'incomplete training/NVML probe')
    allocated = torch.cuda.max_memory_allocated(dev)
    reserved = torch.cuda.max_memory_reserved(dev)
    model.to('cpu').eval()
    ranking = {split: probe_partition(model, receipt.parent, v['blind'][split], v['blind_counts'][split], out)
               for split in ('dev', 'lockedtest')}
    step_p95 = float(np.quantile(times, .95))
    write(out/'probe.json', dict(schema='own_graph_probe_v2', **{'pass': False},
          decision='NO_GO_BUDGET_UNVERIFIED', verified_sha256=sha(receipt), gpu_uuid=a['gpu_uuid'],
          nvml_post_step_sample_max_mib=peak, torch_peak_allocated_bytes=allocated, torch_peak_reserved_bytes=reserved,
          minimum_sampled_free_mib=min_free, approved_peak_mib=a['peak_mib'], other_reserved_mib=a['other_reserved_mib'],
          headroom_mib=a['headroom_mib'], steps=len(times), step_seconds_p95=step_p95,
          projected_training_seconds=step_p95 * CONFIG['steps'],
          projected_combined_rank_seconds=sum(part['projected_seconds'] for part in ranking.values()),
          rank_device='cpu', partitions=ranking, elapsed_seconds=time.monotonic()-start,
          limits='NVML post-step samples may miss process peaks. Torch tracks its allocator only. '
                 'Selected workloads and output size proxies cannot certify full runtime or memory.',
          required_outer_timeout_seconds=dict(probe=300, training=6000, combined_rank=900)))
    raise ValueError('NO_GO: sample cannot certify production budgets')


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
    contract = m.get('spectrum_contract', STRICT_CONTRACT)
    queries = blind_queries(m, path.parent, split)
    if contract == ION_CONTRACT:
        allocation = defaultdict(list)
        for i, (_, qid, part) in sorted(allocation_rows(path.parent, m).items()):
            if part == split:
                allocation[str(qid)].append(i)
        blind_provenance(data_path(m, path.parent), queries, allocation, contract)
    queries = [packed_query(q, contract) for q in queries]
    torch.manual_seed(CONFIG['seed'])
    freeze_rank(DualEncoder(), queries, path, split, out, 'cpu', dict(fixture_seed=CONFIG['seed']))


def last_checkpoint(verified_path, trained_path):
    tr = read(trained_path)
    validate_trained(tr, sha(verified_path))
    return checked(trained_path.parent, tr['checkpoint'])


def validate_trained(tr, verified_sha):
    require(tr['schema'] == 'own_graph_trained_v1' and tr['config'] == CONFIG and tr['steps'] == CONFIG['steps']
            and tr['checkpoint']['path'] == 'final.pt' and tr['verified_sha256'] == verified_sha,
            'rank requires matching last-step training receipt')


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


def arm_metrics(records, stats=None):
    import numpy as np
    if stats is None:
        stats = frozen_module(STATS, STATS_SHA)
    vals = np.asarray([np.mean(records[group], axis=0) for group in sorted(records)])
    weights = stats.multinomial_weights(len(vals), 20000, np.random.default_rng(CONFIG['seed']))
    pairs = weights @ vals[:, :2] / len(vals)
    return dict(structures=len(vals), mrr25=float(vals[:, 0].mean()), baseline_mrr25=float(vals[:, 1].mean()),
                recall25=float(vals[:, 2].mean()), delta=float((vals[:, 0] - vals[:, 1]).mean()),
                mrr25_ci95=list(stats.percentile_ci(pairs[:, 0], .05)),
                baseline_mrr25_ci95=list(stats.percentile_ci(pairs[:, 1], .05)),
                delta_ci95=list(stats.percentile_ci(pairs[:, 0] - pairs[:, 1], .05)))


def score_argument(raw):
    path = Path(raw)
    require(str(raw) == str(path), 'noncanonical score argument')
    return canonical_path(path.absolute())


def canonical_path(raw):
    path = Path(raw)
    require(path.is_absolute() and str(path) == str(raw) and '..' not in path.parts
            and path.anchor == '/', 'noncanonical development release path')
    return path


@contextmanager
def directory_fd(path):
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open('/', flags)
    try:
        for name in canonical_path(path).parts[1:]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def snapshot_identity(st):
    return [st.st_dev, st.st_ino, st.st_ctime_ns, st.st_size]


def check_snapshot(entry):
    path = canonical_path(entry['path'])
    ident = entry['identity']
    require(isinstance(ident, list) and len(ident) == 4 and all(type(i) is int for i in ident)
            and re.fullmatch('[a-f0-9]{64}', entry['sha256']), 'invalid custody file identity')
    return path


def snapshot_bytes(entry, *, digest_only=False):
    path = check_snapshot(entry)
    with directory_fd(path.parent) as parent:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    with os.fdopen(fd, 'rb') as f:
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and snapshot_identity(st) == entry['identity'],
                f'SHA snapshot identity mismatch: {path}')
        if digest_only:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
            data = None
        else:
            data = f.read()
            digest = hashlib.sha256(data).hexdigest()
        require(digest == entry['sha256'] and snapshot_identity(os.fstat(fd)) == entry['identity'],
                f'SHA mismatch: {path}')
        return data


def module_from_bytes(path, data):
    module = ModuleType(path.stem)
    module.__file__ = str(path)
    exec(compile(data, str(path), 'exec'), module.__dict__)
    return module


def blind_input(parent, role, root, binding, kind='json', qid=None, *, reader=None):
    # The prepare/rank readers keep their path-based Arrow and streaming hash behavior.
    if reader is None:
        if kind == 'bound_json':
            return json.loads(bound_bytes(root / binding['path'], binding['sha256']))
        if kind == 'module':
            return frozen_module(root / binding['path'], binding['sha256'])
        path = checked(root, binding)
        if kind in ('check', 'table'):
            return path
        if kind == 'lines':
            return jsonlines(path)
        return read(path)
    return reader.load(parent, role, root, binding, kind, qid)


class ScoreInputs:
    """Per-call grants from the independent v2 publication, separate from producer pointers."""
    def __init__(self, release, release_entry):
        self.release = release
        self.release_sha = release_entry['sha256']
        self.entries = {}
        self.used = set()
        label = release['labels']
        check_snapshot(label)
        for entry in [release_entry, *release['prelabel']]:
            check_snapshot(entry)
            require(entry['path'] != label['path'] and entry['identity'][:2] != label['identity'][:2]
                    and entry['sha256'] != label['sha256'], 'development release prelabel/label overlap')
        for entry in release['prelabel']:
            qid = entry['query_id']
            key = entry['parent'], entry['role'], qid
            require((qid is None or type(qid) is int) and key not in self.entries, 'duplicate or invalid role')
            self.entries[key] = entry
        record = canonical_path(release['open_record'])
        require(record == Path(release_entry['path']).parent/'DEV_LABEL_OPEN.json'
                and all(e['path'] != str(record) for e in [label, release_entry, *self.entries.values()]),
                'invalid custody open record')

    def entry(self, parent, role, qid=None):
        key = parent, role, qid
        require(key in self.entries, f'missing development release role: {key}')
        return self.entries[key]

    def load(self, parent, role, root, binding, kind='json', qid=None):
        entry = self.entry(parent, role, qid)
        path = Path(entry['path'])
        require(binding['path'] == entry['wire'] and entry['wire'] in (str(path), os.path.relpath(path, root))
                and binding['sha256'] == entry['sha256'], f'unauthorized development release pointer: {role}')
        data = snapshot_bytes(entry, digest_only=kind == 'check')
        self.used.add((parent, role, qid))
        if kind == 'check':
            return path
        if kind == 'bytes':
            return data
        if kind == 'table':
            return io.BytesIO(data)
        if kind == 'lines':
            return [json.loads(line) for line in io.BytesIO(data)]
        if kind == 'module':
            return module_from_bytes(path, data)
        return json.loads(data)

    def open_labels(self, evidence):
        require(self.used == self.entries.keys(), 'unused development release roles')
        doc = self.release
        record = Path(doc['open_record'])
        with directory_fd(record.parent) as parent:
            st = os.fstat(parent)
            require([st.st_dev, st.st_ino] == doc['open_directory_id'], 'custody directory changed')
            fd = os.open(record.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
            with os.fdopen(fd, 'w') as f:
                json.dump(dict(event='DEV_LABEL_OPEN', release_sha256=self.release_sha, **evidence), f)
                f.write('\n')
                f.flush()
                os.fsync(fd)
            os.fsync(parent)
        return [json.loads(line) for line in io.BytesIO(snapshot_bytes(doc['labels']))]


@contextmanager
def score_chemistry(reader, root):
    def source(role, path, digest):
        return reader.load('release', role, root, dict(path=str(path), sha256=digest), 'bytes')

    chem_source = source('chem', CHEM_PATH, CHEM_SHA)
    baseline_source = source('baseline', BASELINE_PATH, BASELINE_SHA)
    chemistry = module_from_bytes(CHEM_PATH, chem_source)
    baseline = module_from_bytes(BASELINE_PATH, baseline_source)
    require(tuple(chemistry.ADDUCT_LIST) == chem.ADDUCT_LIST, 'project adduct vocabulary changed')
    # Score candidates can repeat, but approvals and cached identities belong to this release only.
    lookup = lru_cache(maxsize=32768)(partial(canonical_molecule, chemistry=chemistry, baseline=baseline))
    token = _score_chemistry.set((chemistry, lookup))
    try:
        yield
    finally:
        _score_chemistry.reset(token)


def development_release(path, blind):
    digest, publication, receipt_sha = blind
    pin = DEV_RELEASES.get((path, digest))
    require(pin is not None and len(pin) == 3, 'missing independent v2 development release pin')
    release_path, release_sha, identity = pin
    anchor = dict(path=str(release_path), sha256=release_sha, identity=identity)
    release = json.loads(snapshot_bytes(anchor))
    require(release.get('schema') == 'own_graph_dev_release_v2' and release.get('scope') == 'dev'
            and release['manifest_sha256'] == digest, 'invalid development release schema or scope')
    reader = ScoreInputs(release, anchor)
    def load(role, target, expected):
        return reader.load('release', role, path.parent, dict(path=str(target), sha256=expected))
    m = load('manifest', path, digest)
    validate_manifest_header(m)
    validate_publication(m, load('publication', publication, receipt_sha), digest)
    require(release['purpose'] == m['purpose'] and release['allocation_sha256'] == m['allocation']['sha256']
            and release['query_sha256'] == m['queries']['dev']['sha256'], 'development release scope mismatch')
    if 'dev_labels' in m:
        label, request = release['labels'], m['dev_labels']
        require(request['path'] == label['wire'] and label['wire'] in (label['path'], os.path.relpath(label['path'], path.parent))
                and request['sha256'] == label['sha256'], 'development release target mismatch')
    return m, reader


def score(path, out, split):
    require(split == 'dev', 'score is development-only; lockedtest stays closed')
    path, out = score_argument(path), score_argument(out)
    blind = BLIND_RELEASES.get(path)
    require(blind is not None, 'NO_GO: no independent blind preparation receipt for manifest')
    m, reader = development_release(path, blind)
    release = reader.release
    require(str(out) == release['rank_run'], 'development release rank run mismatch')
    manifest_sha, code_sha, label_sha = blind[0], release['code_sha256'], release['labels']['sha256']
    reader.load('release', 'source', path.parent, dict(path=str(SOURCE), sha256=code_sha), 'check')
    ranked_sha = reader.entry('release', 'ranked')['sha256']
    r = reader.load('release', 'ranked', out, dict(path='RANKED.json', sha256=ranked_sha))
    require(r['schema'] == 'own_graph_ranked_v1' and r['purpose'] == m['purpose'] and r['split'] == split
            and r['manifest_sha256'] == manifest_sha and r['code_sha256'] == code_sha and
            r['query_sha256'] == m['queries'][split]['sha256'], 'ranking is not frozen for this manifest')
    if m['purpose'] == 'production':
        require({'verified_receipt', 'trained_receipt', 'checkpoint_sha256'} <= r.keys(),
                'missing production training receipts')
        v = reader.load('ranked', 'verified', out, r['verified_receipt'])
        validate_verified(m, v, manifest_sha, code_sha)
        tr = reader.load('ranked', 'trained', out, r['trained_receipt'])
        validate_trained(tr, r['verified_receipt']['sha256'])
        require(tr['checkpoint']['sha256'] == r['checkpoint_sha256'], 'ranking checkpoint differs from training receipt')
        trained_dir = Path(reader.entry('ranked', 'trained')['path']).parent
        reader.load('trained', 'checkpoint', trained_dir, tr['checkpoint'], 'check')
        verified_dir = Path(reader.entry('ranked', 'verified')['path']).parent
        buffer = reader.load('verified', 'blind.dev', verified_dir, v['blind'][split], 'table')
        cache = torch.load(buffer, weights_only=True, map_location='cpu')
        sources = {q['query_id']: (q['row_ids'], q['row_sources']) for q in cache}
    else:
        require(r.get('fixture_seed') == CONFIG['seed'], 'missing fixture provenance')
    records = reader.load('ranked', 'rankings', out, r['rankings'], 'lines')
    with score_chemistry(reader, path.parent):
        queries = blind_queries(m, path.parent, split, reader=reader)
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
        rows = reader.load('manifest', 'allocation', path.parent, m['allocation'], 'lines')
        components = {qid: comp for comp, qid, part in allocation_rows(path.parent, m, rows=rows).values() if part == 'dev'}
        require(set(by_id) == set(components), 'development allocation differs from rankings')
        comparators = {}
        refs = m.get('dev_comparators', {})
        for name in ('v80', 'x1full'):
            comp = {}
            if name in refs:
                for row in reader.load('manifest', name, path.parent, refs[name], 'lines'):
                    qid = row['query_id']
                    require(qid in by_id and qid not in comp and set(row['scores']) <= set(by_id[qid][1]['baseline_keys']),
                            'invalid reference candidate identities')
                    comp[qid] = row['scores']
            comparators[name] = comp
        stats = reader.load('release', 'stats', path.parent, dict(path=str(STATS), sha256=STATS_SHA), 'module')
        labels = reader.open_labels(dict(manifest_sha256=manifest_sha, code_sha256=code_sha, ranked_sha256=ranked_sha,
                                         rankings_sha256=r['rankings']['sha256'], labels_sha256=label_sha))
        require(len(labels) == len(queries) and {l['query_id'] for l in labels} == set(by_id), 'dev label ids mismatch')
        grouped = defaultdict(lambda: defaultdict(list))
        comparisons = defaultdict(list)
        arms = {}
        for l in labels:
            q, result = by_id[l['query_id']]
            truth, group, arm = l['truth_key'], components[l['query_id']], l['arm']
            require(arm in ('ood', 'control') and arms.setdefault(group, arm) == arm and re.fullmatch('[A-Z]{14}', truth),
                    'invalid development arm or label')
            comparisons[group].append((q, result))
            def rr(keys):
                return 1/(1+keys.index(truth)) if truth in keys else 0.
            a, b = rr(result['ranked_keys']), rr(result['baseline_keys'])
            grouped[arm][group].append((a, b, int(bool(a))))
        if m['purpose'] == 'production':
            require({arm: len(groups) for arm, groups in grouped.items()} == {'ood': 128, 'control': 128},
                    'development label cohort differs from the approved release')
        diagnostics = {name: centered_correlation(comparisons, comp) for name, comp in comparators.items()}
        return dict(split='dev', purpose=m['purpose'], queries=len(queries), rankings_sha256=r['rankings']['sha256'],
                    labels_sha256=label_sha, without_candidates=sum(not q['candidates'] for q in queries),
                    arms={arm: arm_metrics(rows, stats) for arm, rows in grouped.items()}, correlations=diagnostics,
                    correlation_gate=all(d['rho'] is not None and abs(d['rho']) <= .80 for d in diagnostics.values()),
                    independence='unverified')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('prepare', 'prepare-train', 'probe-train', 'train', 'rank', 'score'):
        p = sub.add_parser(action)
        p.add_argument('--manifest', type=str if action == 'score' else Path, required=True)
        p.add_argument('--output', type=Path, required=True, help='new directory, or new JSON file for score')
        if action in ('train', 'probe-train'):
            p.add_argument('--verified', type=Path, required=True)
            p.add_argument('--gpu-approval', type=Path, required=True)
        if action == 'train':
            p.add_argument('--probe-five-minutes', action='store_true')
        if action == 'rank':
            p.add_argument('--verified', type=Path)
            p.add_argument('--trained', type=Path)
            p.add_argument('--fixture', action='store_true')
        if action in ('rank', 'score'):
            p.add_argument('--split', choices=['dev', 'lockedtest', 'history'], required=True)
        if action == 'score':
            p.add_argument('--ranked', required=True)
    args = parser.parse_args(argv)
    if args.action == 'prepare':
        prepare(args.manifest, args.output)
    elif args.action == 'prepare-train':
        prepare_train(args.manifest, args.output)
    elif args.action == 'probe-train':
        probe_train(args.manifest, args.verified, args.gpu_approval, args.output)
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
