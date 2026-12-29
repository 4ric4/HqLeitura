#!/usr/bin/env bash
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
SOURCE="$(dirname "$APP_DIR")/catalogo.jsonl"
python3 - "$SOURCE" "$APP_DIR/public/data" <<'PY'
import json, re, sys, unicodedata
from pathlib import Path
source, destination = Path(sys.argv[1]), Path(sys.argv[2])
def norm(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFD', s).encode('ascii','ignore').decode().lower()).strip()
def publisher(name):
    n = norm(name)
    if re.search(r'marvel|homem.?aranha|vingadores|x-men|wolverine|demolidor|thor|hulk|capitao america|quarteto fantastico|deadpool|pantera negra', n): return 'marvel'
    if re.search(r'dc comics|dc panini|batman|superman|super-homem|mulher-maravilha|liga da justica|lanterna verde|flash|coringa|aquaman|darkseid', n): return 'dc'
    return 'outras'
def named_saga(name):
    n = norm(name)
    for terms, label in [(['guerra civil'], 'Guerra Civil'), (['guerra secreta','secret wars'], 'Guerras Secretas'), (['crise nas infinitas terras'], 'Crise nas Infinitas Terras'), (['flashpoint'], 'Flashpoint'), (['invasao secreta'], 'Invasão Secreta'), (['reinado sombrio'], 'Reinado Sombrio'), (['noite mais densa'], 'A Noite Mais Densa')]:
        if any(t in n for t in terms): return label
    return ''
issue = re.compile(r'\s+(?:n[º°.]?\s*|#\s*|vol(?:ume)?\.?\s*|ediç[aã]o\s+(?:n[º°.]?\s*)?)(\d+)\b.*$', re.I)
unique = {}
with source.open(encoding='utf8') as f:
    for line in f:
        try:
            item = json.loads(line)
            name = item.get('nome', '').strip()
            if not name: continue
            unique.setdefault(norm(name), {'nome':name,'link_post':item.get('link_post',''),'links_download':item.get('links_download',[])})
        except (json.JSONDecodeError, TypeError): pass
records = []
counts = {}
for item in unique.values():
    match = issue.search(item['nome'])
    base = re.sub(r'\s+[-–—,:]+\s*$','',item['nome'][:match.start()]).strip() if match else ''
    if base: counts[(publisher(item['nome']), norm(base))] = counts.get((publisher(item['nome']), norm(base)),0)+1
    records.append((item,base))
buckets = {'marvel':[], 'dc':[], 'outras':[]}
for item,base in records:
    p = publisher(item['nome'])
    name = named_saga(item['nome']) or (base if base and counts.get((p,norm(base)),0)>1 else '')
    label = {'marvel':'Marvel','dc':'DC','outras':'Outras editoras'}[p]
    buckets[p].append({**item,'editora':label,'saga':name})
destination.mkdir(parents=True,exist_ok=True)
for key,values in buckets.items():
    values.sort(key=lambda x:norm(x['nome']))
    (destination/f'{key}.json').write_text(json.dumps(values,ensure_ascii=False,separators=(',',':')),encoding='utf8')
for old in ('catalogo.jsonl','catalogo.json'):
    (destination/old).unlink(missing_ok=True)
print(f'Prateleiras recriadas sem duplicatas: {len(unique)} títulos.')
PY
