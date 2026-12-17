"""Validate the recorded camera, gallery and pipeline probes for the exact HTML."""
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent / 'release'


def require(ok, label):
    if not ok:
        raise ValueError(label)


def verify_release(html):
    def read(name):
        return json.loads((HERE / name).read_bytes())

    for file, digest in read('checksums.json').items():
        require(hashlib.sha256((HERE / file).read_bytes()).hexdigest() == digest, file)
    regen = read('regeneration.json')
    require(regen['generated'] == read('../../engine/generated/build.json'), 'compiler')
    for file, digest in regen['unchanged'].items():
        require(hashlib.sha256((HERE.parent / file).read_bytes()).hexdigest() == digest, file)
    for file, digest in regen['gallery'].items():
        require(hashlib.sha256((HERE.parents[1] / 'gallery' / file).read_bytes()).hexdigest() == digest, file)
    require(read('flight.json')['scenes'] == read('hosted.json')['scenes'], 'offline and hosted particle states')
    pipeline = read('pipeline.json')
    require(pipeline['compiler'] == read('../../engine/generated/build.json'), 'compiler in inspector')
    sample = pipeline['gravitySample']
    require(sample['passed'] and sample['limit'] == 2e-6, 'acceleration check')
    require(len(sample['gpu']) == len(sample['cpu']) == len(sample['bodies']) == 40, 'sample size')
    residual = max(abs(x-y) for x,y in zip(sample['gpu'], sample['cpu']))
    require(residual == sample['peak'] <= 2e-6, 'acceleration residual')
    for hosted, filename in enumerate(('flight.json','hosted.json')):
        record = read(filename)
        require(record['html'] == html and record['pass'] and record['isolation'], filename)
        require(record['projectPath'] == bool(hosted) and not record['errors'] and not record['external'], 'environment')
        probe = record['probe']
        require(probe['rejected'] and probe['mutation'] == 'Source mismatch', 'negative controls')
        require(probe['lanes'] == 40 and probe['peak'] <= 2e-6 and all(probe['hashes'].values()), 'GPU probe')
        programs = dict(pipeline['programs'], flight_force=record['orion'])
        require(set(programs) == {'flight_force','disk','sky','body','accel','kick','drift',
                                  'dynamics','lenia','particle3d','sprites','develop'}, 'programs')
        for key, p in programs.items():
            require(p['draws'] > 0 and p['expected'] == p['hashes'] and
                    len(p['hashes']) == 2 and all(len(h) == 64 for h in p['hashes']), key)
        m = record['calibration']
        require(m['tracking'] < 1e-5 and m['coast'] < 1e-5 and m['boundary'] < 1e-5 and m['steps'] == 2, 'clock')
        require(abs(m['braking'] - 3) < 1e-9 and not m['stopped'] and m['heldBrake'] and m['heldMatch'], 'brake')
        require(math.isclose(m['gain'][1]/m['gain'][0],100), 'thrust')
        require(len(m['translations']) == 6 and len(m['rotations']) == 3, 'axes')
        for i, row in enumerate(m['translations']):
            expected = [0,0,0]
            expected[i%3] = 1 if i < 3 else -1
            require(math.dist(row, expected) < 1e-8, 'translations')
        for i, row in enumerate(m['rotations']):
            for j, magnitude in enumerate(row):
                require(magnitude < 1e-10 if j == (1,0,2)[i] else magnitude > .1, 'rotations')
        require(m['orthogonal'] < 1e-10 and m['orbitError'] < 1e-8 and m['moved'] > 1, 'orbit')
        require(m['curved'] == m['surface'] == 6 and not m['miss'] and m['heightRatio'] > 1.00019, 'clearance')
        require(record['rotateHeight'] >= .00023 - 1e-10, 'resize')
        routes = record['routes']
        require({(r['from'],r['to']) for r in routes} == {(i,j) for i in range(10) for j in range(10) if i != j}, 'pairs')
        require(all(r['contact'] is None and r['miss'] < 1e-5 and r['jump'] < .12 for r in routes), 'paths')
        end = record['arrival']
        require(end['id'] == 3 and end['relative'] == 0 and abs(end['radius']-3.65)<1e-5, 'arrival')
        disk = record['disk']
        require(disk['first']['h'] != disk['hot']['h'] and disk['hot']['n'] > 1000, 'disk temperature')
        require(len({p['name'] for p in record['scenes']}) == 10, 'scene coverage')
        for row in record['scenes']:
            final = row['after']
            require(final == row['repeat'] and not final['bad'] and not final['error'], 'restart')
            require(row['initial']['h'] != final['h'], 'simulation')
            before, after = row['beforeFrame'], row['afterFrame']
            require(before['h'] != after['h'] and min(before['n'],after['n']) > 100, 'visible change')
