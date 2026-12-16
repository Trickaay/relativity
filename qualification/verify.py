"""Replay the checked-in measurements without launching a browser or compiler."""
from pathlib import Path
import hashlib
import json
import math

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STAGES = {'prime', 'half', 'drift', 'refresh', 'step1', 'step8', 'step64'}
LIMITS = (5e-5, 5e-6, 2e-6)


def read(name):
    return json.loads((HERE / name).read_bytes())


def check(ok, field):
    if not ok:
        raise ValueError(field)


def verify():
    release = read('../RELEASE.json')
    for path, expected in release.items():
        check(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected, path)
    browser = read('result.json')
    check(browser['html'] == release['index.html'], 'tested page')
    check(browser['massTest'] and not browser['errors'] and not browser['external'], 'browser')
    generated = read('../engine/generated/build.json')
    for name, expected in generated['files'].items():
        prefix = 'engine/' if name.endswith('.rfrk') else 'engine/generated/'
        check(release[prefix + name] == expected, name)

    ref, web, errors = read('cpu.json'), read('states.json'), read('error.json')
    native = read('vulkan.json')
    check(native['passed'] and set(native['stages']) == STAGES, 'Vulkan')
    check(set(ref) == set(web) == set(errors) == STAGES, 'stages')
    for stage in sorted(STAGES):
        rows = native['stages'][stage]
        check(len(rows) == len(web[stage]) == len(ref[stage]) == len(errors[stage]) == 3, stage)
        for bank, limit in enumerate(LIMITS):
            obs, cpu = web[stage][bank], ref[stage][bank][:40]
            check(len(obs) == len(cpu) == 40 and all(map(math.isfinite, obs)), stage)
            if bank < 2:
                check(obs[3::4] == cpu[3::4], 'mass or index')
            error = max(abs(a - b) for a, b in zip(obs, cpu))
            check(error == errors[stage][bank] and error <= limit, (stage, bank))
            row = rows[bank]
            check(row['passed'] and row['limit'] == limit and 0 <= row['error'] <= limit, row)
    year = read('year.json')
    samples = year['observations']
    check(year['frames'] == 1461 and len(samples) == 61, 'duration')
    peak = max(abs(v['energy'] / year['initial']['energy'] - 1) for v in samples)
    check(peak == year['peak'] == browser['yearPeak'] and peak < .001, 'energy')
    check(all(.95 < v['earth'] < 1.05 and .002 < v['moon'] < .0032 for v in samples), 'range')
    print('Verified', len(release), 'build files, seven WebGL comparisons, Vulkan summary and year samples')


if __name__ == '__main__':
    verify()
