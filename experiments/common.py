import json
import os
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
RESULTS = os.path.join(ROOT, 'results')
FIGS = os.path.join(RESULTS, 'figures')
os.makedirs(FIGS, exist_ok=True)
THR_FILE = os.path.join(RESULTS, 'thresholds.json')


def load_thresholds():
    with open(THR_FILE) as f:
        return json.load(f)


def run_many(fn, jobs, procs=8):
    with Pool(procs) as p:
        return p.map(fn, jobs)
