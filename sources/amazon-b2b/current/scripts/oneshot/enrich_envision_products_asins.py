"""Finite, checkpointed Products-only ASIN enrichment using existing clients/helpers.

Stages: prepare (bundled Python), metadata (Python314), queue, run, status, export.
Only a terminal, fully verified export receives the Final filename.
"""
from __future__ import annotations
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time
import xml.etree.ElementTree as ET

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
ART=Path('C:/Users/PC/.codex/artifacts')
HERE=ART/'envision-products-asin-final-20261101'
INPUT=Path('C:/Users/PC/Downloads/Envision_FMS_Suppliers_Verified_ASINs_2026-11-01.xlsx')
FROZEN=HERE/'input-snapshot.xlsx'
EXPECTED='84a9891a9891db0b26d23979a571581e920e1df419ec35e957a1ed58ae9e9d9b'
OUTPUT=ROOT/'outputs/envision-products-asin-final-20261101/Envision_Products_ASIN_Final_2026-11-01.xlsx'
DB=HERE/'products-asins.sqlite'
OLD=ART/'envision-enrich-20261031/enrichment.sqlite'
MARKETS={'DE':3,'FR':4,'UK':2,'IT':8,'ES':9,'US':1}
STAGE='products-full'
EXTRA=['ASIN status','ASIN marketplace','ASIN evidence']
SOURCE_CONFIG=HERE/'barcode-input.json'
if SOURCE_CONFIG.exists():
    source_config=json.loads(SOURCE_CONFIG.read_text(encoding='utf-8'))
    assert source_config['previous_sha256']==EXPECTED and source_config['approved_cleanup']=='ENVISION-BARCODE-CLEANUP-20261101-14'
    INPUT=Path(source_config['input']);FROZEN=Path(source_config['frozen']);EXPECTED=source_config['sha256']


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod)
    return mod


r=load('envision_sparse',ART/'envision-asin-recheck-20261101/recheck.py')
a=load('envision_acquisition',ART/'envision-keepa-pss-20261031/acquire.py')
m,v,b,identity=r.m,r.v,r.b,r.identity
zipfile=r.zipfile
now=a.now
packed=a.packed
joint=load('envision_joint_capture',ROOT/'scripts/oneshot/envision_pss_capture.py')
joint.configure(globals())


def save(name,value):a.atomic(HERE/name,value)
def meta(c,key,value):a.meta(c,key,value);c.commit()
def get(c,key):
    row=c.execute('SELECT value FROM metadata WHERE key=?',(key,)).fetchone()
    return json.loads(row[0]) if row else None


def database(path=None):
    HERE.mkdir(parents=True,exist_ok=True)
    c=a.db(DB if path is None else path)
    c.executescript('''
      CREATE TABLE IF NOT EXISTS catalogue(pid INTEGER PRIMARY KEY,sku TEXT UNIQUE,rn INTEGER UNIQUE,
        row TEXT,state TEXT,asin TEXT,market TEXT,evidence TEXT);
      CREATE INDEX IF NOT EXISTS catalogue_state ON catalogue(state,pid);
      CREATE TABLE IF NOT EXISTS fresh_sources(sid INTEGER PRIMARY KEY,source TEXT,ref TEXT,stamp TEXT,row TEXT);
      CREATE TABLE IF NOT EXISTS fresh_keys(kind TEXT,k TEXT,sid INTEGER,PRIMARY KEY(kind,k,sid));
      CREATE TABLE IF NOT EXISTS request_results(rid INTEGER,pid INTEGER,state TEXT,reason TEXT,PRIMARY KEY(rid,pid));
      CREATE TABLE IF NOT EXISTS request_scope(rid INTEGER PRIMARY KEY,stage TEXT NOT NULL);
    ''')
    joint.schema(c)
    return c


def checksum_part(book,name):
    h=hashlib.sha256()
    with book.open(name) as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def prepare():
    assert b.sha(INPUT)==EXPECTED,'Input changed; inspect/rebase the current workbook first'
    c=database()
    if get(c,'prepared'):c.close();return
    if not FROZEN.exists():shutil.copy2(INPUT,FROZEN)
    assert b.sha(FROZEN)==EXPECTED
    # Only the private, unfinished snapshot is reset. Source files are read-only.
    c.executescript('DELETE FROM catalogue;DELETE FROM products;DELETE FROM identifiers;')
    count=existing=0
    with zipfile.ZipFile(FROZEN) as z:
        strings=v.shared_strings(z)
        for rn,attrs,cells in v.native_rows(z,'xl/worksheets/sheet1.xml'):
            if rn==1:continue
            row=[v.source_value(cells.get(j),strings) for j in range(16)]
            if m.blank(row[1]):continue
            sku=str(row[1]);known=m.asins(row[0]);state='existing' if known else 'invalid_existing_asin' if not m.blank(row[0]) else 'pending'
            c.execute('INSERT INTO catalogue VALUES(?,?,?,?,?,?,?,?)',
                      (rn,sku,rn,packed(row),state,row[0] if known else None,None,
                       'Existing ASIN retained; no new paid lookup' if known else None))
            codes=sorted(m.codes(row[2]));part=m.identity_part(row);brand=m.brand(row[5])
            c.execute('INSERT INTO products VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                      (rn,rn,str(row[4] or ''),brand,part,packed(codes),packed(sorted(known)),row[7],None,0,''))
            for code in codes:c.execute('INSERT OR IGNORE INTO identifiers VALUES(?,?,?)',('gtin',code,rn))
            if brand and part:c.execute('INSERT OR IGNORE INTO identifiers VALUES(?,?,?)',('brandpart',brand+'\x1f'+part,rn))
            count+=1;existing+=bool(known)
            if count%10000==0:c.commit();print(packed({'prepare_products':count}),flush=True)
        protected={x:checksum_part(z,x) for x in z.namelist() if x!='xl/worksheets/sheet1.xml'}
    assert count==260435 and existing==51860
    receipt={'input':str(INPUT),'sha256':EXPECTED,'Products':count,'existing_ASIN':existing,
             'missing_ASIN':count-existing,'protected_parts':protected,'prepared_at':now()}
    meta(c,'prepared',receipt);save('input-receipt.json',receipt);c.close()


def fresh_metadata():
    c=database();assert get(c,'prepared')
    if get(c,'metadata_complete'):c.close();return
    wanted=set()
    for t in c.execute("SELECT row FROM catalogue WHERE state='pending'"):
        wanted.update(identity.keys(json.loads(t[0]),True))
    sys.path.insert(0,str(ROOT/'scripts/warehouse'))
    import _db
    census=[]
    queries=[
      ('FMS product metadata','SELECT id,asin,ean,mpn,title,brand,category FROM public.fms_products WHERE asin IS NOT NULL AND trim(asin)<>\'\'',False),
      ('FMS master metadata','SELECT id,asin,ean,mpn,title,brand,category,updated_at FROM public.fms_master_products WHERE asin IS NOT NULL AND trim(asin)<>\'\'',True),
      ('Keepa stored metadata','SELECT asin,marketplace,title,brand,"partNumber",mpn,ean,upc,"categoryTree",fetched_at FROM public.keepa_static',True)]
    c.execute('DELETE FROM fresh_keys');c.execute('DELETE FROM fresh_sources');c.commit()
    try:
        with _db.connect('FMS_DATABASE_URL') as source:
            source.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            source.execute("SET LOCAL statement_timeout='900s'")
            for n,(name,query,dated) in enumerate(queries):
                scanned=indexed=0
                with source.cursor(name=f'products_asin_metadata_{n}') as cur:
                    cur.itersize=5000;cur.execute(query)
                    for x in cur:
                        scanned+=1
                        if name.startswith('Keepa'):
                            row=[x[0],None,';'.join(str(k) for k in (x[6],x[7]) if k),x[4] or x[5],x[2],x[3],None,None,None]
                            ref=f'{x[1]}:{x[0]}';stamp=str(x[9]) if x[9] else None
                        else:
                            row=[x[1],None,x[2],x[3],x[4],x[5],x[6],None,None]
                            ref=str(x[0]);stamp=str(x[7]) if dated and x[7] else None
                        keys=identity.keys(row)&wanted
                        if not m.asins(row[0]) or not keys:continue
                        sid=c.execute('INSERT INTO fresh_sources(source,ref,stamp,row) VALUES(?,?,?,?)',
                                      (name,ref,stamp,packed(row))).lastrowid
                        c.executemany('INSERT OR IGNORE INTO fresh_keys VALUES(?,?,?)',[(kind,k,sid) for kind,k in keys])
                        indexed+=1
                        if scanned%5000==0:c.commit()
                c.commit();census.append({'name':name,'scanned':scanned,'indexed':indexed,'read_only':True})
                print(packed(census[-1]),flush=True)
    except Exception as exc:
        save('metadata-error.json',{'error_type':type(exc).__name__,'secrets_omitted':True,'at':now()})
        raise RuntimeError('Metadata acquisition failed; credential-free error receipt saved') from None
    meta(c,'metadata_complete',census);save('metadata-census.json',census);c.close()


def candidates(row,old,c):
    found={}
    for kind,key in identity.keys(row,True):
        for x in old.execute('SELECT s.* FROM source_keys k JOIN sources s ON s.sid=k.sid WHERE k.kind=? AND k.k=?',(kind,key)):
            found['old:'+str(x['sid'])]={'id':'old:'+str(x['sid']),'source':x['source'],'ref':x['ref'],'stamp':x['stamp'],'row':json.loads(x['cells'])}
        for x in c.execute('SELECT s.* FROM fresh_keys k JOIN fresh_sources s ON s.sid=k.sid WHERE k.kind=? AND k.k=?',(kind,key)):
            values=json.loads(x['row'])
            # Cross-project SKU/title coincidence is not physical identity proof.
            # Keep raw SKU in the frozen source; require GTIN/ASIN or brand+MPN here.
            if x['source'].startswith('Supabase '):values[1]=None
            found['fresh:'+str(x['sid'])]={'id':'fresh:'+str(x['sid']),'source':x['source'],'ref':x['ref'],'stamp':x['stamp'],'row':values}
    return list(found.values())


def supabase_metadata():
    """Stream identity fields from the additional connector-discovered catalogues."""
    c=database();assert get(c,'queue_complete')
    if get(c,'supabase_sources_complete'):c.close();return
    wanted=set()
    for target in c.execute("SELECT row FROM catalogue WHERE state<>'existing'"):
        wanted.update(identity.keys(json.loads(target[0]),True))
    sys.path.insert(0,str(ROOT/'scripts/warehouse'));import _db
    groups=[('FMS_DATABASE_URL','pspnuohejsbcavdtardv',[
      ('ledger', '''SELECT asin,asin,sku,concat_ws(';',ean,upc,keepa_ean,keepa_upc),
        coalesce(nullif(keepa_part_number,''),nullif(keepa_mpn,'')),title,brand,category,
        coalesce(keepa_fetched_at::text,loaded_at::text)
        FROM public."Unique ASIN Ledger (media360)" WHERE trim(coalesce(asin,''))<>'' '''),
      ('product_keys', '''SELECT k.id::text,k.asin,k.sku,concat_ws(';',k.ean,k.upc,k.gtin,k.barcode),
        coalesce(nullif(k.mpn,''),m.mpn),coalesce(nullif(k.title,''),m.title),m.brand,m.category,k.updated_at::text
        FROM public.product_keys k LEFT JOIN public.fms_master_products m ON m.id=k.master_product_id
        WHERE trim(coalesce(k.asin,''))<>'' ''')]),
      ('CRM_ADMIN_DATABASE_URL','xatuihgeerszhybqlzyn',[
      ('inventory.master_product', '''SELECT id::text,asin,NULL::text,concat_ws(';',barcode,barcodes_alt::text),
        mpn,title,brand,category,last_seen_at::text FROM inventory.master_product WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.keepa_market_snapshot', '''SELECT keepa_market_snapshot_id::text,asin,payload->>'SKU',
        concat_ws(';',ean,payload->>'Product Codes: EAN',payload->>'Product Codes: UPC',payload->>'Product Codes: GTIN'),
        coalesce(nullif(payload->>'Product Codes: PartNumber',''),nullif(payload->>'partNumber','')),
        product_title,brand,NULL::text,imported_at::text FROM app.keepa_market_snapshot WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.keepa_b2b_product_detail', '''SELECT keepa_b2b_product_detail_id::text,asin,NULL::text,concat_ws(';',ean,upc),
        coalesce(nullif(payload->>'Product Codes: PartNumber',''),nullif(payload->>'partNumber','')),
        product_title,brand,NULL::text,imported_at::text FROM app.keepa_b2b_product_detail WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.daily_upload_intake', '''SELECT daily_upload_intake_id::text,asin,sku,concat_ws(';',ean,upc),
        coalesce(nullif(payload->>'MPN',''),nullif(payload->>'Part number',''),nullif(payload->>'mpn','')),
        product_title,brand,NULL::text,imported_at::text FROM app.daily_upload_intake WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.fms_staging_product', '''SELECT fms_staging_product_id::text,asin,source_product_key,concat_ws(';',ean,upc),
        coalesce(nullif(payload->>'MPN',''),nullif(payload->>'Part number',''),nullif(payload->>'mpn','')),
        product_title,coalesce(nullif(payload->>'Brand',''),payload->>'brand'),NULL::text,imported_at::text
        FROM app.fms_staging_product WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.supplier_cost_intake', '''SELECT supplier_cost_intake_id::text,asin,supplier_sku,concat_ws(';',ean,upc),
        coalesce(nullif(payload->>'MPN',''),nullif(payload->>'Part number',''),nullif(payload->>'mpn','')),
        coalesce(nullif(payload->>'Title',''),payload->>'title'),coalesce(nullif(payload->>'Brand',''),payload->>'brand'),NULL::text,
        imported_at::text FROM app.supplier_cost_intake WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.warehouse_stock_snapshot', '''SELECT warehouse_stock_snapshot_id::text,asin,sku,ean,NULL::text,NULL::text,NULL::text,NULL::text,
        imported_at::text FROM app.warehouse_stock_snapshot WHERE trim(coalesce(asin,''))<>'' '''),
      ('app.woo_price_recommendation', '''SELECT woo_price_recommendation_id::text,asin,sku,ean,NULL::text,NULL::text,NULL::text,NULL::text,
        imported_at::text FROM app.woo_price_recommendation WHERE trim(coalesce(asin,''))<>'' ''')])]
    census=[]
    try:
        for env,project,queries in groups:
            with _db.connect(env) as source:
                source.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                source.execute("SET LOCAL statement_timeout='120s'")
                for index,(table,query) in enumerate(queries):
                    name='Supabase '+project+'/'+table
                    c.execute('DELETE FROM fresh_keys WHERE sid IN (SELECT sid FROM fresh_sources WHERE source=?)',(name,))
                    c.execute('DELETE FROM fresh_sources WHERE source=?',(name,));c.commit()
                    scanned=indexed=0
                    with source.cursor(name=f'supabase_asin_{index}') as cur:
                        cur.itersize=2000;cur.execute(query)
                        for x in cur:
                            scanned+=1
                            row=[x[1],x[2],x[3],x[4],x[5],x[6],x[7],None,None]
                            keys=identity.keys(row,True)&wanted
                            if not m.asins(row[0]) or not keys:continue
                            sid=c.execute('INSERT INTO fresh_sources(source,ref,stamp,row) VALUES(?,?,?,?)',(name,str(x[0]),str(x[8]) if x[8] else None,packed(row))).lastrowid
                            c.executemany('INSERT OR IGNORE INTO fresh_keys VALUES(?,?,?)',[(kind,key,sid) for kind,key in keys]);indexed+=1
                            if scanned%5000==0:c.commit()
                    c.commit();item={'project':project,'table':table,'scanned':scanned,'indexed':indexed,'read_only':True}
                    census.append(item);print(packed(item),flush=True)
    except Exception as exc:
        save('supabase-error.json',{'type':type(exc).__name__,'secrets_omitted':True,'at':now()})
        raise RuntimeError('Supabase identity extraction failed; see credential-free receipt') from None
    meta(c,'supabase_sources_complete',census);save('supabase-source-census.json',census);c.close()


def recheck_supabase():
    c=database();assert get(c,'supabase_sources_complete')
    if get(c,'supabase_complete'):c.close();return
    old=r.connect(OLD);counts=Counter();changed=[];n=0
    for t in c.execute("SELECT * FROM catalogue WHERE state<>'existing' ORDER BY pid"):
        row=json.loads(t['row'])
        if not m.blank(row[0]):continue
        sources=candidates(row,old,c);matched=compatible(row,[x['row'] for x in sources])
        reasons=identity.identity_conflicts([x for x,p in matched])
        tokens=set().union(*(m.asins(x[0]) for x,p in matched)) if matched else set()
        state=t['state'];asin=t['asin'];evidence=t['evidence'];market=t['market']
        if reasons:state='identity_review';asin=None;market=None;evidence=packed({'reason':reasons,'source_refs':[x['id'] for x in sources]})
        elif t['state']=='verified_keepa':verify_match(c,t,row,old)
        elif tokens:
            state='verified_cache';asin=';'.join(sorted(tokens));market=None
            refs=[{k:x[k] for k in ('id','source','ref','stamp')} for x in sources if m.asins(x['row'][0]) and any(x['row']==z for z,p in matched)]
            evidence=packed({'sources':refs})
        if (state,asin,evidence)!=(t['state'],t['asin'],t['evidence']):
            c.execute('UPDATE catalogue SET state=?,asin=?,market=?,evidence=? WHERE pid=?',(state,asin,market,evidence,t['pid']))
            changed.append({'sku':t['sku'],'row':t['rn'],'before_state':t['state'],'after_state':state,'before_asin':t['asin'],'after_asin':asin})
        counts[state]+=1;n+=1
        if n%5000==0:c.commit()
        if n%25000==0:print(packed({'supabase_products_checked':n,'states':dict(counts)}),flush=True)
    c.commit();old.close()
    report={'checked_originally_blank_Products':n,'states_after':dict(c.execute('SELECT state,count(*) FROM catalogue GROUP BY state')),
      'changed_products':len(changed),'remaining_paid_requests_never_expanded':True,'cap_unchanged':c.execute('SELECT cap FROM stages WHERE name=?',(STAGE,)).fetchone()[0],
      'spent_attempts_preserved':c.execute('SELECT count(*) FROM attempts').fetchone()[0],'checked_at':now()}
    meta(c,'supabase_complete',report);save('supabase-recheck.json',report);save('supabase-changes.json',changed);c.close();print(packed(report),flush=True)


def compatible(row,values):
    owners={m.brand(x[5]) for x in values if m.part(x[3])==m.part(row[3]) and m.brand(x[5])}
    matched=[(x,identity.compatible(row,x,owners)) for x in values]
    return [(x,p) for x,p in matched if p]


def search_term(row):
    part=m.identity_part(row)
    if not part or not m.brand(row[5]) or re.fullmatch(r'EC-P\d+',str(row[3] or '').upper()):return None
    if m.codes(row[3]) or re.fullmatch(r'B0[A-Z0-9]{8}',str(row[3]).strip().upper()):return None
    term=str(row[5]).strip()+' '+str(row[3]).strip()
    return term if len(term)<=1000 else None


def market_order(sku):
    names=list(MARKETS);turn=int(hashlib.sha256(sku.encode()).hexdigest()[:8],16)%len(names)
    return names[turn:]+names[:turn]


def validate_scope(c):
    assert not c.execute('SELECT 1 FROM request_products x LEFT JOIN catalogue t ON t.pid=x.pid WHERE t.pid IS NULL LIMIT 1').fetchone(),'Non-Products target in paid queue'
    assert not c.execute("SELECT 1 FROM catalogue t WHERE t.state='pending' AND NOT EXISTS(SELECT 1 FROM request_products x WHERE x.pid=t.pid) LIMIT 1").fetchone(),'Pending Products row has no discovery path'


def prune_covered(c):
    """Pin the bounded request side first; avoid a catalogue scan per request."""
    before=c.total_changes
    c.execute("UPDATE requests SET state='covered',reason='All bound Products already resolved or explicitly held' WHERE state='pending' AND NOT EXISTS(SELECT 1 FROM request_products x CROSS JOIN catalogue t WHERE x.rid=requests.rid AND t.pid=x.pid AND "+joint.eligible(c)+")")
    c.commit();return c.total_changes-before


def queue():
    c=database();assert get(c,'metadata_complete')
    if get(c,'queue_complete'):c.close();return
    old=r.connect(OLD);n=0
    for target in c.execute("SELECT * FROM catalogue WHERE state='pending' ORDER BY pid"):
        row=json.loads(target['row']);all_sources=candidates(row,old,c)
        matched=compatible(row,[x['row'] for x in all_sources])
        conflicts=identity.identity_conflicts([x for x,p in matched])
        tokens=set().union(*(m.asins(x[0]) for x,p in matched)) if matched else set()
        if conflicts:
            c.execute("UPDATE catalogue SET state='identity_review',evidence=? WHERE pid=?",
                      (packed({'reason':conflicts,'source_refs':[x['id'] for x in all_sources]}),target['pid']))
        elif tokens:
            refs=[{k:x[k] for k in ('id','source','ref','stamp')} for x in all_sources if m.asins(x['row'][0]) and any(x['row']==v for v,p in matched)]
            c.execute("UPDATE catalogue SET state='verified_cache',asin=?,evidence=? WHERE pid=?",
                      (';'.join(sorted(tokens)),packed({'sources':refs}),target['pid']))
        else:
            codes=sorted(m.codes(row[2]));term=search_term(row)
            for turn,market in enumerate(market_order(target['sku'])):
                for code in codes:a.enqueue(c,market,'ean',code,'asin_only',turn,target['pid'])
                if term:a.enqueue(c,market,'keyword',term,'asin_only',20+turn,target['pid'])
            if not codes and not term:
                c.execute("UPDATE catalogue SET state='insufficient_identifiers',evidence=? WHERE pid=?",
                          ('No checksum-valid GTIN or genuine brand/MPN available',target['pid']))
        n+=1
        if n%5000==0:c.commit()
        if n%25000==0:print(packed({'cache_products_checked':n}),flush=True)
    old.close()
    assert c.execute('SELECT count(*) FROM catalogue').fetchone()[0]==260435
    validate_scope(c)
    kinds=dict(c.execute('SELECT kind,count(*) FROM requests GROUP BY kind'))
    cap=sum(count*(2 if kind=='ean' else 10) for kind,count in kinds.items())
    c.execute('INSERT OR IGNORE INTO stages VALUES(?,?,?,NULL,?)',(STAGE,cap,now(),'ready'))
    meta(c,'queue_complete',True)
    census={'products':260435,'states':dict(c.execute('SELECT state,count(*) FROM catalogue GROUP BY state')),
      'deduplicated_requests':kinds,'immutable_maximum_tokens':cap,'live_refill_per_minute':15,
      'worst_case_days_at_current_rate':round(max(0,cap-900)/15/1440,2),
      'all_requests_products_only':True,'markets':list(MARKETS),'maximum_is_not_expected_usage':True}
    save('queue-census.json',census);c.commit();c.close();print(packed(census),flush=True)


def request_for(task):
    return joint.request(task)


def native_source(product):
    row=m.Engine.native_values(product)
    extra=product.get('gtinList') or []
    if not isinstance(extra,list) or any(type(x) not in (str,int) for x in extra):raise ValueError('Malformed native GTIN list')
    if extra:row[2]=';'.join([row[2],*[str(x) for x in extra]])
    return row


def settle(c,task,body,path):
    def all_results(state,reason):
        c.execute('INSERT OR REPLACE INTO request_results SELECT ?,t.pid,?,? FROM request_products x CROSS JOIN catalogue t WHERE t.pid=x.pid AND x.rid=? AND '+joint.eligible(c),
                  (task['rid'],state,reason,task['rid']))
        return state,reason
    products=body.get('products')
    if not isinstance(products,list):return all_results('provider_hold','Missing successful product array')
    if any(not isinstance(p,dict) or p.get('domainId')!=MARKETS[task['market']] for p in products):
        return all_results('identity_hold','Returned wrong marketplace or malformed product')
    if task['kind']=='asin' and (len(products)>1 or products and products[0].get('asin')!=task['value']):
        return all_results('identity_hold','Returned wrong ASIN for full hydration')
    if task['kind']=='ean' and len(products)>=2:return all_results('ambiguous','Barcode has multiple listings; no first-result acceptance')
    matched_any=ambiguous_any=False
    for t in c.execute('SELECT t.* FROM request_products x CROSS JOIN catalogue t WHERE t.pid=x.pid AND x.rid=? AND '+joint.eligible(c),(task['rid'],)):
        row=json.loads(t['row']);values=[]
        for product in products:
            if not m.asins(product.get('asin')):continue
            values.append(native_source(product))
        matched=compatible(row,values);reasons=identity.identity_conflicts([x for x,p in matched])
        found=set().union(*(m.asins(x[0]) for x,p in matched)) if matched else set()
        if reasons or len(found)>1:
            ambiguous_any=True
            c.execute('INSERT OR REPLACE INTO request_results VALUES(?,?,?,?)',(task['rid'],t['pid'],'ambiguous','Competing compatible identities'))
            continue
        if len(found)==1:
            proof={'request_id':task['rid'],'kind':task['kind'],'value':task['value'],'receipt':str(path),
                   'captured_at':now(),'market':task['market'],'match':sorted({p for x,p in matched})}
            if t['state']=='pending':
                c.execute("UPDATE catalogue SET state='verified_keepa',asin=?,market=?,evidence=? WHERE pid=?",
                          (next(iter(found)),task['market'],packed(proof),t['pid']))
            selected=next(product for product in products if product.get('asin')==next(iter(found)))
            joint.bind(c,t,selected,task,path,packed(proof));matched_any=True
            c.execute('INSERT OR REPLACE INTO request_results VALUES(?,?,?,NULL)',(task['rid'],t['pid'],'done'))
        else:
            c.execute('INSERT OR REPLACE INTO request_results VALUES(?,?,?,?)',
                      (task['rid'],t['pid'],'no_reliable_match' if products else 'not_found','No compatible physical-product identity' if products else 'No product'))
    return ('done',None) if matched_any else ('ambiguous','Competing compatible identities') if ambiguous_any else ('not_found','No product' if not products else 'No unique compatible physical-product identity')


def verify_match(c,target,native,old):
    """Reconstruct accepted identity from frozen source records or native receipt."""
    proof=json.loads(target['evidence'])
    if target['state']=='verified_cache':
        sources=candidates(native,old,c)
        matched=compatible(native,[x['row'] for x in sources])
        assert not identity.identity_conflicts([x for x,p in matched])
        tokens=set().union(*(m.asins(x[0]) for x,p in matched)) if matched else set()
        assert tokens and ';'.join(sorted(tokens))==target['asin']
        refs=[{k:x[k] for k in ('id','source','ref','stamp')} for x in sources if m.asins(x['row'][0]) and any(x['row']==z for z,p in matched)]
        assert set(proof)=={'sources'} and sorted(proof['sources'],key=lambda x:x['id'])==sorted(refs,key=lambda x:x['id'])
    elif target['state']=='verified_keepa':
        path=Path(proof['receipt']).resolve()
        trusted_roots={(HERE/'receipts').resolve(),joint.receipt_root().resolve()}
        assert any(path.is_relative_to(root) for root in trusted_roots)
        receipt=json.loads(gzip.decompress(path.read_bytes()))
        task=c.execute('SELECT * FROM requests WHERE rid=?',(proof['request_id'],)).fetchone()
        assert task and task['path']==str(path) and task['market']==proof['market']==target['market']
        assert c.execute('SELECT 1 FROM request_products WHERE rid=? AND pid=?',(task['rid'],target['pid'])).fetchone()
        assert receipt['request_id']==task['rid'] and receipt['market']==task['market']
        products=receipt['response']['products']
        assert isinstance(products,list) and all(x.get('domainId')==MARKETS[task['market']] for x in products)
        assert task['kind']!='ean' or len(products)<2
        values=[native_source(x) for x in products]
        matched=compatible(native,values)
        assert not identity.identity_conflicts([x for x,p in matched])
        tokens=set().union(*(m.asins(x[0]) for x,p in matched)) if matched else set()
        assert tokens=={target['asin']} and proof['match']==sorted({p for x,p in matched})


def finalize_rows(c):
    for t in c.execute("SELECT pid FROM catalogue WHERE state='pending'"):
        states=dict(c.execute('SELECT coalesce(z.state,r.state) outcome,count(*) FROM request_products x JOIN requests r ON r.rid=x.rid LEFT JOIN request_results z ON z.rid=x.rid AND z.pid=x.pid WHERE x.pid=? GROUP BY outcome',(t['pid'],)))
        if states.get('pending') or states.get('inflight'):continue
        state='ambiguous' if states.get('ambiguous') else 'provider_error' if any(k in states for k in ('unknown_spend','provider_hold','identity_hold')) else 'unverified_identity' if states.get('no_reliable_match') else 'not_found'
        c.execute('UPDATE catalogue SET state=?,evidence=? WHERE pid=?',(state,packed({'request_outcomes':states}),t['pid']))
    c.commit()


def progress(c=None,state=None):
    own=c is None;c=c or database()
    report={'updated_at':now(),'worker_state':state,'Products':c.execute('SELECT count(*) FROM catalogue').fetchone()[0],
      'states':dict(c.execute('SELECT state,count(*) FROM catalogue GROUP BY state')),
      'requests':dict(c.execute('SELECT state,count(*) FROM requests GROUP BY state')),
      'tokens_reserved_or_debited':c.execute('SELECT coalesce(sum(debit),0) FROM attempts').fetchone()[0],
      'observed_tokens':c.execute('SELECT coalesce(sum(observed),0) FROM attempts').fetchone()[0],
      'protected_tabs':['Quarantine','Title Backup'],'final_export':get(c,'export_verified')}
    report['full_Keepa']=joint.summary(c)
    save('progress.json',report)
    if own:c.close()
    return report


def run(max_calls=0,kind=None):
    assert kind is None or max_calls>0 and kind in {'ean','keyword','asin'},'Kind selection is restricted to bounded smoke tests'
    if not max_calls:
        approval=json.loads((HERE/'launch-review.json').read_text(encoding='utf-8'))
        assert approval['verdict']=='APPROVE' and approval['code_sha256']==b.sha(Path(__file__)),'Sustained-run review is missing or stale'
    import msvcrt
    lock=(HERE/'worker.lock').open('a+b');lock.seek(0)
    if not lock.read(1):lock.write(b'0');lock.flush()
    lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:lock.close();return 'another_worker_running'
    c=database();assert get(c,'queue_complete') and get(c,'supabase_complete'),'Supabase-first check must finish before further paid work';validate_scope(c)
    if get(c,'export_verified'):c.close();lock.close();return 'already_exported_QA_pending'
    if get(c,'blocked'):
        c.close();lock.close();return 'blocked_requires_review'
    interrupted=c.execute("SELECT count(*) FROM attempts WHERE state='inflight'").fetchone()[0]
    a.quarantine(c)
    if interrupted:
        meta(c,'blocked',{'state':'interrupted_unknown_spend','attempts':interrupted,'at':now()})
        progress(c,'blocked_interrupted_unknown_spend');c.close();lock.close();return 'blocked_requires_review'
    sys.path.insert(0,str(ROOT/'scripts/oneshot'));import keepa_system
    keepa_system._load_env();bridge=a.adapter_setup()
    sys.path.insert(0,str(ROOT/'scripts/intelligence_chain'));import keepa_api_history_probe as probe
    executor=probe.http_executor(probe.api_key())
    balance=a.token_status();save('allowance-current.json',{'captured_at':now(),**balance})
    count=0;state='running'
    try:
        while True:
            if (HERE/'STOP').exists():state='stopped_by_file';break
            # The full dataset/receipts live on E:. C: only needs metadata/log
            # headroom; retain the larger guard on actual data volumes.
            if shutil.disk_usage(HERE).free<1024**3 or any(shutil.disk_usage(folder).free<3*1024**3 for folder in {DB.parent,joint.receipt_root().parent}):state='disk_floor';break
            task=c.execute("SELECT * FROM requests WHERE state='pending' AND (? IS NULL OR kind=?) ORDER BY priority,rid LIMIT 1",(kind,kind)).fetchone()
            if not task:
                if kind:state='smoke_no_tasks';break
                finalize_rows(c)
                joint.finish_targets(c)
                assert not c.execute("SELECT 1 FROM catalogue WHERE state='pending' LIMIT 1").fetchone()
                assert not c.execute("SELECT 1 FROM pss_targets WHERE state='pending' LIMIT 1").fetchone()
                state='queue_complete';meta(c,'collection_complete',{'at':now()});break
            if not c.execute('SELECT 1 FROM request_products x CROSS JOIN catalogue t WHERE t.pid=x.pid AND x.rid=? AND '+joint.eligible(c)+' LIMIT 1',(task['rid'],)).fetchone():
                c.execute("UPDATE requests SET state='covered',reason='All bound Products already have a terminal outcome' WHERE rid=?",(task['rid'],));c.commit();continue
            reserve=28 if task['kind']=='ean' else 14 if task['kind']=='asin' else 10
            request=request_for(task) if task['kind'] in {'ean','asin'} else None
            if request:assert int(bridge.reserve_for_request(request)['reserved'])==reserve
            if balance.get('tokensLeft',0)<reserve+50:
                progress(c,'waiting_for_refill');time.sleep(min(60,max(5,balance.get('refillIn',30000)/1000+1)))
                balance=a.token_status();continue
            scope=c.execute('SELECT stage FROM request_scope WHERE rid=?',(task['rid'],)).fetchone()
            admitted_stage=scope['stage'] if scope else STAGE
            aid=a.admit(c,task['rid'],admitted_stage,reserve)
            if not aid:state='immutable_token_ceiling';break
            adapter=None
            try:
                if request:
                    adapter=bridge.build_adapter('keepa');result=bridge.run_request(request,adapter=adapter)
                    raw=[json.loads(x) for x in adapter.store.receipts.values()]
                    body=(raw[-1].get('response') or {}) if raw else {}
                    observed=result.totals.observed.get('tokens')
                else:
                    body=executor('search',{'domain':MARKETS[task['market']],'type':'product','term':task['value'],**joint.SEARCH_SHAPE})
                    raw=[];observed=body.get('tokensConsumed')
                if not isinstance(body,dict):raise ValueError('Malformed response')
                observed=float(observed) if observed is not None else None
                debit=max(reserve,observed or 0)
                folder=joint.receipt_root();folder.mkdir(parents=True,exist_ok=True);path=folder/f'attempt-{aid:09d}.json.gz'
                shape={**request.options.expansions,**{k:v for k,v in request.inputs.items() if k in ('stock','videos','aplus')}} if request else dict(joint.SEARCH_SHAPE)
                payload=packed({'request_id':task['rid'],'attempt_id':aid,'market':task['market'],
                  'kind':task['kind'],'value':task['value'],'captured_at':now(),'reserved':reserve,
                  'observed_tokens':observed,'shape':shape,'response':body,'adapter_receipts':raw}).encode()
                secret=probe.api_key()
                if secret.encode() in payload:raise ValueError('Secret redaction failure')
                tmp=path.with_suffix('.tmp');tmp.write_bytes(gzip.compress(payload));os.replace(tmp,path)
                joint.store_response(c,task,body,path,shape,now())
                settled,reason=settle(c,task,body,path)
                c.execute('UPDATE requests SET state=?,finished=?,debit=?,observed=?,path=?,reason=? WHERE rid=?',
                          (settled,now(),debit,observed,str(path),reason,task['rid']))
                c.execute('UPDATE attempts SET state=?,finished=?,debit=?,observed=?,path=? WHERE aid=?',
                          (settled,now(),debit,observed,str(path),aid));c.commit()
            except Exception as exc:
                c.execute("UPDATE requests SET state='unknown_spend',reason=?,finished=? WHERE rid=?",(type(exc).__name__,now(),task['rid']))
                c.execute("UPDATE attempts SET state='unknown_spend',finished=? WHERE aid=?",(now(),aid));c.commit()
                state='unknown_spend_requires_review';meta(c,'blocked',{'state':state,'request_id':task['rid'],'error_type':type(exc).__name__});break
            balance={k:body[k] for k in ('tokensLeft','refillRate','refillIn') if k in body}
            if 'tokensLeft' not in balance:balance=a.token_status()
            count+=1;progress(c,'running')
            print(packed({'request':task['rid'],'state':settled,'reserved':reserve,'observed':observed,'tokensLeft':balance.get('tokensLeft')}),flush=True)
            if debit>reserve or observed is None or settled=='provider_hold':
                state='provider_accounting_requires_review';meta(c,'blocked',{'state':state,'request_id':task['rid']});break
            if max_calls and count>=max_calls:state='smoke_complete';break
    finally:
        c.execute('UPDATE stages SET state=? WHERE name=? OR name IN (SELECT stage FROM request_scope)',(state,STAGE));c.commit();progress(c,state);c.close();lock.close()
    if state=='queue_complete':
        matrix=database()
        if joint.active(matrix):save('full-matrix-export.json',joint.export_matrix(matrix,DB.parent/'exports'))
        matrix.close()
        export()
    return state


def excel_patch(target):
    labels={'existing':'Existing ASIN retained','invalid_existing_asin':'Existing ASIN needs review',
      'verified_cache':'Verified saved-source match','verified_keepa':'Verified Keepa match',
      'identity_review':'Conflicting identities - review','insufficient_identifiers':'Insufficient identifiers',
      'ambiguous':'Ambiguous match - review','provider_error':'Provider error - review',
      'unverified_identity':'No reliable identity match','not_found':'No match found','pending':'Pending lookup'}
    evidence=target['evidence'] or ''
    if target['state']=='verified_cache':
        sources=json.loads(evidence)['sources']
        evidence='; '.join(f"{s['source']} ({s['ref']}; {s['stamp'] or 'source date unknown'})" for s in sources[:10])
        if len(sources)>10:evidence+='; additional sources retained in ASIN audit'
    elif target['state']=='verified_keepa':
        proof=json.loads(evidence)
        evidence=f"Keepa {proof['market']}; {'GTIN lookup' if proof['kind']=='ean' else 'brand/part search'}; checked {proof['captured_at']}; request {proof['request_id']}"
    elif target['state']=='identity_review':evidence='Saved sources disagree on physical-product identity; manual review required'
    elif target['state'] in {'ambiguous','provider_error','unverified_identity','not_found'}:
        outcomes=json.loads(evidence).get('request_outcomes',{})
        evidence='; '.join(f'{key}: {count}' for key,count in outcomes.items())
    values={16:labels[target['state']],17:target['market'],18:evidence[:30000]}
    if target['state'].startswith('verified_'):values[0]=target['asin']
    return values


def export():
    c=database();assert get(c,'collection_complete')
    assert not c.execute("SELECT 1 FROM catalogue WHERE state='pending' LIMIT 1").fetchone()
    assert (HERE/'edit-template.xlsx').exists(),'Bounded Artifact Tool template must be approved before export'
    assert b.sha(FROZEN)==EXPECTED and b.sha(INPUT)==EXPECTED,'Input changed during collection; rebase required'
    if get(c,'export_verified'):c.close();return
    assert not OUTPUT.exists();OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    partial=OUTPUT.with_suffix('.partial.xlsx');last_row=c.execute('SELECT max(rn) FROM catalogue').fetchone()[0]
    mapping={t['rn']:dict(t) for t in c.execute('SELECT * FROM catalogue')}
    patches=excel_patch
    with zipfile.ZipFile(FROZEN) as old,zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True) as new:
        for info in old.infolist():
            with old.open(info.filename) as src,new.open(info,'w',force_zip64=True) as dest:
                if info.filename!='xl/worksheets/sheet1.xml':shutil.copyfileobj(src,dest,1024*1024);continue
                for isrow,raw in r.segments(src):
                    if isrow:
                        rn=int(re.search(rb'\br="(\d+)"',raw)[1])
                        if rn==1:raw=m.apply_row_patch(raw,{16+j:x for j,x in enumerate(EXTRA)})
                        elif rn in mapping:raw=m.apply_row_patch(raw,patches(mapping[rn]))
                    else:
                        raw=re.sub(rb'(<dimension\b[^>]*\bref=")A1:[A-Z]+(\d+)(")',lambda x:x[1]+b'A1:S'+x[2]+x[3],raw)
                        raw=re.sub(rb'(<(?:autoFilter|sortState)\b[^>]*\bref=")[^"]+(")',lambda x:x[1]+f'A1:S{last_row}'.encode()+x[2],raw)
                        if b'</cols>' in raw:raw=raw.replace(b'</cols>',b'<col min="17" max="17" width="30" customWidth="1"/><col min="18" max="18" width="18" customWidth="1"/><col min="19" max="19" width="80" customWidth="1"/></cols>',1)
                    dest.write(raw)
    # Independent semantic parse of all changed rows and exact protected parts.
    counts=Counter();products=0;old_sources=r.connect(OLD)
    with zipfile.ZipFile(FROZEN) as old,zipfile.ZipFile(partial) as new:
        assert new.testzip() is None and set(old.namelist())==set(new.namelist())
        for name in old.namelist():
            if name!='xl/worksheets/sheet1.xml':assert checksum_part(old,name)==checksum_part(new,name),name
        strings=v.shared_strings(old)
        for left,right in itertools.zip_longest(v.native_rows(old,'xl/worksheets/sheet1.xml'),v.native_rows(new,'xl/worksheets/sheet1.xml')):
            assert left is not None and right is not None
            rn,attrs,before=left;nr,na,after=right;assert rn==nr and attrs==na
            target=mapping.get(rn);expected={16+j:x for j,x in enumerate(EXTRA)} if rn==1 else patches(target) if target else {}
            if target:
                original=[v.source_value(before.get(j),strings) for j in range(16)]
                assert original==json.loads(target['row']) and original[1]==target['sku']
                if 0 in expected:
                    assert m.blank(original[0]) and m.asins(expected[0])
                    verify_match(c,target,original,old_sources)
                products+=1;counts[target['state']]+=1
            for col in set(before)|set(after):
                if col in expected:
                    actual=v.source_value(after.get(col),strings);value=expected[col]
                    assert actual==value or m.blank(actual) and m.blank(value),(rn,col)
                else:assert (ET.tostring(before[col]) if col in before else None)==(ET.tostring(after[col]) if col in after else None),(rn,col)
        assert products==get(c,'prepared')['Products']
    old_sources.close()
    with (HERE/'ASIN-audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(['SKU','Products row','ASIN before','ASIN after','Outcome','Marketplace','Evidence'])
        for t in c.execute('SELECT * FROM catalogue ORDER BY rn'):
            original=json.loads(t['row']);writer.writerow([t['sku'],t['rn'],original[0],t['asin'],t['state'],t['market'],t['evidence']])
    partial.replace(OUTPUT);download=Path('C:/Users/PC/Downloads')/OUTPUT.name
    assert not download.exists();shutil.copy2(OUTPUT,download);assert b.sha(download)==b.sha(OUTPUT)
    receipt={'result':'PASS','QA_status':'INDEPENDENT_QA_PENDING','input':str(INPUT),'output':str(OUTPUT),'download':str(download),
      'sha256':b.sha(OUTPUT),'Products':products,'states':dict(counts),'Quarantine':'BYTE_IDENTICAL','Title Backup':'BYTE_IDENTICAL',
      'all_original_non_ASIN_cells_preserved':True,'existing_ASINs_preserved':True,'at':now()}
    save('verification.json',receipt);meta(c,'export_verified',receipt);c.close()


def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['prepare','metadata','queue','supabase','recheck-supabase','run','status','export'])
    p.add_argument('--max-calls',type=int,default=0);p.add_argument('--kind',choices=['ean','keyword','asin']);args=p.parse_args()
    assert args.max_calls>=0
    if args.stage=='run':print(run(args.max_calls,args.kind))
    elif args.stage=='status':print(packed(progress()))
    else:globals()[{'metadata':'fresh_metadata','supabase':'supabase_metadata','recheck-supabase':'recheck_supabase'}.get(args.stage,args.stage)]()


if __name__=='__main__':
    try:main()
    except Exception as exc:
        save('fatal-error.json',{'type':type(exc).__name__,'at':now(),'stage':sys.argv[1] if len(sys.argv)>1 else None,'secrets_omitted':True})
        print(packed({'error_type':type(exc).__name__,'details':'See credential-free stage receipts'}),flush=True)
        sys.exit(1)
