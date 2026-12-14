"""Full native/568-column capture for the existing Products queue, without scoring forks."""
from __future__ import annotations
import csv
import json
from pathlib import Path
import sys

PRODUCT_SHAPE={'history':1,'stats':90,'offers':20,'stock':1,'videos':1,'aplus':1}
SEARCH_SHAPE={'history':1,'stats':90,'rating':0}
STAGE='joint-full-20261101'
MODE='full_data'
META_COLUMNS=['Products SKU','Products row','Marketplace','Currency','Source measured at',
              'Captured at','Requested shape','Field coverage','Native receipt']


class ControllerNamespace:
    def __init__(self,namespace):object.__setattr__(self,'namespace',namespace)
    def __getattr__(self,key):return self.namespace[key]
    def __setattr__(self,key,value):self.namespace[key]=value


def configure(controller):
    global p,landing,exporter,headers,plan
    p=ControllerNamespace(controller)
    sys.path.insert(0,str(p.ROOT/'scripts/keepa'))
    import api_landing
    import export_keepa_store_to_product_finder
    landing=api_landing;exporter=export_keepa_store_to_product_finder
    headers=json.loads((p.ROOT/'tests/fixtures/keepa_canonical_568_headers.json').read_text(encoding='utf-8'))
    # The recorded export has duplicate labels; preserve its positional schema.
    assert len(headers)==568
    plan=exporter.projection_plan(headers)
    config=p.HERE/'joint-data.json'
    if config.exists():
        data=json.loads(config.read_text(encoding='utf-8'))
        assert data['task_id']=='ENVISION-PSS-JOINT-20261101-15'
        p.DB=Path(data['database'])


def schema(c):
    c.executescript('''
      CREATE TABLE IF NOT EXISTS pss_targets(pid INTEGER PRIMARY KEY,state TEXT,reason TEXT);
      CREATE INDEX IF NOT EXISTS pss_target_state ON pss_targets(state,pid);
      CREATE TABLE IF NOT EXISTS pss_profile_meta(market TEXT,asin TEXT,source TEXT,
        shape TEXT,full_requested INTEGER,has_rank INTEGER,coverage TEXT,flat TEXT,native_identity TEXT,
        PRIMARY KEY(market,asin,source));
      CREATE TABLE IF NOT EXISTS pss_request_purpose(rid INTEGER PRIMARY KEY,purpose TEXT);
      CREATE TABLE IF NOT EXISTS pss_profile_bindings(pid INTEGER,market TEXT,asin TEXT,source TEXT,proof TEXT,
        PRIMARY KEY(pid,market,asin,source));
      CREATE INDEX IF NOT EXISTS pss_bound_product ON pss_profile_bindings(pid,market,asin,source);
      CREATE INDEX IF NOT EXISTS binding_product ON bindings(pid,market,asin);
    ''')


def active(c):return bool(p.get(c,'joint_ready'))


def eligible(c,alias='t'):
    base=f"{alias}.state='pending'"
    return f"({base} OR EXISTS(SELECT 1 FROM pss_targets s WHERE s.pid={alias}.pid AND s.state='pending'))" if active(c) else base


def currency(market):return {'UK':'GBP','US':'USD','DE':'EUR','FR':'EUR','IT':'EUR','ES':'EUR'}[market]


def request(task):
    from decimal import Decimal
    sys.path.insert(0,str(p.ROOT/'scripts/oneshot'));import provider_adapter_bridge as bridge
    shape=dict(PRODUCT_SHAPE);kind=task['kind'];assert kind in {'ean','asin'}
    if kind=='ean':shape['code-limit']=2
    inputs={key:shape.pop(key) for key in ('stock','videos','aplus')}
    return bridge.build_request('keepa',scope='FIELD_SUBSET',fields=p.a.FIELDS,
      subject={kind:task['value'],'market':task['market'],'inputs':inputs},budget_cap=Decimal(28 if kind=='ean' else 14),
      options={'include_raw':True,'max_calls':1,'max_attempts':1,'timeout_seconds':150,'expansions':shape})


def native_flat(product,market,observed=None):
    """Reuse recorded projection; retain structured cells and explicit source units."""
    static=landing.project_api_static(product)
    groups,unmapped=landing.project_api_dynamic(product)
    values=exporter.project_values(product['asin'],static,groups,plan)
    values[headers.index('Locale')]=market
    if observed and 'image_count' in observed:
        values[headers.index('Image Count')]=observed['image_count']['value']
    # Recorded scalar wire units, never inferred from magnitude or currency.
    monetary={'Current','30 days avg.','90 days avg.','180 days avg.','365 days avg.','Lowest','Highest'}
    for i,(kind,group,key) in enumerate(plan):
        value=values[i]
        if isinstance(value,(int,float)) and not isinstance(value,bool) and value>=0:
            if kind=='dynamic' and group in {'amazon','new','buy_box','list_price'} and key in monetary:
                values[i]=value/100
            elif kind=='dynamic' and group=='reviews' and (key=='Rating' or key.startswith('Rating - ')):
                values[i]=value/10
            elif kind=='dynamic' and group=='general' and key=='Competitive Price Threshold':
                values[i]=value/100
    return values,unmapped


def save_product(c,product,market,path,shape,captured):
    if product.get('domainId')!=p.MARKETS[market] or not p.m.asins(product.get('asin')):return None
    source=str(path)
    if c.execute('SELECT 1 FROM pss_profile_meta WHERE market=? AND asin=? AND source=?',(market,product['asin'],source)).fetchone():return source
    observed=p.a.observations(product,stats_days=shape.get('stats'))
    if 'buy_box_is_fba' in observed:
        observed['buy_box_is_fba']['observed_at']=p.a.keepa_time((product.get('stats') or {}).get('lastBuyBoxUpdate'))
    # Preserve native bands; returnRate is NOT the scorer's fractional return rate.
    flat,unmapped=native_flat(product,market,observed)
    full=int(all(shape.get(k)==v for k,v in PRODUCT_SHAPE.items()))
    missing=[i for i,v in enumerate(flat) if v in (None,'',[],{})]
    structured=[i for i,v in enumerate(flat) if isinstance(v,(dict,list)) and v]
    known=set(landing.API_FIELD_TARGETS.values())|set(landing.STATS_FIELD_TARGETS.values())
    for index,group in landing.STATS_INDEX_GROUPS.items():
        prefix=landing.STATS_INDEX_KEY_PREFIX.get(index)
        for member,key in landing.STATS_MEASURE_KEYS:
            known.add((group,(prefix if key=='Current' else f'{prefix} - {key}') if prefix else key))
    unmapped_columns=[i for i in missing if plan[i][0]=='dynamic' and (plan[i][1],plan[i][2]) not in known]
    native_null=[i for i in missing if i not in unmapped_columns]
    coverage={'columns':568,'filled':568-len(missing),'missing_column_indices':missing,
      'structured_native_column_indices':structured,'unmapped_native_fields':unmapped,
      'unmapped_flat_column_indices':unmapped_columns,
      'provider_null_column_indices':native_null if full else [],
      'partial_request_unobserved_column_indices':native_null if not full else [],
      'missing_basis':'Distinct null/unmapped/partial-request lists; native values retained',
      'source_units':'Known price lanes converted from minor to major; ratings x10 converted to stars; structured native values retain original units',
      'native_returnRate_band':product.get('returnRate'),
      'source_dates':{k:p.a.keepa_time(product.get(k)) for k in ['lastUpdate','lastRatingUpdate','lastSoldUpdate']},
      'rank_category':product.get('salesRankReference'),
      'rank_last_change':p.a.keepa_time(product['csv'][3][-2]) if isinstance(product.get('csv'),list) and len(product['csv'])>3 and isinstance(product['csv'][3],list) and len(product['csv'][3])>=2 and len(product['csv'][3])%2==0 else None,
      'raw_history_retained':bool(product.get('csv') or product.get('salesRanks') or product.get('monthlySoldHistory'))}
    c.execute('INSERT OR IGNORE INTO profiles VALUES(?,?,?,?,?,?,?,?)',
      (market,product['asin'],source,p.a.keepa_time(product.get('lastUpdate')),captured,p.packed(observed),source,full))
    c.execute('INSERT OR IGNORE INTO pss_profile_meta VALUES(?,?,?,?,?,?,?,?,?)',
      (market,product['asin'],source,p.packed(shape),full,int('sales_rank_current' in observed),p.packed(coverage),p.packed(flat),p.packed(p.native_source(product))))
    return source


def store_response(c,task,body,path,shape,captured):
    if not active(c):return
    products=body.get('products')
    if not isinstance(products,list):return
    for product in products:
        if isinstance(product,dict):save_product(c,product,task['market'],path,shape,captured)


def hydrate(c,pid,market,asin):
    # Reuse an already requested full snapshot; never rebill missing provider fields.
    full=c.execute('SELECT source,has_rank,native_identity FROM pss_profile_meta WHERE market=? AND asin=? AND full_requested=1 ORDER BY has_rank DESC LIMIT 1',(market,asin)).fetchone()
    if full:
        row=json.loads(c.execute('SELECT row FROM catalogue WHERE pid=?',(pid,)).fetchone()[0])
        if not p.compatible(row,[json.loads(full['native_identity'])]):
            c.execute("UPDATE pss_targets SET state='identity_review',reason='Existing ASIN conflicts with native full profile' WHERE pid=?",(pid,));return None
        c.execute('INSERT OR IGNORE INTO bindings VALUES(?,?,?,?)',(pid,market,asin,'Compatible full profile reused'))
        c.execute('INSERT OR IGNORE INTO pss_profile_bindings VALUES(?,?,?,?,?)',(pid,market,asin,full['source'],'Compatible full profile reused'))
        if full['has_rank']:c.execute("UPDATE pss_targets SET state='captured',reason='Full requested profile with observed BSR' WHERE pid=?",(pid,))
        return None
    rid=p.a.enqueue(c,market,'asin',asin,MODE,-1,pid)
    c.execute("""UPDATE requests SET state='pending',reason=NULL WHERE rid=? AND state='covered'
      AND NOT EXISTS(SELECT 1 FROM attempts a WHERE a.rid=requests.rid)""",(rid,))
    c.execute('INSERT OR IGNORE INTO request_scope VALUES(?,?)',(rid,STAGE))
    c.execute('INSERT OR IGNORE INTO pss_request_purpose VALUES(?,?)',(rid,'hydrate'))
    return rid


def bind(c,target,product,task,path,proof):
    if not active(c):return
    profile=c.execute('SELECT full_requested,has_rank FROM pss_profile_meta WHERE market=? AND asin=? AND source=?',
      (task['market'],product['asin'],str(path))).fetchone()
    if not profile:return
    competing=c.execute('SELECT 1 FROM bindings WHERE pid=? AND market=? AND asin<>? LIMIT 1',
      (target['pid'],task['market'],product['asin'])).fetchone()
    if competing:
        c.execute('INSERT OR REPLACE INTO identity_holds VALUES(?,?,?)',(target['pid'],task['market'],'Competing compatible ASINs in same marketplace'))
        c.execute("UPDATE pss_targets SET state='identity_review',reason='Competing compatible same-market ASINs' WHERE pid=?",(target['pid'],));return
    c.execute('INSERT OR IGNORE INTO bindings VALUES(?,?,?,?)',(target['pid'],task['market'],product['asin'],proof))
    c.execute('INSERT OR IGNORE INTO pss_profile_bindings VALUES(?,?,?,?,?)',(target['pid'],task['market'],product['asin'],str(path),proof))
    if profile['full_requested'] and profile['has_rank']:
        c.execute("UPDATE pss_targets SET state='captured',reason='Full requested native profile with BSR; unavailable fields flagged' WHERE pid=?",(target['pid'],))
    elif not profile['full_requested']:hydrate(c,target['pid'],task['market'],product['asin'])


def finish_targets(c):
    if not active(c):return
    c.execute("""UPDATE pss_targets SET state='partial_or_unavailable',reason='All admitted country paths assessed; available native fields retained, no automatic repeat'
      WHERE state='pending' AND NOT EXISTS(SELECT 1 FROM request_products x JOIN requests r ON r.rid=x.rid WHERE x.pid=pss_targets.pid AND r.state IN ('pending','inflight'))""")
    c.commit()


def receipt_root():
    config=p.HERE/'joint-data.json'
    return Path(json.loads(config.read_text(encoding='utf-8'))['receipts']) if config.exists() else p.HERE/'receipts'


def summary(c):
    if not active(c):return None
    return {'columns':568,'Products_states':dict(c.execute('SELECT state,count(*) FROM pss_targets GROUP BY state')),
      'native_profiles':c.execute('SELECT count(*) FROM pss_profile_meta').fetchone()[0],
      'full_requested_profiles':c.execute('SELECT count(*) FROM pss_profile_meta WHERE full_requested=1').fetchone()[0],
      'database':str(p.DB),'receipts':str(receipt_root())}


def csv_cell(value):
    if isinstance(value,(dict,list)):return p.packed(value)
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
        try:float(value)
        except ValueError:return "'"+value
    return value


def export_matrix(c,folder):
    """Stream one selected snapshot per Products SKU; full native versions stay immutable."""
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    target=folder/'Envision_Products_Keepa_568_columns.csv';tmp=target.with_suffix('.partial.csv')
    count=matched=0
    with tmp.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(META_COLUMNS+headers)
        for t in c.execute('SELECT pid,sku,rn FROM catalogue ORDER BY rn'):
            profile=c.execute('''SELECT pm.*,pr.measured_at,pr.captured_at FROM pss_profile_bindings b
              JOIN pss_profile_meta pm ON pm.market=b.market AND pm.asin=b.asin AND pm.source=b.source
              JOIN profiles pr ON pr.market=pm.market AND pr.asin=pm.asin AND pr.source=pm.source
              WHERE b.pid=? AND NOT EXISTS(SELECT 1 FROM identity_holds h WHERE h.pid=b.pid AND h.market=b.market)
              ORDER BY pm.full_requested DESC,pm.has_rank DESC,pr.captured_at DESC,pm.market LIMIT 1''',(t['pid'],)).fetchone()
            if profile:
                meta=[t['sku'],t['rn'],profile['market'],currency(profile['market']),profile['measured_at'],profile['captured_at'],profile['shape'],profile['coverage'],profile['source']]
                values=json.loads(profile['flat']);matched+=1
            else:
                state=c.execute('SELECT state,reason FROM pss_targets WHERE pid=?',(t['pid'],)).fetchone()
                meta=[t['sku'],t['rn'],None,None,None,None,None,p.packed(dict(state)) if state else 'Not yet assessed',None];values=[None]*568
            assert len(values)==568;writer.writerow([csv_cell(v) for v in meta+values]);count+=1
    tmp.replace(target)
    report={'columns':568,'provenance_columns':len(META_COLUMNS),'Products_rows':count,'matched_profile_rows':matched,'path':str(target),'sha256':p.b.sha(target)}
    (folder/'matrix-verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report
