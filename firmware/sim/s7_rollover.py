"""S7: the clock rolls over. SYS_TIME (32-bit ms) and the system tick (32-bit, 10 kHz) both pass 2^32 at 49.7 days of
running; a board that never sleeps (battery master, bench) gets there. Every suite S1, S3-S6, S8 and S10 is run again with the
board clock started just before that moment (SIM_CLOCK_START_MS, sim_core.cpp), at five different distances, so the
roll-over lands in the boot, the config load, debounce, inrush, retry, time-out, flasher and sleep timing in turn.
The suites without a sleep check also run with the clock at 100 s, as if the car had been on for a while: a test that
only ever acts just after power-up hid a dead counter button (2027-01-02).
A suite passes here only if every one of its own checks passes. About 5 minutes on 4 cores.
Usage: python3 s7_rollover.py <so-dir>"""
import glob, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SO = sys.argv[1] if len(sys.argv) > 1 else '/tmp/simout'
SUITES = ['s1_system', 's3_features', 's4_can_system', 's5_car_cycle', 's5_drive_cycle', 's6_failure', 's8_blocks', 's10_rules']
BEFORE_MS = [700, 1500, 2200, 4000, 8000]                # power-up this long before the roll-over

def run(job):
    suite, start, text = job
    d = os.path.join(SO, f's7_{suite}_{start}'); os.makedirs(d, exist_ok=True)      # own folder: suites overwrite each other's copies
    for f in glob.glob(os.path.join(SO, 'custompdm_*_unit*.so')): shutil.copy(f, d)
    env = dict(os.environ, SIM_CLOCK_START_MS=str(start))
    p = subprocess.run([sys.executable, os.path.join(HERE, suite + '.py'), d], capture_output=True, text=True, env=env)
    shutil.rmtree(d, ignore_errors=True)
    bad = [l for l in p.stdout.splitlines() if l.startswith(('FAIL', 'XPASS'))] + p.stderr.splitlines()[-2:]
    return suite, text, p.returncode == 0 and not bad, bad

jobs = [(s, 2 ** 32 - b, f'the clock rolling over {b} ms after power-up') for s in SUITES for b in BEFORE_MS]
jobs += [(s, 100000, 'the clock at 100 s from the start') for s in SUITES if not s.startswith('s5')]; n_bad = 0    # s5: a real wake-up always starts at 0

with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
    for suite, text, ok, bad in ex.map(run, jobs):
        n_bad += not ok
        print(f"{'PASS' if ok else 'FAIL'} {suite} with {text}" + ''.join('\n    ' + x[:300] for x in bad), flush=True)
print(f'S7: {len(jobs) - n_bad} of {len(jobs)} suite runs passed'); sys.exit(1 if n_bad else 0)
