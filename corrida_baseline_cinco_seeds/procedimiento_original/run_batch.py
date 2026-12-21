"""Run the current 7000-demand baseline, three workers, independent seeds."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys

batch = Path(__file__).resolve().parent
repo = batch.parents[1]
manifest = json.loads((batch / 'batch_metadata.json').read_text())

def run(seed):
    destination = batch / f'seed_{seed}'
    log = batch / f'seed_{seed}.log'
    print(f'Starting seed {seed}', flush=True)
    with log.open('w') as stream:
        result = subprocess.run([sys.executable, str(repo / 'run_kpis.py'), '--seed', str(seed),
                                 '--days', str(manifest['days']), '--excel', '--output', str(destination)],
                                cwd=repo, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Seed {seed} failed; see {log}')
    runs = list(destination.glob('*/kpis.json'))
    if len(runs) != 1:
        raise RuntimeError(f'Expected one result for seed {seed}, found {len(runs)}')
    print(f'Completed seed {seed}: {runs[0].parent}', flush=True)
    return str(runs[0].parent)

with ThreadPoolExecutor(max_workers=3) as executor:
    futures = [executor.submit(run, seed) for seed in manifest['seeds']]
    completed = [future.result() for future in as_completed(futures)]
(batch / 'completed_runs.json').write_text(json.dumps(sorted(completed), indent=2) + '\n')
print('All five replications completed.', flush=True)
