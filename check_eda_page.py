"""Check the report flow, source data, and published page without changing any outputs."""
import json
import re
import subprocess
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
src = (root / 'eda_page.src.html').read_text()
page = (root / 'eda_page.html').read_text()
script = page.split('<script>')[1].split('</script>')[0]
read = lambda name: json.loads((root / 'eda_outputs' / (name+'.json')).read_text())
payload, end = json.JSONDecoder().raw_decode(script.split('composition}=',1)[1])
charts = json.JSONDecoder().raw_decode(script.split(',C=',1)[1])[0]
X, R = payload['X'], payload['R']
U, D = read('robustness'), read('combined')
expected = ['problem','data','hypotheses','quality','split','profile','time','kpi','relations',
            'followups','rules','test','pool','pilot','model']
# A and B each need visible evidence for all 13 questions.
assert '<details' not in src and '<summary' not in src
assert set(re.findall(r"finding\((?:k|'A'|'B'),'([PF]\d+)'",src)) == set(R['tests_B'])
for sample in ('A','B'):
    assert f"evidence('{sample}')" in src and f"followCharts('{sample}')" in src
    assert f"finding('{sample}','P5',days('{sample}')" in src
assert len(expected)==15
assert re.findall(r"step\('([a-z]+)'",src) == expected
assert page == src.replace('/*DATA*/',json.dumps(payload,ensure_ascii=False)).replace('/*CHARTS*/',json.dumps(charts,ensure_ascii=False))
assert charts == read('charts')
assert 'tests_A_order_ids' not in X and 'tests_B_order_ids' not in R
assert R['tests_B'] == read('results')['tests_B'] and len(R['tests_B']) == 13
assert payload['composition'] == U['composition']
assert R['trees']['AB'] == D['tree'] and R['intervals']==U['intervals_pp']
assert R['smart'] == D['smart'] and R['features']==D['features']
assert len(payload['SPEC'])==D['features']['n_features']
assert all(f['known_at_prediction'] for f in payload['SPEC'])
# Check both order-level series against the underlying lines in sample A.
import csv
from collections import defaultdict
from decimal import Decimal
a_ids = set(read('explore')['tests_A_order_ids'])
totals = defaultdict(lambda: [Decimal(0),Decimal(0)])
with (root/'data/clean/lines_clean.csv').open() as f:
    for r in csv.DictReader(f):
        if r['order_id'] in a_ids:
            year, month, _ = r['order_date'].split('-')
            key = (year+'Q'+str((int(month)-1)//3+1), r['sales_channel'])
            totals[key][0] += Decimal(r['line_revenue'])
            totals[key][1] += Decimal(r['net_revenue'])
assert len(charts['channel_quarter']) == len(charts['gross_quarter']) == 11
for g,n in zip(charts['gross_quarter'],charts['channel_quarter']):
    assert g['quarter'] == n['quarter']
    for channel in ('Marketplace','Website','Store'):
        assert [Decimal(str(g[channel])),Decimal(str(n[channel]))] == totals.pop((g['quarter'],channel))
        assert g[channel] >= n[channel]
assert not totals
# Rebuild each matched cohort from line items, independent of the order aggregation.
from collections import Counter
orders = {}
with (root/'data/clean/lines_clean.csv').open() as f:
    for r in csv.DictReader(f):
        y, m, _ = r['order_date'].split('-')
        if y not in ('2025','2026') or int(m)>9:
            continue
        o = orders.setdefault(r['order_id'], [r['customer_id'],r['order_date'],r['sales_channel'],Decimal(0),Decimal(0),False])
        o[3] += Decimal(r['line_revenue'])
        o[4] += Decimal(r['net_revenue'])
        o[5] |= int(r['returned_quantity']) > 0
for sample in ('A','B','AB'):
    by_person = defaultdict(lambda: defaultdict(list))
    for order, (customer, date, channel, gross, net, ret) in sorted(orders.items()):
        if sample == 'AB' or (order in a_ids) == (sample == 'A'):
            by_person[customer][date[:4]].append((date,channel,gross,net,ret))
    matrix = Counter()
    matched = defaultdict(list)
    for pair in by_person.values():
        if len(pair)!=2:
            continue
        def primary(year):
            # Match stable chronological order, then highest order ID on the same date.
            seq = sorted(pair[year], key=lambda row:row[0])[::-1]
            return Counter(row[1] for row in seq).most_common(1)[0][0]
        old,new = primary('2025'), primary('2026')
        matrix[old,new] += 1
        group = 'other' if new!='Marketplace' else 'stayed' if old==new else 'moved'
        matched[group].append(pair)
    if sample!='AB':
        expected_table = R['explore_effects' if sample=='A' else 'tests_B']['P2']['table']
        assert all(matrix[c,d]==n for c,row in expected_table.items() for d,n in row.items())
    for group, pairs in matched.items():
        item = charts['migration'][sample][group]
        assert item['n']==len(pairs)
        for year in ('2025','2026'):
            rows = [r for pair in pairs for r in pair[year]]
            assert item[year] == dict(orders=len(rows), returned=sum(r[4] for r in rows),
                gross=float(sum(r[2] for r in rows)), net=float(sum(r[3] for r in rows)))
# Independently remove people with a tie on both order count and latest date.
def clear_channel(rows):
    counts = Counter(r[1] for r in rows)
    top = {c for c,n in counts.items() if n==max(counts.values())}
    last = max(r[0] for r in rows if r[1] in top)
    return len({r[1] for r in rows if r[1] in top and r[0]==last})==1

stable = [pair for pair in matched['moved'] if all(clear_channel(rows) for rows in pair.values())]
assert len(stable)==charts['migration_sensitivity']['n']==89
for year in ('2025','2026'):
    rows = [r for pair in stable for r in pair[year]]
    assert charts['migration_sensitivity'][year]==dict(orders=len(rows),returned=sum(r[4] for r in rows),
        gross=float(sum(r[2] for r in rows)), net=float(sum(r[3] for r in rows)))
assert 'trend(C.gross_quarter,' in src and 'trend(C.channel_quarter,' in src
for key in 'AB':
    v = charts['ret_day'][key]
    assert len(v['rate'])==len(v['n'])==len(charts['ret_day']['days'])
    test = R['explore_effects' if key=='A' else 'tests_B']
    assert sum(v['n'])==test['F1']['n']
    assert set(charts['fast_returns'][key]) == set(test['F3']['rates']) == {'2025','2026'}
    for year, rate in test['F3']['rates'].items():
        assert charts['fast_returns'][key][year]==rate
assert sum(X['splits'][k]['orders'] for k in 'AB') == D['features']['n_rows']
for href in re.findall(r'href="([^"#]+)"',src):
    assert (root / href).is_file(), href
if shutil.which('node'):
    subprocess.run(['node','--check'],input=script,text=True,check=True)
for key, data in charts['descriptive'].items():
    tests = R['explore_effects' if key=='A' else 'tests_B']
    gap = data['F4']['2026']['Marketplace']['loss_rate'] - data['F4']['2025']['Marketplace']['loss_rate']
    assert abs(tests['F4']['effect'] - 100 * gap) < 1e-8
    assert abs(tests['F5']['effect'] - (data['F5']['within'] - data['F5']['mix'])) < 1e-8
    reference = read('robustness')['trees'][key]['within_mix']['kept_share']
    for part, value in data['F5'].items():
        assert abs(value + 100 * reference[part]) < 1e-7
    rates = []
    for year in ('2025', '2026'):
        rows = data['F4'][year].values()
        assert all(abs(r['returned']/r['orders'] - r['return_rate']) < 1e-9 for r in rows)
        rates.append(sum(r['sales_share'] * r['loss_rate'] for r in rows))
    assert abs(100 * (rates[1] - rates[0]) - data['F5']['change']) < 1e-7
print('PASS report structure, embedded data, charts, feature handoff and links')
