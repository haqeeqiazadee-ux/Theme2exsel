"""Final category plan = rule moves, overridden by reviewer flags, plus reviewer placements of unruled keeps."""
import glob
import json
import collections
import classify as K
LP = {K.catfix_path(K.catfix_leaf_id(k)): K.catfix_leaf_id(k) for k in K.LEAF}
cur = {p['id']: p['cat'][0] for p in K.D['prods']}
st = {p['id']: p['st'] for p in K.D['prods']}
T = {p['id']: p['t'] for p in K.D['prods']}
moves = {p['id']: p['to'] for p in json.load(open('plan.json', encoding='utf-8'))}
src = collections.Counter()
for f in glob.glob('rev/flags_*.jsonl'):
    for line in open(f, encoding='utf-8'):
        if not line.strip():
            continue
        x = json.loads(line)
        moves[x['id']] = LP[x['correct']]
        src[f.split('flags_')[1][:5]] += 1
final = [{'id': i, 'from': cur[i], 'to': t, 'st': st[i], 't': T[i]} for i, t in moves.items() if t != cur[i]]
json.dump(final, open('final_plan.json', 'w', encoding='utf-8'), ensure_ascii=False)
pairs = collections.Counter((K.catfix_path(m['from']), K.catfix_path(m['to'])) for m in final)
with open('final_summary.txt', 'w', encoding='utf-8') as f:
    for (a, b), n in pairs.most_common():
        f.write(f'{n:5d}  {a}  ->  {b}\n')
print(len(final), 'published', sum(m['st'] == 'publish' for m in final), dict(src))
