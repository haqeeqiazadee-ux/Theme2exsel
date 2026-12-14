"""Recover/enrich Envision's saved catalogue without changing existing values.

Run stages with bundled Python; ``sources`` needs Python with psycopg installed.
Source credentials use the existing warehouse helper and are never written here.
No paid APIs, database writes, source overwrite, fuzzy joins or price conversion.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
import gzip
import importlib.util
import itertools
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ART = Path('C:/Users/PC/.codex/artifacts')
DEFAULT = ART/'envision-enrich-20261031'
HEADERS = ['ASIN','SKU','EAN / GTIN','Part number','Title','Brand','Category','Price (GBP cost)','Supplier']
FIELDS = [0,1,2,5,6,7,8]
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
SOURCE_CONTRACT = '20261031-v2'
ROW_RE = re.compile(rb'<(?:\w+:)?row\b[^>]*?(?:/>|>.*?</(?:\w+:)?row>)',re.S)


def load(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod


b=load('envision_prior_native',ART/'envision-fms-merge-20261030/merge.py')


def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def packed(x): return json.dumps(x,ensure_ascii=False,separators=(',',':'),default=str)
def blank(x): return x is None or isinstance(x,str) and not x.strip()
def clean(x):
    if blank(x) or str(x).strip().casefold() in {'none','null','n/a','unknown','uncategorised','uncategorized','[]','{}','-'}: return None
    return str(x).strip()
def asins(x):
    if blank(x): return set()
    return set(asin_tokens(str(x)))
@lru_cache(maxsize=131072)
def asin_tokens(text):
    return tuple(sorted({v.upper() for v in re.findall(r'(?<![A-Za-z0-9])[A-Za-z0-9]{10}(?![A-Za-z0-9])',text) if set(v)!={'0'}}))
@lru_cache(maxsize=131072)
def code_tokens(text): return tuple(sorted(b.gtins(text)[0]))
def codes(x): return set() if blank(x) else set(code_tokens(str(x)))
@lru_cache(maxsize=131072)
def single_code(text):
    found,bad=b.gtins(text)
    return next(iter(found)) if not bad and len(found)==1 else None
@lru_cache(maxsize=131072)
def all_barcode_tokens(text):
    found,bad=b.gtins(text)
    return tuple(sorted(found)) if not bad else ()
def barcode_placeholder(value,ean):
    if blank(value):return False
    found=set(all_barcode_tokens(str(value)));known=codes(ean)
    return bool(found) and (found==known or len(found)==1 and found.issubset(known))
@lru_cache(maxsize=131072)
def part_token(text): return b.norm(clean(text))
def part(x): return '' if blank(x) else part_token(str(x))
@lru_cache(maxsize=32768)
def brand_token(text): return b.brand_key(clean(text))
def brand(x): return '' if blank(x) else brand_token(str(x))
def positive(x):
    try:
        n=Decimal(str(x))
        return float(n) if n.is_finite() and n>0 else None
    except Exception: return None


def sku_asin(row):
    value=str(row[1] or '').strip().upper()
    if not re.fullmatch(r'B0[A-Z0-9]{8}',value):return None
    actual=asins(row[0])
    return value if not actual or value in actual else None


def identity_part(row):
    value=part(row[3])
    # The original export falls back to SKU/EAN when manufacturer MPN is absent.
    # Those identifier placeholders must not contradict a real source MPN.
    if value and (value==sku_asin(row) or value in asins(row[0]) or barcode_placeholder(row[3],row[2])):return ''
    return value


def apply_row_patch(raw,replacements):
    """Insert missing cells in native column order and preserve untouched XML."""
    row=raw.decode('utf-8');rn=int(re.search(r'\br="(\d+)"',row)[1])
    prefix=re.search(r'<((?:\w+:)?)row\b',row)[1]
    existing={}
    for cell in re.finditer(r'<(?:\w+:)?c\b[^>]*?(?:/>|>.*?</(?:\w+:)?c>)',row,re.S):
        ref=re.search(r'\br="([A-Z]+)\d+"',cell.group())[1];index=0
        for ch in ref:index=index*26+ord(ch)-64
        assert index-1 not in existing
        existing[index-1]=(cell.start(),cell.end(),cell.group())
    edits=[]
    for col,value in replacements.items():
        old=existing.get(col);style=re.search(r'\bs="(\d+)"',old[2]) if old else None
        xml=b.cell_xml(col,rn,value,style[1] if style else '0',prefix)
        if not style:xml=xml.replace(' s="0"','',1)
        if old:edits.append((old[0],old[1],xml,col))
        else:
            following=[c for j,c in existing.items() if j>col]
            at=min(c[0] for c in following) if following else row.rfind('</')
            edits.append((at,at,xml,col))
    for start,end,xml,col in sorted(edits,key=lambda e:(e[0],e[1],e[3]),reverse=True):
        row=row[:start]+xml+row[end:]
    return row.encode('utf-8')


def sql_literal_tuples(lines):
    """Parse MySQL dump literals only; never execute SQL or evaluate expressions."""
    active=False;quoted=False;escaped=False;closed=False;values=[];chars=[]
    escapes={'0':'\0','n':'\n','r':'\r','t':'\t','b':'\b','Z':'\x1a'}
    def value():
        text=''.join(chars)
        if closed:return text
        text=text.strip()
        if text.upper()=='NULL':return None
        if re.fullmatch(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?',text):return text
        raise ValueError('Nonliteral SQL value rejected')
    for line in lines:
        i=0
        while i<len(line):
            ch=line[i];i+=1
            if not active:
                if ch=='(':active=True;values=[];chars=[];closed=False
                elif ch==';':return
                elif ch not in ', \t\r\n':raise ValueError('Unexpected text outside SQL tuple')
                continue
            if quoted:
                if escaped:chars.append(escapes.get(ch,ch));escaped=False
                elif ch=='\\':escaped=True
                elif ch=="'":
                    if i<len(line) and line[i]=="'":chars.append("'");i+=1
                    else:quoted=False;closed=True
                else:chars.append(ch)
                continue
            if ch=="'":
                assert not ''.join(chars).strip() and not closed
                chars=[];quoted=True
            elif ch in ',)':
                values.append(value());chars=[];closed=False
                if ch==')':active=False;yield values
            elif ch.isspace() and closed:continue
            else:
                assert not closed,'Unexpected content after SQL string'
                chars.append(ch)
    assert not active and not quoted and not escaped,'Incomplete literal tuple'


def local_master_rows(path):
    """Hard whitelist one product-metadata table in the mixed-table dump."""
    seen=False
    with Path(path).open('rb') as stream:
        for rawline in stream:
            if seen and rawline.startswith(b'INSERT INTO ') and not rawline.startswith(b'INSERT INTO `master_products`'):
                return  # mysqldump table blocks are contiguous; don't scan later private tables.
            if not rawline.startswith(b'INSERT INTO `master_products`'):continue
            seen=True
            line=rawline.decode('utf-8')
            header,found,body=line.partition('VALUES')
            assert found
            columns=re.findall(r'`([^`]+)`',header)[1:]
            required={'id','mpn','brand','title','ean','asin','category','updated_at'}
            assert required<=set(columns)
            # Each export INSERT ends with a line-terminating semicolon. Quoted
            # literal punctuation is handled by the parser, not SQL execution.
            def statement():
                yield body
                if body.rstrip().endswith(';'):return
                for nextbytes in stream:
                    nextline=nextbytes.decode('utf-8')
                    yield nextline
                    if nextline.rstrip().endswith(';'):return
            for values in sql_literal_tuples(statement()):
                assert len(values)==len(columns)
                row=dict(zip(columns,values))
                yield row


class Engine:
    def __init__(self,args):
        self.here=args.work_dir.resolve(); self.here.mkdir(parents=True,exist_ok=True)
        self.input=args.input.resolve(); self.output=args.output.resolve()
        self.frozen=self.here/'input-snapshot.xlsx'
        self.con=sqlite3.connect(self.here/'enrichment.sqlite',timeout=60)
        self.con.row_factory=sqlite3.Row
        self.con.execute('PRAGMA journal_mode=WAL')
        self.con.execute('PRAGMA synchronous=NORMAL')
        self.con.execute('PRAGMA cache_size=-196608')
        self.con.executescript('''
          CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
          CREATE TABLE IF NOT EXISTS targets(tid INTEGER PRIMARY KEY,sheet TEXT,rn INTEGER,cells TEXT,UNIQUE(sheet,rn));
          CREATE TABLE IF NOT EXISTS target_keys(kind TEXT,k TEXT,tid INTEGER,PRIMARY KEY(kind,k,tid));
          CREATE INDEX IF NOT EXISTS tk_tid ON target_keys(tid);
          CREATE TABLE IF NOT EXISTS sources(sid INTEGER PRIMARY KEY,source TEXT,ref TEXT,priority INTEGER,stamp TEXT,cells TEXT);
          CREATE TABLE IF NOT EXISTS source_keys(kind TEXT,k TEXT,sid INTEGER,PRIMARY KEY(kind,k,sid));
          CREATE INDEX IF NOT EXISTS sk_sid ON source_keys(sid);
          CREATE TABLE IF NOT EXISTS changes(tid INTEGER,col INTEGER,value TEXT,proof TEXT,PRIMARY KEY(tid,col));
          CREATE TABLE IF NOT EXISTS holds(tid INTEGER,reason TEXT,detail TEXT);
        ''')
    def save(self,name,obj): (self.here/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    def meta(self,key,value): self.con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(key,packed(value)))
    def get(self,key):
        row=self.con.execute('SELECT v FROM meta WHERE k=?',(key,)).fetchone()
        return json.loads(row[0]) if row else None
    def log(self,**x): print(packed(x),flush=True)
    def close(self): self.con.close()

    def keys(self,row,original=False):
        keys=set()
        if original and not blank(row[1]): keys.add(('sku',str(row[1]).strip().casefold()))
        keys.update(('asin',x) for x in asins(row[0]))
        if original and sku_asin(row):keys.add(('asin',sku_asin(row)))
        keys.update(('ean',x) for x in codes(row[2]))
        if part(row[3]): keys.add(('part',part(row[3])))
        return keys

    def snapshot(self):
        if self.get('snapshot'):
            assert b.sha(self.frozen)==self.get('snapshot')['sha256']
            return
        # A crashed partial ingest has no completed snapshot receipt. Reset only
        # our private staging rows, keeping source files untouched.
        self.con.execute('DELETE FROM target_keys');self.con.execute('DELETE FROM targets');self.con.commit()
        digest=b.sha(self.input)
        shutil.copy2(self.input,self.frozen)
        assert b.sha(self.frozen)==digest==b.sha(self.input)
        with zipfile.ZipFile(self.frozen) as z:
            workbook=ET.fromstring(z.read('xl/workbook.xml'))
            rels={r.get('Id'):r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
            sheets=[]
            for s in workbook.find('{'+NS+'}sheets'):
                target=rels[s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')]
                path=target.lstrip('/') if target.startswith('/') else 'xl/'+target
                sheets.append({'name':s.get('name'),'part':path})
        assert [s['name'] for s in sheets]==['Products','Quarantine','Title Backup']
        stats={}; tid=0
        for sheet in sheets[:2]:
            counts=Counter(); rows=[]; keys=[]; first=True
            for rn,sparse in b.sheet_rows(self.frozen,sheet['part']):
                vals=[b.decode_text(sparse.get(i)) if isinstance(sparse.get(i),str) else sparse.get(i)
                      for i in range(max(max(sparse,default=8)+1,9))]
                if first:
                    assert rn==1 and vals[:9]==HEADERS,(sheet['name'],vals)
                    sheet['headers']=vals; first=False; continue
                if not any(not blank(x) for x in vals): continue
                tid+=1; counts['rows']+=1
                for j in FIELDS: counts['missing:'+HEADERS[j]]+=blank(vals[j])
                rows.append((tid,sheet['name'],rn,packed(vals)))
                keys.extend((kind,k,tid) for kind,k in self.keys(vals,True))
                if len(rows)>=5000:
                    self.con.executemany('INSERT INTO targets VALUES(?,?,?,?)',rows)
                    self.con.executemany('INSERT INTO target_keys VALUES(?,?,?)',keys)
                    self.con.commit(); rows=[]; keys=[]
                if counts['rows']%100000==0:self.log(stage='snapshot',sheet=sheet['name'],rows=counts['rows'])
            self.con.executemany('INSERT INTO targets VALUES(?,?,?,?)',rows)
            self.con.executemany('INSERT INTO target_keys VALUES(?,?,?)',keys)
            stats[sheet['name']]=dict(counts); self.con.commit()
        receipt={'sha256':digest,'path':str(self.input),'sheets':sheets,'before':stats,'captured_at':now()}
        self.meta('snapshot',receipt);self.con.commit();self.save('input-receipt.json',receipt)
        self.save('source-before.json',{});self.save('brain-before.json',{})
        self.log(stage='snapshot_done',before=stats)

    @staticmethod
    def view_equivalent(older,newer):
        """Accept UI/session saves only when worksheet data and SST are exact."""
        allowed={'docProps/core.xml','xl/workbook.xml','xl/webextensions/taskpanes.xml'}
        with zipfile.ZipFile(older) as a,zipfile.ZipFile(newer) as c:
            assert set(a.namelist())==set(c.namelist()),'Workbook package structure changed'
            changed=[]
            for name in a.namelist():
                if a.getinfo(name).CRC==c.getinfo(name).CRC:continue
                changed.append(name)
                if name.startswith('xl/worksheets/') and name.endswith('.xml'):
                    old=a.read(name);new=c.read(name)
                    pattern=rb'<(?:\w+:)?sheetData\b[^>]*>.*?</(?:\w+:)?sheetData>'
                    x=re.search(pattern,old,re.S);y=re.search(pattern,new,re.S)
                    assert x is not None and y is not None and x.group()==y.group(),'Worksheet data changed; use a new snapshot'
                else:assert name in allowed,'Non-view workbook content changed'
            # Workbook metadata may have a new revision, but not different sheets.
            sheets=lambda z:[dict(x.attrib) for x in ET.fromstring(z.read('xl/workbook.xml')).find('{'+NS+'}sheets')]
            assert sheets(a)==sheets(c),'Sheet identities changed'
        return changed

    def refresh_views(self):
        snap=self.get('snapshot');assert snap and b.sha(self.frozen)==snap['sha256']
        digest=b.sha(self.input)
        if digest==snap['sha256']:return
        latest=self.here/'latest-view-snapshot.xlsx'
        shutil.copy2(self.input,latest)
        assert digest==b.sha(latest)==b.sha(self.input),'Input changed during capture; retry'
        changed=self.view_equivalent(self.frozen,latest)
        initial=self.here/'input-snapshot-initial.xlsx'
        if not initial.exists():shutil.copy2(self.frozen,initial)
        old_digest=snap['sha256'];latest.replace(self.frozen)
        snap['sha256']=digest;snap['metadata_refreshed_at']=now()
        snap.setdefault('metadata_only_saves',[]).append({'before':old_digest,'after':digest,'parts':changed})
        self.meta('snapshot',snap);self.con.commit();self.save('input-receipt.json',snap)
        self.log(stage='view_metadata_refreshed',data_unchanged=True,changed_parts=changed)

    def wanted(self):
        return {(r[0],r[1]) for r in self.con.execute('SELECT DISTINCT kind,k FROM target_keys')}

    def reset_source(self,name):
        self.flush_sources()
        self.con.execute('DELETE FROM source_keys WHERE sid IN (SELECT sid FROM sources WHERE source=?)',(name,))
        self.con.execute('DELETE FROM sources WHERE source=?',(name,))
        self.con.commit()

    def flush_sources(self):
        rows=getattr(self,'_source_rows',None)
        if rows:
            self.con.executemany('INSERT INTO sources VALUES(?,?,?,?,?,?)',rows)
            self.con.executemany('INSERT INTO source_keys VALUES(?,?,?)',sorted(self._source_keys))
            self.con.commit();self._source_rows=[];self._source_keys=[]

    def insert_source(self,row,source,ref,priority,stamp,wanted):
        row=list(row)
        assert len(row)==9
        row[0]=';'.join(sorted(asins(row[0]))) or None
        row[2]=';'.join(sorted(codes(row[2]))) or None
        for j in [3,4,5,6,8]: row[j]=clean(row[j])
        row[7]=positive(row[7])
        # Native feeds sometimes put the barcode in MPN; it is not a part identity.
        if barcode_placeholder(row[3],row[2]): row[3]=None
        keys=self.keys(row,source=='verified original')
        keys.intersection_update(wanted)
        if not keys:return False
        values=(source,ref,priority,stamp,packed(row))
        if hasattr(self,'_source_rows'):
            sid=self._source_sequence;self._source_sequence+=1
            self._source_rows.append((sid,*values))
            self._source_keys.extend((k,v,sid) for k,v in keys)
            if len(self._source_rows)>=5000:self.flush_sources()
        else:
            sid=self.con.execute('INSERT INTO sources(source,ref,priority,stamp,cells) VALUES(?,?,?,?,?)',values).lastrowid
            self.con.executemany('INSERT INTO source_keys VALUES(?,?,?)',[(k,v,sid) for k,v in keys])
        return True

    def sources(self):
        assert self.get('snapshot')
        wanted=self.wanted(); census=[]
        self._source_rows=[];self._source_keys=[]
        self._source_sequence=self.con.execute('SELECT coalesce(max(sid),0)+1 FROM sources').fetchone()[0]
        def native(name,path,iterrows,priority,stamp):
            key='source:'+name
            if self.get(key):
                assert self.get(key).get('contract')==SOURCE_CONTRACT,'Run repair-sources for pre-v2 staged sources'
                census.append(self.get(key));return
            self.reset_source(name)
            scanned=accepted=0
            for record in iterrows:
                ref,row=record[:2]
                source_stamp=record[2] if len(record)>2 else stamp
                scanned+=1; accepted+=self.insert_source(row,name,ref,priority,source_stamp,wanted)
                if scanned%10000==0:self.con.commit()
                if scanned%100000==0:self.log(stage='index',source=name,scanned=scanned,accepted=accepted)
            self.flush_sources()
            digest=b.sha(path) if path else None
            receipt={'name':name,'scanned':scanned,'indexed':accepted,'path':str(path) if path else None,'sha256':digest,'captured_at':now(),'contract':SOURCE_CONTRACT}
            self.meta(key,receipt);self.con.commit();census.append(receipt)
            self.log(stage='source_done',**receipt)
        original=ART/'envision-light-ids-20261031/products.jsonl'
        schema=json.loads((original.parent/'schema.json').read_text())
        assert b.sha(original)==schema['products_jsonl_sha256']
        def original_rows():
            with original.open(encoding='utf-8') as f:
                for n,line in enumerate(f,1):yield f'row:{n}',json.loads(line)['row']
        native('verified original',original,original_rows(),0,'2026-10-31 verified export; FMS cost 2026-10-29')

        # Explicit whitelisted queries only. No source/registry/config credential tables.
        sys.path.insert(0,str(ROOT/'scripts/warehouse'))
        import _db
        queries=[
          ('FMS master metadata',9,'SELECT id,asin,ean,mpn,title,brand,category,updated_at FROM public.fms_master_products',
           lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],None,None],r[7])),
          ('FMS product metadata',10,'SELECT id,asin,ean,mpn,title,brand,category FROM public.fms_products',
           lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],None,None],None)),
          ('FMS gated supplier offers',5,'''SELECT o.id,p.asin,p.ean,p.mpn,p.title,p.brand,p.category,
              o.price_gbp,o.vendor_name,o.last_updated FROM public.v_fms_sellable_offers o
              JOIN public.fms_products p ON p.id=o.product_id''',
           lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],r[7],r[8]],r[9])),
          ('FMS daily supplier metadata',15,'''SELECT product_id,asin,ean,mpn,title,brand,category,
              best_supplier,newest_offer_at,built_at FROM public.fms_daily_products''',
           lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],None,r[7]],r[8] or r[9])),
          ('Keepa stored metadata',20,'''SELECT asin,marketplace,title,brand,"partNumber",mpn,ean,upc,
              "categoryTree",fetched_at FROM public.keepa_static''',
           lambda r:([r[0],None,';'.join(str(x) for x in (r[6],r[7]) if x),r[4] or r[5],r[2],r[3],self.category(r[8]),None,None],r[9]))]
        recovered=(self.get('sku_asin_expansion') or {}).get('asins',[])
        if recovered:
            queries.extend([
              ('FMS SKU-ASIN product metadata',10,'''SELECT id,asin,ean,mpn,title,brand,category FROM public.fms_products
                  WHERE upper(trim(asin))=ANY(%s)''',
               lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],None,None],None)),
              ('FMS SKU-ASIN master metadata',9,'''SELECT id,asin,ean,mpn,title,brand,category,updated_at FROM public.fms_master_products
                  WHERE upper(trim(asin))=ANY(%s)''',
               lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],None,None],r[7])),
              ('FMS SKU-ASIN gated offers',5,'''SELECT o.id,p.asin,p.ean,p.mpn,p.title,p.brand,p.category,
                  o.price_gbp,o.vendor_name,o.last_updated FROM public.v_fms_sellable_offers o
                  JOIN public.fms_products p ON p.id=o.product_id WHERE upper(trim(p.asin))=ANY(%s)''',
               lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],r[7],r[8]],r[9])),
              ('FMS SKU-ASIN daily suppliers',15,'''SELECT product_id,asin,ean,mpn,title,brand,category,
                  best_supplier,newest_offer_at,built_at FROM public.fms_daily_products WHERE upper(trim(asin))=ANY(%s)''',
               lambda r:([r[1],None,r[2],r[3],r[4],r[5],r[6],None,r[7]],r[8] or r[9]))])
        try:
            with _db.connect('FMS_DATABASE_URL') as con:
                con.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                con.execute("SET LOCAL statement_timeout='900s'")
                for number,(name,priority,query,shape) in enumerate(queries):
                    if self.get('source:'+name):
                        assert self.get('source:'+name).get('contract')==SOURCE_CONTRACT,'Run repair-sources for pre-v2 staged sources'
                        census.append(self.get('source:'+name));continue
                    self.reset_source(name)
                    scanned=accepted=0; started=now()
                    with con.cursor(name=f'envision_read_{number}') as cur:
                        cur.itersize=5000;cur.execute(query,(recovered,) if name.startswith('FMS SKU-ASIN') else None)
                        for rec in cur:
                            row,stamp=shape(rec)
                            # Prefer English category labels, preserving market/source in proof.
                            rank=priority
                            ref=str(rec[0])
                            if name=='Keepa stored metadata':
                                market=str(rec[1]).upper();ref=market+':'+ref
                                rank+= {'UK':0,'GB':0,'US':1,'DE':2,'FR':3,'IT':4,'ES':5}.get(market,6)
                            scanned+=1;accepted+=self.insert_source(row,name,ref,rank,str(stamp) if stamp else None,wanted)
                            if scanned%5000==0:self.con.commit()
                            if scanned%100000==0:self.log(stage='live_index',source=name,scanned=scanned,indexed=accepted)
                    self.flush_sources()
                    receipt={'name':name,'scanned':scanned,'indexed':accepted,'captured_at':started,'read_only':True,'complete':True,'contract':SOURCE_CONTRACT}
                    self.meta('source:'+name,receipt);self.con.commit();census.append(receipt);self.log(stage='source_done',**receipt)
        except Exception as exc:
            self.save('database-error.json',{'error_type':type(exc).__name__,'at':now(),'credential_values_omitted':True})
            raise RuntimeError('Read-only source export failed; see credential-free database-error.json') from None

        qogita=Path('C:/Users/PC/Downloads/New folder/Qogita Feed Raw File.xlsx')
        def qogita_rows():
            for rn,cells in b.sheet_rows(qogita):
                if rn==1:continue
                x=[b.decode_text(cells.get(j)) if isinstance(cells.get(j),str) else cells.get(j) for j in range(10)]
                # Filename and OUR PRICE do not prove supplier or wholesale-cost
                # semantics. This export supplies identity metadata only.
                yield str(rn),[x[0],None,';'.join(str(v) for v in (x[1],x[2]) if v),x[3],x[5],x[4],None,None,None]
        native('Qogita saved feed',qogita,qogita_rows(),30,None)

        full=ROOT/'reports/roadmap/phase2/keepa_full_cache.sqlite'
        def native_keepa():
            c=sqlite3.connect(f'file:{full.as_posix()}?mode=ro',uri=True)
            try:
                for a,d,ts,raw in c.execute('SELECT asin,domain,ts,json FROM keepa_full'):
                    p=json.loads(raw)
                    if p.get('asin')!=a or p.get('domainId')!=d:continue
                    yield f'{d}:{a}',self.native_values(p),str(ts) if ts is not None else None
            finally:c.close()
        native('Keepa native cache',full,native_keepa(),28,None)
        rich=ROOT/'reports/roadmap/phase2/keepa_rich_cache.sqlite'
        def rich_keepa():
            c=sqlite3.connect(f'file:{rich.as_posix()}?mode=ro',uri=True)
            try:
                for a,country,title,bname,ean,upc,cat,stamp in c.execute('SELECT asin,country,title,brand,ean,upc,cat_tree,fetched_utc FROM keepa_rich'):
                    yield f'{country}:{a}',[a,None,';'.join(str(x) for x in (ean,upc) if x),None,title,bname,self.category(cat),None,None],stamp
            finally:c.close()
        native('Keepa rich cache',rich,rich_keepa(),27,None)
        acquisition=ART/'envision-keepa-pss-20261031/acquisition.sqlite'
        def acquired_keepa():
            c=sqlite3.connect(f'file:{acquisition.as_posix()}?mode=ro',uri=True,timeout=30)
            try:
                c.execute('BEGIN')
                accepted=list(c.execute('''SELECT DISTINCT p.native_path,p.market,p.asin
                    FROM profiles p JOIN bindings b ON b.market=p.market AND b.asin=p.asin
                    WHERE p.native_path LIKE '%.json.gz'
                    AND (b.proof LIKE 'validated GTIN%' OR b.proof IN ('exact brand+part','source ASIN + compatible brand/part'))
                    AND NOT EXISTS(SELECT 1 FROM identity_holds h WHERE h.pid=b.pid AND h.market=b.market)'''))
            finally:c.close()
            self.save('accepted-keepa-snapshot.json',{'captured_at':now(),'accepted_profiles':accepted})
            owners=defaultdict(set)
            for path,market,a in accepted:owners[path].add(a)
            for path,allowed in owners.items():
                payload=json.loads(gzip.decompress(Path(path).read_bytes()))
                for p in payload.get('response',{}).get('products',[]):
                    if p.get('asin') not in allowed:continue
                    stamp=p.get('lastUpdate')
                    stamp=datetime.fromtimestamp((stamp+21564000)*60,timezone.utc).isoformat() if isinstance(stamp,(int,float)) and stamp>=0 else None
                    yield str(path)+'#'+p['asin'],self.native_values(p),stamp
        native('Keepa accepted acquisition',None,acquired_keepa(),19,None)
        legacy=Path('E:/FMS/u859896545_fms.sql')
        def legacy_metadata():
            for x in local_master_rows(legacy):
                yield str(x['id']),[x['asin'],None,x['ean'],x['mpn'],x['title'],x['brand'],x['category'],None,None],x['updated_at']
        native('FMS archived master metadata',legacy,legacy_metadata(),11,None)
        self.meta('sources_complete',census);self.con.commit();self.save('source-census.json',census)

    def expand_sku_asins(self):
        """Expose the verified export's ASIN-style SKU convention to providers."""
        previous=self.get('sku_asin_expansion') or {}
        added=set(previous.get('asins',[]));count=previous.get('target_associations',0)
        for target in self.con.execute("SELECT * FROM targets WHERE tid IN (SELECT tid FROM target_keys WHERE kind='sku' AND k LIKE 'b0%')"):
            row=json.loads(target['cells']);value=sku_asin(row)
            if value and not self.con.execute("SELECT 1 FROM target_keys WHERE kind='asin' AND k=? AND tid=?",(value,target['tid'])).fetchone():
                self.con.execute('INSERT INTO target_keys VALUES(?,?,?)',('asin',value,target['tid']));added.add(value);count+=1
        self.con.commit()
        # Existing staged metadata may already contain these ASINs; index those
        # associations without changing any source values or source IDs.
        keys=[]
        for source in self.con.execute("SELECT sid,cells FROM sources WHERE json_extract(cells,'$[0]') IS NOT NULL"):
            keys.extend(('asin',a,source['sid']) for a in asins(json.loads(source['cells'])[0]) if a in added)
        self.con.executemany('INSERT OR IGNORE INTO source_keys VALUES(?,?,?)',keys);self.con.commit()
        # These sources are small and contain useful pure-ASIN metadata that was
        # not relevant before the missing ASIN column was recovered.
        for name in ['Keepa stored metadata','Keepa native cache','Keepa rich cache','Keepa accepted acquisition','Qogita saved feed','FMS archived master metadata']:
            self.reset_source(name);self.con.execute('DELETE FROM meta WHERE k=?',('source:'+name,))
        self.meta('sku_asin_expansion',{'target_associations':count,'asins':sorted(added),'at':now()})
        self.con.execute("DELETE FROM meta WHERE k IN ('sources_complete','enrich_complete')");self.con.commit()
        self.save('sku-asin-expansion.json',self.get('sku_asin_expansion'))
        self.log(stage='sku_asin_keys_expanded',target_associations=count,unique_asins=len(added))

    def repair_sources(self):
        """Migrate only independently checked semantics of the first staged run."""
        actions=[]
        known={'verified original','FMS master metadata','FMS product metadata',
               'FMS gated supplier offers','FMS daily supplier metadata','Keepa stored metadata'}
        for item in list(self.con.execute("SELECT k,v FROM meta WHERE k LIKE 'source:%'")):
            receipt=json.loads(item['v']);name=receipt['name']
            if receipt.get('contract')==SOURCE_CONTRACT:continue
            if name in {'Qogita saved feed','Keepa native cache'}:
                self.reset_source(name);self.con.execute('DELETE FROM meta WHERE k=?',(item['k'],))
                actions.append({'source':name,'action':'reindex: actual timestamps / identity-only cost semantics'})
                continue
            assert name in known,'Unrecognised old source contract; no silent migration'
            count=self.con.execute('SELECT count(*) FROM sources WHERE source=?',(name,)).fetchone()[0]
            assert count==receipt['indexed']
            if name=='FMS product metadata':
                assert not self.con.execute('SELECT 1 FROM sources WHERE source=? AND stamp IS NOT NULL LIMIT 1',(name,)).fetchone()
            if name=='verified original':assert b.sha(Path(receipt['path']))==receipt['sha256']
            else:assert receipt['read_only'] and receipt['complete']
            receipt['contract']=SOURCE_CONTRACT
            receipt['migration']='Source values unchanged; actual source stamps/unknown NULLs checked; captured_at remains separate'
            self.meta(item['k'],receipt);actions.append({'source':name,'action':'validated existing source contract','indexed':count})
        self.con.execute("DELETE FROM meta WHERE k='sources_complete'");self.con.commit()
        self.save('source-contract-migration.json',{'at':now(),'actions':actions})
        self.log(stage='source_contract_migrated',actions=actions)

    @staticmethod
    def native_values(product):
        eans=product.get('eanList') or [];upcs=product.get('upcList') or []
        if not isinstance(eans,list) or not isinstance(upcs,list):
            raise ValueError('Unsupported native product-code shape')
        return [product.get('asin'),None,';'.join(str(x) for x in eans+upcs if x is not None),
                product.get('partNumber'),product.get('title'),product.get('brand'),
                Engine.category(product.get('categoryTree')),None,None]

    @staticmethod
    def category(value):
        if isinstance(value,str):
            text=clean(value)
            if text is None:return None
            try: value=json.loads(text)
            except (ValueError,TypeError): return text if re.search(r'[A-Za-z\u00c0-\uffff]',text) else None
        if isinstance(value,list):
            names=[clean(v.get('name')) for v in value if isinstance(v,dict)]
            return ' > '.join(n for n in names if n) or None
        return None

    def compatible(self,row,src,part_brands):
        rp,sp=identity_part(row),identity_part(src);rb,sb=brand(row[5]),brand(src[5])
        rean,sean=codes(row[2]),codes(src[2]);ra,sa=asins(row[0]),asins(src[0])
        if sku_asin(row):ra.add(sku_asin(row))
        if rp and sp and rp!=sp:return None
        if rb and sb and rb!=sb:return None
        if rean and sean and not rean.intersection(sean):return None
        exactsku=not blank(row[1]) and not blank(src[1]) and str(row[1]).strip().casefold()==str(src[1]).strip().casefold()
        if exactsku and ((rp and sp and rp==sp) or rean.intersection(sean) or codes(row[3]).intersection(sean) or (not blank(row[4]) and b.norm(row[4])==b.norm(src[4]))):return 'verified SKU + compatible identity'
        if rean.intersection(sean):return 'validated GTIN + compatible identity'
        if ra.intersection(sa):return 'ASIN + compatible identity'
        if rp and sp and rp==sp:
            if rb and sb and rb==sb:return 'exact brand + MPN'
            if not rb and sb and part_brands=={sb}:return 'unique brand owner + exact MPN'
        return None

    def enrich(self):
        assert self.get('sources_complete')
        if self.get('enrich_complete'):return
        self.con.execute('DELETE FROM changes');self.con.execute('DELETE FROM holds');self.con.commit()
        stats=Counter(); before=defaultdict(Counter);after=defaultdict(Counter);samples=[]
        reserved_skus={r[0] for r in self.con.execute("SELECT DISTINCT k FROM target_keys WHERE kind='sku'")}
        sql='''SELECT DISTINCT s.* FROM target_keys t JOIN source_keys k ON k.kind=t.kind AND k.k=t.k
               JOIN sources s ON s.sid=k.sid WHERE t.tid=? ORDER BY s.priority,s.sid'''
        with (self.here/'enrichment-changes.csv').open('w',encoding='utf-8-sig',newline='') as audit:
            writer=csv.writer(audit);writer.writerow(['Sheet','Row','SKU','Field','Before','After','Match','Source IDs','Source names','Source dates','Supplier/cost relationship'])
            for n,target in enumerate(self.con.execute('SELECT * FROM targets ORDER BY tid'),1):
                row=json.loads(target['cells']); result=row.copy()
                candidates=[(dict(s),json.loads(s['cells'])) for s in self.con.execute(sql,(target['tid'],))]
                owner_brands={brand(v[5]) for s,v in candidates if part(v[3])==part(row[3]) and brand(v[5])}
                matched=[]
                for source,values in candidates:
                    proof=self.compatible(row,values,owner_brands)
                    if proof:matched.append((source,values,proof))
                reasons=self.identity_conflicts([v for s,v,p in matched])
                if reasons:
                    self.con.execute('INSERT INTO holds VALUES(?,?,?)',(target['tid'],'identity component conflict',packed(reasons)))
                    stats['held:identity component']+=1
                    matched=[]  # Preflight before ANY identifier or metadata fills.
                for j in FIELDS:
                    before[target['sheet']][HEADERS[j]]+=blank(row[j])
                    if not blank(row[j]): continue
                    available=[]
                    for s,v,p in matched:
                        value=v[j]
                        if j==0:value=';'.join(sorted(asins(value))) or None
                        elif j==2:value=';'.join(sorted(codes(value))) or None
                        elif j==7:value=positive(value)
                        elif j==1:
                            value=value if s['source']=='verified original' else None
                        else:value=clean(value)
                        if value is not None and not blank(value):available.append((s,value,p))
                    if not available: continue
                    priority=min(s['priority'] for s,v,p in available)
                    selected=[a for a in available if a[0]['priority']==priority]
                    pairing=''
                    if j in (0,2):
                        tokens=set()
                        for _,v,_ in selected:tokens.update(asins(v) if j==0 else codes(v))
                        value=';'.join(sorted(tokens))
                    elif j==7:
                        chosen=min(selected,key=lambda a:(a[1],a[0]['sid']));value=chosen[1];selected=[chosen]
                    elif j==8:
                        # Supplier metadata is not evidence for an unrelated existing cost.
                        matching=[]
                        cost=positive(row[7])
                        if cost is not None:
                            for s,v,p in matched:
                                if s['source'] in {'FMS gated supplier offers','FMS SKU-ASIN gated offers'} and clean(v[8]) and positive(v[7]) is not None and abs(float(v[7])-cost)<0.005:
                                    matching.append((s,clean(v[8]),p))
                        if matching:selected=matching;pairing='source offer GBP price matches existing cost'
                        else:pairing='supplier identity metadata; not asserted to quote the existing cost'
                        value='; '.join(sorted({v for _,v,_ in selected},key=str.casefold))
                    else:
                        distinct={b.norm(v):v for _,v,_ in selected}
                        if len(distinct)!=1:
                            self.con.execute('INSERT INTO holds VALUES(?,?,?)',(target['tid'],'conflicting '+HEADERS[j],packed([s['sid'] for s,v,p in selected])))
                            stats['held:'+HEADERS[j]]+=1;continue
                        value=next(iter(distinct.values()))
                    if j==1:
                        allocated=str(value).strip().casefold()
                        if allocated in reserved_skus:
                            stats['held:SKU collision']+=1;continue
                        reserved_skus.add(allocated)
                    if isinstance(value,str) and len(value)>32767:
                        stats['held:Excel text length']+=1;continue
                    proof={'sources':[s['sid'] for s,v,p in selected],'match':sorted({p for s,v,p in selected}),'pairing':pairing}
                    self.con.execute('INSERT INTO changes VALUES(?,?,?,?)',(target['tid'],j,packed(value),packed(proof)))
                    result[j]=value;stats['filled:'+HEADERS[j]]+=1
                    if j==0:stats['restored_ASIN' if priority==0 else 'new_source_ASIN']+=1
                    writer.writerow([target['sheet'],target['rn'],row[1],HEADERS[j],row[j],value,'; '.join(proof['match']),
                        ';'.join(str(s['sid']) for s,v,p in selected),'; '.join(sorted({s['source'] for s,v,p in selected})),
                        '; '.join(sorted({s['stamp'] or '' for s,v,p in selected})),pairing])
                for j in FIELDS:after[target['sheet']][HEADERS[j]]+=blank(result[j])
                if len(samples)<15 and result!=row:samples.append({'before':row[:9],'after':result[:9]})
                if n%5000==0:self.con.commit()
                if n%25000==0:self.log(stage='enrich',rows=n,filled=dict(stats))
        self.con.commit()
        receipt={'stats':dict(stats),'before':{k:dict(v) for k,v in before.items()},'after':{k:dict(v) for k,v in after.items()},'samples':samples,'completed_at':now()}
        self.meta('enrich_complete',receipt);self.con.commit();self.save('enrichment-report.json',receipt)
        self.log(stage='enrich_done',stats=dict(stats),after=receipt['after'])

    @staticmethod
    def identity_conflicts(values):
        reasons=[]
        if len({identity_part(v) for v in values if identity_part(v)})>1:reasons.append('conflicting MPN owners')
        if len({brand(v[5]) for v in values if brand(v[5])})>1:reasons.append('conflicting brand owners')
        eans=[codes(v[2]) for v in values if codes(v[2])]
        # Intersect every populated identifier set; alias bridges must not hide
        # disjoint supplier variants inside one candidate component.
        if eans and not set.intersection(*eans):reasons.append('no common validated GTIN across candidate component')
        return reasons

    def validate_fill(self,target,row,change):
        """Corroborate the stored change against its actual source values anew."""
        col=change['col'];value=json.loads(change['value']);proof=json.loads(change['proof'])
        if getattr(self,'_proof_tid',None)!=target['tid']:
            candidates=[(dict(s),json.loads(s['cells'])) for s in self.con.execute('''
                SELECT DISTINCT s.* FROM target_keys t JOIN source_keys k ON k.kind=t.kind AND k.k=t.k
                JOIN sources s ON s.sid=k.sid WHERE t.tid=?''',(target['tid'],))]
            owners={brand(v[5]) for s,v in candidates if part(v[3])==part(row[3]) and brand(v[5])}
            self._proof_matched={s['sid']:(s,v,self.compatible(row,v,owners)) for s,v in candidates if self.compatible(row,v,owners)}
            self._proof_tid=target['tid']
        matched=self._proof_matched
        assert not self.identity_conflicts([v for s,v,p in matched.values()])
        selected=[]
        for sid in proof['sources']:
            assert sid in matched,'Evidence source does not match frozen target identity'
            selected.append(matched[sid])
        assert selected and all(not blank(v[col]) for s,v,p in selected)
        if col==0:
            assert asins(value)==set().union(*(asins(v[col]) for s,v,p in selected))
        elif col==2:
            assert codes(value)==set().union(*(codes(v[col]) for s,v,p in selected))
        elif col==7:
            assert value==min(positive(v[col]) for s,v,p in selected)
            eligible=[(s['priority'],positive(v[col])) for s,v,p in matched.values() if positive(v[col]) is not None]
            priority=min(p for p,v in eligible)
            assert value==min(v for p,v in eligible if p==priority)
        elif col==8:
            assert value=='; '.join(sorted({clean(v[col]) for s,v,p in selected},key=str.casefold))
            if proof['pairing']=='source offer GBP price matches existing cost':
                assert all(s['source'] in {'FMS gated supplier offers','FMS SKU-ASIN gated offers'} and
                           positive(v[7]) is not None and abs(float(v[7])-float(row[7]))<0.005 for s,v,p in selected)
        else:
            assert len({b.norm(v[col]) for s,v,p in selected})==1
            assert value in [clean(v[col]) for s,v,p in selected]
            if col==1:
                assert all(s['source']=='verified original' for s,v,p in selected)
        return proof

    def samples(self):
        assert self.get('enrich_complete')
        packet={'headers':HEADERS,'sheets':[]}
        for sheet in ('Products','Quarantine'):
            targets=list(self.con.execute('''SELECT DISTINCT t.* FROM targets t JOIN changes c ON c.tid=t.tid
                WHERE t.sheet=? ORDER BY t.rn LIMIT 16''',(sheet,)))
            if not targets:targets=list(self.con.execute('SELECT * FROM targets WHERE sheet=? ORDER BY rn LIMIT 16',(sheet,)))
            before=[];after=[]
            for target in targets:
                row=json.loads(target['cells'])[:9];before.append(row.copy())
                for change in self.con.execute('SELECT col,value FROM changes WHERE tid=?',(target['tid'],)):
                    row[change['col']]=json.loads(change['value'])
                after.append(row)
            packet['sheets'].append({'name':sheet,'before':before,'after':after})
        self.save('edit-samples.json',packet)

    def build(self):
        assert self.get('enrich_complete')
        self.refresh_views()
        assert (self.here/'edit-template.xlsx').exists(),'Run artifact-tool template builder before native overlay'
        # The bulk overlay uses the same literal/numeric cell semantics authored
        # and exported in the bounded Artifact Tool edit template.
        with zipfile.ZipFile(self.here/'edit-template.xlsx') as template:
            header=next(b.sheet_rows(self.here/'edit-template.xlsx'))[1]
            assert [header.get(i) for i in range(9)]==HEADERS
            assert template.testzip() is None
        assert not self.output.exists(),'Use a new output path; do not overwrite workbooks'
        snapshot=self.get('snapshot');assert b.sha(self.frozen)==snapshot['sha256']
        sheets={s['part']:s for s in snapshot['sheets'][:2]}
        self.output.parent.mkdir(parents=True,exist_ok=True)
        partial=self.output.with_suffix('.partial.xlsx')
        # Stream rows, preserve original XML everywhere except authorised empty cells.
        with zipfile.ZipFile(self.frozen) as source,zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True) as dest:
            for info in source.infolist():
                if info.filename not in sheets:
                    with source.open(info.filename) as src,dest.open(info,'w',force_zip64=True) as out:shutil.copyfileobj(src,out,1024*1024)
                    continue
                sheet=sheets[info.filename]
                patches=iter(self.con.execute('''SELECT t.rn,c.col,c.value FROM changes c JOIN targets t ON t.tid=c.tid
                    WHERE t.sheet=? ORDER BY t.rn,c.col''',(sheet['name'],)))
                current=next(patches,None); changed=0
                with source.open(info.filename) as src,dest.open(info.filename,'w',force_zip64=True) as out:
                    buffer=b'';in_data=False
                    while True:
                        chunk=src.read(1024*1024)
                        if not chunk:break
                        buffer+=chunk
                        if not in_data:
                            m=re.search(rb'<(?:\w+:)?sheetData\b[^>]*>',buffer)
                            if not m:continue
                            out.write(buffer[:m.end()]);buffer=buffer[m.end():];in_data=True
                        while True:
                            m=ROW_RE.search(buffer)
                            if not m:break
                            raw=m.group();rn=int(re.search(rb'\br="(\d+)"',raw)[1])
                            out.write(buffer[:m.start()])
                            if current is not None and current['rn']==rn:
                                replacements={}
                                while current is not None and current['rn']==rn:
                                    replacements[current['col']]=json.loads(current['value']);current=next(patches,None)
                                raw=apply_row_patch(raw,replacements);changed+=len(replacements)
                            out.write(raw);buffer=buffer[m.end():]
                        if len(buffer)>16*1024*1024:raise RuntimeError('Unexpected oversized worksheet row')
                    out.write(buffer)
                assert current is None
                self.log(stage='overlay',sheet=sheet['name'],filled=changed)
        partial.replace(self.output)
        self.log(stage='saved',output=str(self.output),bytes=self.output.stat().st_size)

    def verify(self):
        snap=self.get('snapshot');report=self.get('enrich_complete')
        assert b.sha(self.frozen)==snap['sha256']
        current_hash=b.sha(self.input)
        later_view_saves=self.view_equivalent(self.frozen,self.input) if current_hash!=snap['sha256'] else []
        count=filled=0;after=defaultdict(Counter)
        new_skus=set()
        for sheet in snap['sheets'][:2]:
            targets=iter(self.con.execute('SELECT * FROM targets WHERE sheet=? ORDER BY rn',(sheet['name'],)))
            target=next(targets,None)
            for (rn,old),(on,new) in itertools.zip_longest(b.sheet_rows(self.frozen,sheet['part']),b.sheet_rows(self.output,sheet['part'])):
                assert rn==on
                expected=dict(old)
                if target is not None and target['rn']==rn:
                    original=json.loads(target['cells'])
                    for change in self.con.execute('SELECT * FROM changes WHERE tid=?',(target['tid'],)):
                        col=change['col'];assert col in FIELDS and blank(original[col])
                        value=json.loads(change['value']);proof=self.validate_fill(target,original,change)
                        if col==1:
                            key=str(value).strip().casefold();assert key not in new_skus;new_skus.add(key)
                            assert not self.con.execute("SELECT 1 FROM target_keys WHERE kind='sku' AND k=? LIMIT 1",(key,)).fetchone()
                        expected[col]=value;filled+=1
                        if col==0:assert asins(value) and value==';'.join(sorted(asins(value)))
                        if col==2:assert codes(value) and value==';'.join(sorted(codes(value)))
                        if col==7:assert isinstance(value,(int,float)) and value>0
                    for j in FIELDS:after[sheet['name']][HEADERS[j]]+=blank(expected.get(j))
                    count+=1;target=next(targets,None)
                    if count%25000==0:self.log(stage='verify_rows',rows=count,filled=filled)
                normalize=lambda d:{k:(b.decode_text(v) if isinstance(v,str) else v) for k,v in d.items() if not blank(v)}
                assert normalize(new)==normalize(expected),(sheet['name'],rn)
            assert target is None
        assert {k:dict(v) for k,v in after.items()}==report['after']
        with zipfile.ZipFile(self.frozen) as old,zipfile.ZipFile(self.output) as new:
            assert set(old.namelist())==set(new.namelist()) and new.testzip() is None
            modified={s['part'] for s in snap['sheets'][:2]}
            for name in old.namelist():
                if name not in modified:assert old.getinfo(name).CRC==new.getinfo(name).CRC and old.read(name)==new.read(name),name
            for sheet in snap['sheets'][:2]:
                # Every filled identifier must be literal text, never a formula or numeric cell.
                required={}
                for r in self.con.execute('''SELECT t.rn,c.col FROM changes c JOIN targets t ON t.tid=c.tid WHERE t.sheet=? AND c.col IN (0,1,2)''',(sheet['name'],)):
                    required[b.excel_col(r['col'])+str(r['rn'])]=True
                with new.open(sheet['part']) as stream:
                    cols=[]
                    for _,e in ET.iterparse(stream,events=('end',)):
                        if e.tag=='{'+NS+'}c':
                            ref=e.get('r');index=0
                            for ch in re.match(r'[A-Z]+',ref)[0]:index=index*26+ord(ch)-64
                            cols.append(index)
                            if ref in required:
                                assert e.get('t') in ('s','inlineStr') and e.find('{'+NS+'}f') is None
                                required.pop(ref)
                        if e.tag=='{'+NS+'}row':
                            assert cols==sorted(set(cols)),'Duplicate or unordered native cells'
                            cols=[]
                        e.clear()
                assert not required
        assert filled==self.con.execute('SELECT count(*) FROM changes').fetchone()[0]
        receipt={'result':'PASS','output':str(self.output),'input':str(self.input),'input_sha256':snap['sha256'],
                 'sha256':b.sha(self.output),'rows_verified':count,'filled_cells_verified':filled,
                 'preserved_sheets':[s['name'] for s in snap['sheets']],
                 'unrelated_zip_parts_byte_identical':True,'source_file_unchanged_by_script':True,
                 'current_input_sha256':current_hash,'later_metadata_only_saves':later_view_saves,
                 'current_input_data_unchanged':True,'enrichment':report['stats'],
                 'after':report['after'],'size_bytes':self.output.stat().st_size}
        download=Path('C:/Users/PC/Downloads')/self.output.name
        shutil.copy2(self.output,download);assert b.sha(download)==receipt['sha256'];receipt['download']=str(download)
        self.save('verification.json',receipt);self.log(**receipt)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['snapshot','sources','repair-sources','refresh-views','expand-sku-asins','enrich','samples','build','verify'])
    p.add_argument('--input',type=Path,default=Path('C:/Users/PC/Downloads/Envision_FMS_Light_With_IDs_2026-10-31.xlsx'))
    p.add_argument('--output',type=Path,default=ROOT/'outputs/envision-enrich-20261031/Envision_FMS_Enriched_2026-10-31.xlsx')
    p.add_argument('--work-dir',type=Path,default=DEFAULT)
    args=p.parse_args();engine=Engine(args)
    try:getattr(engine,args.stage.replace('-','_'))()
    finally:engine.close()


if __name__=='__main__':main()
