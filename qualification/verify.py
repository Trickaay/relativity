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
    browser = read('release/result.json')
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
    lighting = read('release/lighting.json')
    play = read('release/checks.json')
    check(lighting['html'] == play['html'] == browser['html'], 'candidate')
    check(lighting['lighting'] == play['interaction'] == 'PASS', 'browser tests')
    check(lighting['maxDelta'] < .0001 and lighting['rejected'], 'discs')
    check(lighting['graphics']['moonMatch'] and len(lighting['sweep']) == 9, 'bodies')
    check(play['mapAligned'] and play['impulse']['changed'] == [12, 13, 14], 'controls')
    data = read('../engine/encounters.json')
    sources = read('../engine/sources.json')
    check(len(data) == len(play['flights']) == len(sources) == 4, 'encounters')
    for mission, row, src in zip(data, play['flights'], sources):
        check(mission['title'] == row['title'] == src['title'], 'title')
        track = mission['orbit']
        check(len(track) == src['craft']['samples'] == row['matched'] == row['count'], 'samples')
        check(len(mission['sun']) == src['sun']['samples'], 'sun')
        check(all(len(v) == 6 and all(map(math.isfinite, v)) for v in track + mission['sun']), 'vector')
        ranges = [math.hypot(*v[:3]) for v in track]
        check(row['i'] == mission['nearest'] == ranges.index(min(ranges)), 'closest sample')
        check(abs(row['range'] - min(ranges)) < 1e-7, 'range')
        check(abs(row['maxError'] - src['craft']['midpointMaxKm']) < 1e-7, 'interpolation')
    branch = read('release/results.json')
    offline = read('release/offline.json')
    check(branch['projectPath'] and offline['projectPath'] is False, 'hosting')
    check(dict(offline, projectPath=True) == branch and branch['html'] == browser['html'], 'replay')
    check(all(branch[k] for k in ['pass','exact','blind','grazing','last','gap','vacuum']), 'branch')
    check(branch['body']=='Earth' and abs(branch['surface']-6378.137)<.00001, 'surface')
    check(branch['zero']['base']==branch['zero']['path'], 'zero impulse')
    check(branch['100']['base']==branch['-100']['base']==branch['zero']['base'], 'control')
    check(branch['100']['path']!=branch['-100']['path'], 'opposing impulses')
    from compare_flight import at, data as mission
    check(len(mission['orion'])==6415 and len(mission['flags'])==54, 'coverage')
    for j, v in enumerate(data[0]['orbit']):
        i=3329+j
        m=at(mission['moon'], i*120)
        relative=[a-b for a,b in zip(mission['orion'][i], m)]
        check(math.dist(v[:3],relative)<.001, 'lunar frame')
    from check_release import verify_release
    verify_release(browser['html'])
    from compare_flight import validate
    coast = validate(branch)
    comparison = read('release/comparison.json')
    check(comparison.pop('mutationRejected') and coast == comparison, 'coasts')
    print('Verified', len(release), 'build files, gravity, lighting, four encounters, takeover, flight, gallery and pipeline receipts')


if __name__ == '__main__':
    verify()
