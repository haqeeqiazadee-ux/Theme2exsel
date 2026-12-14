"""Link preserved Envision GBP costs to dated, identity-compatible supplier quotes.

Reuses the existing Envision identity/native helpers and Qogita download client.
All production connections are read-only. No prices or source workbooks change.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import importlib.util
import itertools
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import zipfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
ART=Path('C:/Users/PC/.codex/artifacts')
PRIOR=ART/'envision-enrich-20261031'
HERE=ART/'envision-supplier-verification-20261031'
spec=importlib.util.spec_from_file_location('envision_enrichment',ROOT/'scripts/oneshot/enrich_envision_catalogue.py')
m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
b=m.b
# These existing methods are stateless; no second matching engine/database is created.
identity=object.__new__(m.Engine)
NS=m.NS
EXTRA=['Supplier verification','Supplier candidates','Supplier quote (GBP)',
       'Quote source / supplier','Quote date (UTC)','Quote reference','Verification details']


def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def dump(value):return json.dumps(value,ensure_ascii=False,separators=(',',':'),default=str)
def decimal(value):
    try:
        d=Decimal(str(value));return d if d.is_finite() and d>0 else None
    except (InvalidOperation,ValueError,TypeError):return None
def price_basis(cost,quote):
    c,q=decimal(cost),decimal(quote)
    if c is None or q is None:return None
    if c==q:return 'exact GBP amount'
    if c==c.quantize(Decimal('.01')) and q.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)==c:
        return 'GBP quote rounded half up to the existing penny price'
    return None
def safe_url(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname!='static.prod.qogita.com' or u.username or u.password or u.port not in (None,443):
        raise ValueError('Untrusted catalogue download destination')
    return url
def serial_date(stamp):
    if not stamp:return None
    dt=datetime.fromisoformat(str(stamp).replace('Z','+00:00'))
    if dt.tzinfo is None:raise ValueError('Quote timestamp timezone is unknown')
    return (dt.astimezone(timezone.utc)-datetime(1899,12,30,tzinfo=timezone.utc)).total_seconds()/86400

def current(q):return q['state'] in ('SELLABLE','CURRENT_CATALOGUE')
def selling_unit(value):
    n=decimal(value);return n is not None and n==n.to_integral_value()
def choose(row,quotes):
    """Pure decision rule; source-price associations, not original invoice attribution."""
    owners={m.brand(v[5]) for q,v in quotes if m.part(v[3])==m.part(row[3]) and m.brand(v[5])}
    matched=[]
    for q,v in quotes:
        proof=identity.compatible(row,v,owners)
        if proof:matched.append((q,v,proof))
    old=m.clean(row[8]);reasons=identity.identity_conflicts([v for q,v,p in matched])
    candidates=sorted({q['supplier'] for q,v,p in matched}|({old} if old else set()),key=str.casefold)
    candidate='; '.join(candidates) or None
    if reasons:
        return [None,'Unverified - identity conflict',old,None,None,None,None,'; '.join(reasons)],{'selected':[],'matched':[q['qid'] for q,v,p in matched],'identity_conflict':reasons}
    priced=[(q,v,p) for q,v,p in matched if decimal(q['gbp']) is not None]
    supports=[(q,v,p) for q,v,p in priced if q['unit_ok'] and q['stamp'] and price_basis(row[7],q['gbp'])]
    live=[t for t in supports if current(t[0])]
    selected=live or supports
    if selected:
        selected=sorted(selected,key=lambda t:(str(t[0]['stamp']),t[0]['qid']),reverse=True)
        best=selected[0][0]
        supplier='; '.join(sorted({q['supplier'] for q,v,p in selected},key=str.casefold))
        status='Verified current quote' if live else 'Verified historical quote'
        details='GBP price and product identity matched.'
        current_prices=[q for q,v,p in priced if q['unit_ok'] and current(q)]
        if not live and current_prices:
            latest=max(current_prices,key=lambda q:(str(q['stamp']),q['qid']))
            details=f"Historical price match; current source quote GBP {latest['gbp']}. Listed cost preserved."
        if len(selected)>1:details+=' Multiple matching offers; references retain their individual dates.'
        previous=old if old and old!=supplier else None
        refs='; '.join(sorted({q['source']+':'+q['ref'] for q,v,p in selected}))
        assert max(len(supplier),len(refs),len(previous or ''))<=32767,'Evidence exceeds Excel text limit'
        values=[supplier,status,previous,float(best['gbp']),best['source']+' / '+best['supplier'],serial_date(best['stamp']),refs,details]
        return values,{'selected':[q['qid'] for q,v,p in selected],'matched':[q['qid'] for q,v,p in matched],
                       'primary':best['qid'],'price_basis':{str(q['qid']):price_basis(row[7],q['gbp']) for q,v,p in selected}}
    if decimal(row[7]) is None:status='Unverified - no GBP cost'
    elif any(price_basis(row[7],q['gbp']) and not q['unit_ok'] for q,v,p in priced):status='Unverified - unit or pack basis'
    elif any(price_basis(row[7],q['gbp']) and not q['stamp'] for q,v,p in priced):status='Unverified - quote date unknown'
    elif priced:status='Unverified - price differs'
    elif matched:status='Unverified - no native GBP quote'
    else:status='Unverified - no matching quote'
    valid=[t for t in priced if t[0]['unit_ok'] and t[0]['stamp']]
    live=[t for t in valid if current(t[0])]
    available=live or valid
    best=min(available,key=lambda t:(abs(decimal(t[0]['gbp'])-(decimal(row[7]) or Decimal(0))),-t[0]['qid']))[0] if available else None
    details='Listed GBP cost preserved. Candidate supplier is not confirmed at this cost.'
    assert len(candidate or '')<=32767
    values=[None,status,candidate,float(best['gbp']) if best else None,
            best['source']+' / '+best['supplier'] if best else None,
            serial_date(best['stamp']) if best else None,best['source']+':'+best['ref'] if best else None,details]
    return values,{'selected':[],'matched':[q['qid'] for q,v,p in matched],'reference':best['qid'] if best else None}

def extend_styles(raw):
    """Append two number formats/XFs without changing any existing style index."""
    root=ET.fromstring(raw);xfs=root.find('{'+NS+'}cellXfs');old_count=len(xfs)
    existing=root.find('{'+NS+'}numFmts')
    ids=[int(x.get('numFmtId')) for x in root.iter() if x.get('numFmtId') is not None]
    first=max([163,*ids])+1
    prefix=re.search(rb'<((?:\w+:)?)styleSheet\b',raw)[1].decode()
    formats=f'<{prefix}numFmt numFmtId="{first}" formatCode="&quot;£&quot;#,##0.0000"/><{prefix}numFmt numFmtId="{first+1}" formatCode="yyyy-mm-dd hh:mm"/>'.encode('utf-8')
    if existing is None:
        at=re.search(rb'<(?:\w+:)?styleSheet\b[^>]*>',raw).end()
        raw=raw[:at]+f'<{prefix}numFmts count="2">'.encode()+formats+f'</{prefix}numFmts>'.encode()+raw[at:]
    else:
        pattern=rb'<(?:\w+:)?numFmts\b[^>]*?(?:/>|>.*?</(?:\w+:)?numFmts>)'
        old=re.search(pattern,raw,re.S).group();opening=re.match(rb'<[^>]*>',old).group()
        opening=re.sub(rb'count="\d+"',f'count="{len(existing)+2}"'.encode(),opening)
        if opening.endswith(b'/>'):new=opening[:-2]+b'>'+formats+f'</{prefix}numFmts>'.encode()
        else:new=opening+old[len(re.match(rb'<[^>]*>',old).group()):old.rfind(b'</')]+formats+f'</{prefix}numFmts>'.encode()
        raw=raw.replace(old,new,1)
    block=re.search(rb'<(?:\w+:)?cellXfs\b[^>]*>.*?</(?:\w+:)?cellXfs>',raw,re.S).group()
    opening=re.match(rb'<[^>]*>',block).group();new_open=re.sub(rb'count="\d+"',f'count="{old_count+2}"'.encode(),opening)
    extra=''.join(f'<{prefix}xf numFmtId="{i}" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>' for i in (first,first+1)).encode()
    new=new_open+block[len(opening):block.rfind(b'</')]+extra+f'</{prefix}cellXfs>'.encode()
    return raw.replace(block,new,1),{'currency':old_count,'date':old_count+1,'old_xfs':old_count,'numfmt_ids':[first,first+1]}

def metadata_prefix(raw,sheet):
    text=raw.decode('utf-8');start=sheet['extra_col'];end=start+len(EXTRA)
    def dimension(x):
        return x[1]+re.sub(r'([A-Z]+)(\d+)$',lambda y:b.excel_col(end-1)+y[2],x[2])+x[3]
    text=re.sub(r'(<(?:\w+:)?dimension\b[^>]*ref=")([^"]+)(")',dimension,text,count=1)
    widths=[36,50,20,49,24,65,78]
    newcols=''.join(f'<col min="{j+1}" max="{j+1}" width="{widths[j-start]}" customWidth="1"/>' for j in range(start,end))
    colblock=re.search(r'<cols\b[^>]*>.*?</cols>',text,re.S)
    if colblock:
        kept=[]
        for item in re.findall(r'<col\b[^>]*/>',colblock.group()):
            lo=int(re.search(r'\bmin="(\d+)"',item)[1]);hi=int(re.search(r'\bmax="(\d+)"',item)[1])
            if hi<start+1 or lo>end:kept.append(item);continue
            if lo<start+1:kept.append(re.sub(r'\bmax="\d+"',f'max="{start}"',item))
            if hi>end:kept.append(re.sub(r'\bmin="\d+"',f'min="{end+1}"',item))
        block='<cols>'+''.join(kept)+newcols+'</cols>';text=text[:colblock.start()]+block+text[colblock.end():]
    else:text+=f'<cols>{newcols}</cols>'
    return text.encode('utf-8')

def row_patch(raw,replacements,extra_col,styles):
    rn=int(re.search(rb'\br="(\d+)"',raw)[1]);out=m.apply_row_patch(raw,replacements)
    # Newly appended text inherits existing default font. Currency/date get typed styles.
    for offset,key in (() if rn==1 else ((2,'currency'),(4,'date'))):
        col=extra_col+offset
        if m.blank(replacements.get(col)):continue
        ref=b.excel_col(col)+str(rn)
        pattern=rb'<(?:\w+:)?c\b[^>]*\br="'+ref.encode()+rb'"[^>]*>'
        opening=re.search(pattern,out).group()
        styled=re.sub(rb'\bs="\d+"',f's="{styles[key]}"'.encode(),opening) if re.search(rb'\bs="',opening) else opening[:-1]+f' s="{styles[key]}">'.encode()
        out=out.replace(opening,styled,1)
    if replacements:
        out=re.sub(rb'\bspans="\d+:\d+"',f'spans="1:{extra_col+len(EXTRA)}"'.encode(),out,count=1)
    return out

def native_rows(z,part):
    """Independent XML parser for saved row/cell semantics; no shared-string reload."""
    with z.open(part) as f:
        root=None
        for event,e in ET.iterparse(f,events=('start','end')):
            if root is None:root=e
            if event=='end' and e.tag=='{'+NS+'}row':
                cells={}
                for cell in e:
                    if cell.tag!='{'+NS+'}c':continue
                    ref=cell.get('r');col=0
                    for ch in re.match('[A-Z]+',ref)[0]:col=col*26+ord(ch)-64
                    assert col-1 not in cells,'Duplicate saved cell'
                    cells[col-1]=cell
                assert list(cells)==sorted(cells),'Native cells out of order'
                yield int(e.get('r')),dict(e.attrib),cells
                e.clear();root.clear()

def literal(cell):
    if cell is None:return None
    assert cell.find('{'+NS+'}f') is None,'Unexpected new formula'
    if cell.get('t')=='inlineStr':return b.decode_text(''.join(x.text or '' for x in cell.iter('{'+NS+'}t')))
    assert cell.get('t') not in ('s','e','b','str'),'New cells must be literal text or numeric values'
    v=cell.find('{'+NS+'}v');return float(v.text) if v is not None and v.text else None

def shared_strings(z):
    strings=[]
    if 'xl/sharedStrings.xml' not in z.namelist():return strings
    with z.open('xl/sharedStrings.xml') as f:
        root=None
        for event,e in ET.iterparse(f,events=('start','end')):
            if root is None:root=e
            if event=='end' and e.tag=='{'+NS+'}si':
                strings.append(b.decode_text(''.join(t.text or '' for t in e.iter('{'+NS+'}t'))));e.clear();root.clear()
    return strings

def source_value(cell,strings):
    if cell is None:return None
    typ=cell.get('t');v=cell.find('{'+NS+'}v');text=v.text if v is not None else None
    if typ=='s':return strings[int(text)] if text is not None else ''
    if typ=='inlineStr':return b.decode_text(''.join(t.text or '' for t in cell.iter('{'+NS+'}t')))
    if typ=='b':return text=='1'
    if typ in (None,'n'):return b.number(text)
    return b.decode_text(text) if isinstance(text,str) else text

def check_decision(row,quotes,values,proof):
    """Independent proof checks use frozen-row identity/cost, never staged claims."""
    owners={m.brand(v[5]) for q,v in quotes if m.part(v[3])==m.part(row[3]) and m.brand(v[5])}
    matched=[(q,v) for q,v in quotes if identity.compatible(row,v,owners)]
    by_id={q['qid']:(q,v) for q,v in matched}
    assert set(proof['matched'])==set(by_id),'Compatible quote component was omitted or invented'
    conflicts=identity.identity_conflicts([v for q,v in matched])
    if conflicts:
        assert values==[None,'Unverified - identity conflict',m.clean(row[8]),None,None,None,None,'; '.join(conflicts)]
        assert not proof['selected'] and proof.get('identity_conflict')==conflicts
        return
    priced=[q for q,v in matched if decimal(q['gbp']) is not None]
    supported=[q for q in priced if q['unit_ok'] and q['stamp'] and price_basis(row[7],q['gbp'])]
    live=[q for q in supported if current(q)];eligible=live or supported
    assert set(proof['selected'])=={q['qid'] for q in eligible},'Selected supplier eligibility is incomplete or invalid'
    if eligible:
        status='Verified current quote' if live else 'Verified historical quote'
        supplier='; '.join(sorted({q['supplier'] for q in eligible},key=str.casefold))
        assert values[0]==supplier and values[1]==status
        assert values[2]==(m.clean(row[8]) if m.clean(row[8]) and m.clean(row[8])!=supplier else None)
        primary=by_id[proof['primary']][0];assert primary['qid'] in proof['selected']
        assert values[3]==float(primary['gbp']) and values[4]==primary['source']+' / '+primary['supplier']
        assert values[5]==serial_date(primary['stamp'])
        assert values[6]=='; '.join(sorted({q['source']+':'+q['ref'] for q in eligible}))
        assert proof['price_basis']=={str(q['qid']):price_basis(row[7],q['gbp']) for q in eligible}
        for q in eligible:assert q['supplier']==by_id[q['qid']][1][8]
    else:
        if decimal(row[7]) is None:status='Unverified - no GBP cost'
        elif any(price_basis(row[7],q['gbp']) and not q['unit_ok'] for q in priced):status='Unverified - unit or pack basis'
        elif any(price_basis(row[7],q['gbp']) and not q['stamp'] for q in priced):status='Unverified - quote date unknown'
        elif priced:status='Unverified - price differs'
        elif matched:status='Unverified - no native GBP quote'
        else:status='Unverified - no matching quote'
        assert values[0] is None and values[1]==status
        expected='; '.join(sorted({q['supplier'] for q,v in matched}|({m.clean(row[8])} if m.clean(row[8]) else set()),key=str.casefold)) or None
        assert values[2]==expected
        ref=proof.get('reference')
        if ref is None:assert values[3:7]==[None,None,None,None]
        else:
            q=by_id[ref][0];assert decimal(q['gbp']) is not None and q['unit_ok'] and q['stamp']
            assert values[3:7]==[float(q['gbp']),q['source']+' / '+q['supplier'],serial_date(q['stamp']),q['source']+':'+q['ref']]


class Verification:
    def __init__(self,args):
        self.here=args.work_dir.resolve();self.here.mkdir(parents=True,exist_ok=True)
        self.input=args.input.resolve();self.output=args.output.resolve();self.frozen=self.here/'input-snapshot.xlsx'
        self.con=sqlite3.connect(self.here/'supplier-verification.sqlite',timeout=60);self.con.row_factory=sqlite3.Row
        self.con.execute('PRAGMA journal_mode=WAL');self.con.execute('PRAGMA synchronous=NORMAL')
        self.con.execute('PRAGMA cache_size=-196608')
        self.con.executescript('''
          CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
          CREATE TABLE IF NOT EXISTS targets(tid INTEGER PRIMARY KEY,sheet TEXT,rn INTEGER,sku TEXT UNIQUE,cells TEXT,focus INTEGER,UNIQUE(sheet,rn));
          CREATE TABLE IF NOT EXISTS target_keys(kind TEXT,k TEXT,tid INTEGER,PRIMARY KEY(kind,k,tid));
          CREATE INDEX IF NOT EXISTS target_key_tid ON target_keys(tid);
          CREATE TABLE IF NOT EXISTS quotes(qid INTEGER PRIMARY KEY,source TEXT,ref TEXT,stamp TEXT,cells TEXT,gbp TEXT,supplier TEXT,state TEXT,unit_ok INTEGER,UNIQUE(source,ref));
          CREATE TABLE IF NOT EXISTS quote_keys(kind TEXT,k TEXT,qid INTEGER,PRIMARY KEY(kind,k,qid));
          CREATE INDEX IF NOT EXISTS quote_key_qid ON quote_keys(qid);
          CREATE TABLE IF NOT EXISTS decisions(tid INTEGER PRIMARY KEY,cells TEXT,proof TEXT);
        ''')
    def save(self,name,x):(self.here/name).write_text(json.dumps(x,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    def get(self,key):
        r=self.con.execute('SELECT v FROM meta WHERE k=?',(key,)).fetchone();return json.loads(r[0]) if r else None
    def set(self,key,value):self.con.execute('INSERT OR REPLACE INTO meta VALUES(?,?)',(key,dump(value)));self.con.commit()
    def log(self,**x):print(dump(x),flush=True)
    def close(self):self.con.close()
    def snapshot(self):
        if self.get('snapshot'):
            assert b.sha(self.frozen)==self.get('snapshot')['sha256'];return
        expected=json.loads((PRIOR/'verification.json').read_text(encoding='utf-8'))
        digest=b.sha(self.input)
        changes=[] if digest==expected['sha256'] else m.Engine.view_equivalent(Path(expected['output']),self.input)
        shutil.copy2(self.input,self.frozen);assert b.sha(self.frozen)==digest==b.sha(self.input)
        self.con.execute('DELETE FROM target_keys');self.con.execute('DELETE FROM targets');self.con.commit()
        old=sqlite3.connect(f'file:{PRIOR.as_posix()}/enrichment.sqlite?mode=ro&immutable=1',uri=True);old.row_factory=sqlite3.Row
        count=focus=0;batch=[];keys=[]
        for t in old.execute('SELECT * FROM targets ORDER BY tid'):
            row=json.loads(t['cells']);chosen=0
            for c in old.execute('SELECT col,value,proof FROM changes WHERE tid=?',(t['tid'],)):
                row[c['col']]=json.loads(c['value'])
                if c['col']==8 and json.loads(c['proof'])['pairing'].startswith('supplier identity'):chosen=1
            count+=1;focus+=chosen
            batch.append((t['tid'],t['sheet'],t['rn'],str(row[1]),dump(row),chosen))
            keys.extend((kind,key,t['tid']) for kind,key in identity.keys(row,True) if kind!='sku')
            if len(batch)>=5000:
                self.con.executemany('INSERT INTO targets VALUES(?,?,?,?,?,?)',batch)
                self.con.executemany('INSERT INTO target_keys VALUES(?,?,?)',sorted(keys));self.con.commit();batch=[];keys=[]
        if batch:
            self.con.executemany('INSERT INTO targets VALUES(?,?,?,?,?,?)',batch)
            self.con.executemany('INSERT INTO target_keys VALUES(?,?,?)',sorted(keys));self.con.commit()
        old.close();assert count==495081 and focus==154262
        snap={'path':str(self.input),'sha256':digest,'rows':count,'focus_rows':focus,'metadata_only_changes':changes,
              'captured_at':now(),'prior_verified_projection':True,'sheets':[
              {'name':'Products','part':'xl/worksheets/sheet1.xml','extra_col':9,'rows':260435},
              {'name':'Quarantine','part':'xl/worksheets/sheet2.xml','extra_col':11,'rows':234646}]}
        self.set('snapshot',snap);self.save('input-receipt.json',snap)
        self.save('source-before.json',{str(Path(__file__)): {'bytes_hex':''}});self.save('brain-before.json',{})
        self.log(stage='snapshot',rows=count,focus_rows=focus)

    def wanted(self):return {(r[0],r[1]) for r in self.con.execute('SELECT DISTINCT kind,k FROM target_keys')}
    def insert_quote(self,row,source,ref,stamp,gbp,supplier,state,unit_ok,wanted):
        row=list(row)
        row[0]=';'.join(sorted(m.asins(row[0]))) or None;row[2]=';'.join(sorted(m.codes(row[2]))) or None
        for j in (3,4,5,6):row[j]=m.clean(row[j])
        if m.barcode_placeholder(row[3],row[2]) or m.part(row[3]) in m.asins(row[0]):row[3]=None
        keys=identity.keys(row,False).intersection(wanted)
        if not keys:return 0
        supplier=m.clean(supplier)
        if not supplier:return 0
        value=decimal(gbp);value=str(value) if value is not None else None
        row[7]=float(value) if value else None;row[8]=supplier
        cur=self.con.execute('INSERT INTO quotes(source,ref,stamp,cells,gbp,supplier,state,unit_ok) VALUES(?,?,?,?,?,?,?,?)',
                             (source,str(ref),str(stamp) if stamp else None,dump(row),value,supplier,state,int(unit_ok)))
        self.con.executemany('INSERT INTO quote_keys VALUES(?,?,?)',[(k,v,cur.lastrowid) for k,v in sorted(keys)])
        return 1
    def sources(self):
        assert self.get('snapshot')
        wanted=self.wanted();census=self.get('source_census') or []
        sys.path.insert(0,str(ROOT/'scripts/warehouse'));import _db
        sys.path.insert(0,str(ROOT/'integrations/qogita'));import qogita_refresh as qr
        try:
            with _db.connect('FMS_DATABASE_URL') as db:
                db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');db.execute("SET LOCAL statement_timeout='900s'")
                events=db.execute("SELECT id,download_url,received_at FROM public.qogita_catalog_events WHERE verified=true AND event_type='catalog_download.completed' AND id IN (97,98,99) ORDER BY id DESC").fetchall()
                for event_id,url,stamp in events:
                    key='event:'+str(event_id)
                    if self.get(key):continue
                    path=self.here/f'qogita-event-{event_id}.csv'
                    try:
                        blob=qr.download_catalog_bytes(safe_url(url));path.write_bytes(blob)
                    except Exception as exc:
                        receipt={'source':f'Qogita catalogue event {event_id}','download':'unavailable','error_type':type(exc).__name__,'source_stamp':str(stamp)}
                        self.set(key,receipt);census.append(receipt);self.set('source_census',census);self.log(stage='catalogue_unavailable',event=event_id,error_type=type(exc).__name__);continue
                    receipt=self.catalogue(path,event_id,str(stamp),wanted)
                    self.set(key,receipt);census.append(receipt);self.set('source_census',census)
                name='FMS native offers'
                if not self.get('source:'+name):
                    scanned=accepted=0
                    self.con.execute('DELETE FROM quote_keys WHERE qid IN (SELECT qid FROM quotes WHERE source=?)',(name,))
                    self.con.execute('DELETE FROM quotes WHERE source=?',(name,));self.con.commit()
                    query='''SELECT o.id,p.asin,p.ean,p.mpn,p.title,p.brand,p.category,o.price_gbp,o.vendor_name,
                             o.last_updated,g.staleness_state FROM public.fms_vendor_offers o
                             JOIN public.fms_products p ON p.id=o.product_id
                             LEFT JOIN public.v_fms_offer_freshness g ON g.id=o.id'''
                    with db.cursor(name='envision_supplier_offer_read') as cur:
                        cur.itersize=5000;cur.execute(query)
                        for r in cur:
                            scanned+=1
                            # Native FMS GBP price is the quoted price per listed product/GTIN.
                            # Fabricated FMS MOQ is never used as a price multiplier/divisor.
                            unit_ok=True
                            accepted+=self.insert_quote([r[1],None,r[2],r[3],r[4],r[5],r[6],None,None],name,r[0],r[9],r[7],r[8],r[10] or 'UNKNOWN',unit_ok,wanted)
                            if scanned%5000==0:self.con.commit()
                            if scanned%100000==0:self.log(stage='offers',scanned=scanned,indexed=accepted)
                    self.con.commit();receipt={'source':name,'scanned':scanned,'indexed':accepted,'read_only':True,'captured_at':now(),'complete':True}
                    self.set('source:'+name,receipt);census.append(receipt);self.set('source_census',census)
        except Exception as exc:
            self.save('source-error.json',{'error_type':type(exc).__name__,'at':now(),'secrets_omitted':True})
            raise RuntimeError('Read-only provider acquisition failed; details intentionally redacted') from None
        # A clearly dated earlier provider export is historical evidence, never current availability.
        historical=ROOT/'data/qogita/catalog_20261013_160801.csv'
        if historical.exists() and not self.get('event:local13'):
            receipt=self.catalogue(historical,'local13','2026-10-13T16:08:01+00:00',wanted)
            self.set('event:local13',receipt);census.append(receipt);self.set('source_census',census)
        self.set('sources_complete',True);self.save('source-census.json',census)
        self.log(stage='sources_complete',groups=len(census),quotes=self.con.execute('SELECT count(*) FROM quotes').fetchone()[0])

    def catalogue(self,path,event_id,stamp,wanted):
        source=f'Qogita catalogue event {event_id}'
        self.con.execute('DELETE FROM quote_keys WHERE qid IN (SELECT qid FROM quotes WHERE source=?)',(source,))
        self.con.execute('DELETE FROM quotes WHERE source=?',(source,));self.con.commit()
        scanned=accepted=0;units=Counter()
        with Path(path).open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f)
            required={'GTIN','Brand','Name','Unit','£ Lowest Price inc. shipping'}
            assert required.issubset(reader.fieldnames or []),'Catalogue currency/unit contract differs'
            for rn,r in enumerate(reader,2):
                scanned+=1;units[r.get('Unit','')]+=1
                row=[None,None,r.get('GTIN'),r.get('GTIN'),r.get('Name'),r.get('Brand'),r.get('Category'),None,None]
                valid_unit=selling_unit(r.get('Unit'))
                stock=decimal(r.get('Lowest Priced Offer Inventory'))
                age=(datetime.now(timezone.utc)-datetime.fromisoformat(stamp)).total_seconds()
                state='CURRENT_CATALOGUE' if event_id==99 and stock is not None and 0<=age<=86400 else 'HISTORICAL_CATALOGUE'
                gbp=str(r.get('£ Lowest Price inc. shipping') or '').replace('£','').replace(',','').strip()
                ref=f"row:{rn}; selling_unit:{r.get('Unit','')}"
                accepted+=self.insert_quote(row,source,ref,stamp,gbp,'Qogita UK Ltd',state,valid_unit,wanted)
                if scanned%5000==0:self.con.commit()
        self.con.commit()
        receipt={'source':source,'path':str(path),'sha256':b.sha(path),'scanned':scanned,'indexed':accepted,'units':dict(units),'source_stamp':stamp,'complete':True,'currency':'GBP','price_basis':'Lowest Price inc. shipping per listed GTIN; Unit is minimum selling quantity, not a price divisor'}
        self.log(stage='catalogue_indexed',event=event_id,rows=scanned,indexed=accepted,units=dict(units));return receipt

    def repair_units(self):
        """Migrate only private pre-refinement flags; provider GBP amounts never change."""
        assert self.get('sources_complete') and not self.get('matching_complete')
        if self.get('unit_basis_complete'):return
        count=0
        for receipt in self.get('source_census'):
            if not receipt.get('path') or not receipt['source'].startswith('Qogita catalogue'):continue
            path=Path(receipt['path']);assert b.sha(path)==receipt['sha256']
            batch=[]
            with path.open(encoding='utf-8-sig',newline='') as f:
                for rn,r in enumerate(csv.DictReader(f),2):
                    ref=f"row:{rn}; selling_unit:{r.get('Unit','')}"
                    batch.append((int(selling_unit(r.get('Unit'))),ref,receipt['source'],str(rn),ref))
                    if len(batch)>=5000:
                        self.con.executemany('UPDATE quotes SET unit_ok=?,ref=? WHERE source=? AND ref IN (?,?)',batch)
                        self.con.commit();count+=len(batch);batch=[]
            if batch:self.con.executemany('UPDATE quotes SET unit_ok=?,ref=? WHERE source=? AND ref IN (?,?)',batch);count+=len(batch)
            self.con.commit()
        self.con.execute("UPDATE quotes SET unit_ok=1 WHERE source='FMS native offers'");self.con.commit()
        receipt={'result':'PASS','catalogue_rows_examined':count,'basis':'Quoted GBP per listed GTIN. Positive integer Unit is selling quantity; no price scaling.',
                 'references':['https://help.sellers.qogita.com/types-of-stock-updates','https://help.qogita.com/does-qogita-allow-returns'],'source_prices_and_dates_unchanged':True}
        self.set('unit_basis_complete',receipt);self.save('unit-basis.json',receipt);self.log(stage='unit_basis',rows=count)

    def match(self):
        assert self.get('sources_complete') and self.get('unit_basis_complete')
        if self.get('matching_complete'):return
        self.con.execute('DELETE FROM decisions');self.con.commit()
        totals=Counter();focus=Counter();before=Counter();after=Counter();changed=0
        query='''SELECT DISTINCT q.* FROM target_keys t JOIN quote_keys k ON k.kind=t.kind AND k.k=t.k
                 JOIN quotes q ON q.qid=k.qid WHERE t.tid=? ORDER BY q.qid'''
        with (self.here/'supplier-verification.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(['Sheet','Row','SKU','Requested subset','Preserved GBP cost','Previous supplier',
                'Verified supplier',*EXTRA,'Selected quote IDs','All compatible quote IDs'])
            for n,t in enumerate(self.con.execute('SELECT * FROM targets ORDER BY tid'),1):
                row=json.loads(t['cells'])
                quotes=[(dict(q),json.loads(q['cells'])) for q in self.con.execute(query,(t['tid'],))]
                values,proof=choose(row,quotes)
                self.con.execute('INSERT INTO decisions VALUES(?,?,?)',(t['tid'],dump(values),dump(proof)))
                totals[values[1]]+=1
                if t['focus']:focus[values[1]]+=1
                before['priced']+=decimal(row[7]) is not None;before['supplier_present']+=not m.blank(row[8])
                after['priced']+=decimal(row[7]) is not None;after['verified_supplier']+=not m.blank(values[0])
                changed+=values[0]!=row[8]
                writer.writerow([t['sheet'],t['rn'],row[1],t['focus'],row[7],row[8],*values,
                                 ';'.join(map(str,proof['selected'])),';'.join(map(str,proof['matched']))])
                if n%5000==0:self.con.commit()
                if n%25000==0:self.log(stage='match',rows=n,focused=dict(focus),totals=dict(totals))
        self.con.commit();result={'rows':n,'focus_rows':sum(focus.values()),'before':dict(before),'after':dict(after),
            'supplier_cells_changed':changed,'statuses':dict(totals),'focus_statuses':dict(focus),'completed_at':now()}
        assert result['rows']==495081 and result['focus_rows']==154262 and before['priced']==after['priced']==487190
        self.set('matching_complete',result);self.save('matching-report.json',result);self.log(stage='matched',**result)

    def samples(self):
        assert self.get('matching_complete')
        packet={'sheets':[],'extra':EXTRA}
        for s in self.get('snapshot')['sheets']:
            with zipfile.ZipFile(self.frozen) as z:
                with z.open(s['part']) as f:prefix=f.read(65536).split(b'<sheetData',1)[0]
            metadata=ET.fromstring(prefix+b'</worksheet>');widths=[8.43]*(s['extra_col']+7)
            cols=metadata.find('{'+NS+'}cols')
            if cols is not None:
                for col in cols:
                    for j in range(int(col.get('min'))-1,min(int(col.get('max')),s['extra_col'])):widths[j]=float(col.get('width','8.43'))
            widths[s['extra_col']:]=[36,50,20,49,24,65,78]
            selected=[]
            # Include distinct outcomes and both requested/outside-subset examples.
            for status, in self.con.execute('SELECT DISTINCT json_extract(d.cells,\'$[1]\') FROM decisions d JOIN targets t ON t.tid=d.tid WHERE t.sheet=?',(s['name'],)):
                r=self.con.execute('SELECT t.*,d.cells AS decided FROM targets t JOIN decisions d ON d.tid=t.tid WHERE t.sheet=? AND json_extract(d.cells,\'$[1]\')=? ORDER BY t.focus DESC,t.rn LIMIT 2',(s['name'],status)).fetchall()
                selected.extend(r)
            selected=selected[:16]
            headers=m.HEADERS+(['Original Row','Quarantine Reason'] if s['name']=='Quarantine' else [])+EXTRA
            before=[];after=[]
            for t in selected:
                row=json.loads(t['cells']);values=json.loads(t['decided']);before.append(row+[None]*7)
                final=row.copy();final[8]=values[0];after.append(final+values[1:])
            packet['sheets'].append({'name':s['name'],'headers':headers,'before':before,'after':after,'extra_col':s['extra_col'],'widths':widths})
        self.save('edit-samples.json',packet)

    def build(self):
        assert self.get('matching_complete') and (self.here/'edit-template.xlsx').exists()
        assert not self.output.exists(),'Choose a new output revision'
        snap=self.get('snapshot');assert b.sha(self.frozen)==snap['sha256']
        with zipfile.ZipFile(self.here/'edit-template.xlsx') as z:assert z.testzip() is None
        self.output.parent.mkdir(parents=True,exist_ok=True)
        parts={s['part']:s for s in snap['sheets']};partial=self.output.with_suffix('.partial.xlsx')
        with zipfile.ZipFile(self.frozen) as src,zipfile.ZipFile(partial,'w',zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True) as dst:
            styles,ids=extend_styles(src.read('xl/styles.xml'))
            for info in src.infolist():
                if info.filename=='xl/styles.xml':dst.writestr(info,styles);continue
                if info.filename not in parts:
                    with src.open(info.filename) as f,dst.open(info,'w',force_zip64=True) as out:shutil.copyfileobj(f,out,1024*1024)
                    continue
                s=parts[info.filename];start=s['extra_col'];end=start+len(EXTRA)
                rows=iter(self.con.execute('SELECT t.rn,d.cells FROM targets t JOIN decisions d ON d.tid=t.tid WHERE t.sheet=? ORDER BY t.rn',(s['name'],)))
                current_row=next(rows,None);n=0
                with src.open(info.filename) as f,dst.open(info.filename,'w',force_zip64=True) as out:
                    buffer=b'';inside=False
                    while True:
                        chunk=f.read(1024*1024)
                        if not chunk:break
                        buffer+=chunk
                        if not inside:
                            opening=re.search(rb'<(?:\w+:)?sheetData\b[^>]*>',buffer)
                            if opening is None:continue
                            out.write(metadata_prefix(buffer[:opening.start()],s)+opening.group());buffer=buffer[opening.end():];inside=True
                        consumed=0
                        for found in m.ROW_RE.finditer(buffer):
                            out.write(buffer[consumed:found.start()]);raw=found.group();rn=int(re.search(rb'\br="(\d+)"',raw)[1])
                            if rn==1:raw=row_patch(raw,{start+j:h for j,h in enumerate(EXTRA)},start,ids)
                            elif current_row is not None and rn==current_row['rn']:
                                v=json.loads(current_row['cells']);repl={8:v[0],**{start+j:x for j,x in enumerate(v[1:])}}
                                raw=row_patch(raw,repl,start,ids);n+=1;current_row=next(rows,None)
                            out.write(raw);consumed=found.end()
                        buffer=buffer[consumed:]
                        assert len(buffer)<16*1024*1024,'Unexpected oversized row/metadata'
                    text=buffer.decode('utf-8');ref=f'A1:{b.excel_col(end-1)}{s["rows"]+1}'
                    if re.search(r'<autoFilter\b',text):text=re.sub(r'(<autoFilter\b[^>]*\bref=")[^"]+("?)',lambda x:x[1]+ref+x[2],text,count=1)
                    else:text=text.replace('</sheetData>','</sheetData><autoFilter ref="'+ref+'"/>',1)
                    text=re.sub(r'(<sortState\b[^>]*\bref=")([^"]+)(")',
                                lambda x:x[1]+re.sub(r'[A-Z]+(\d+)$',lambda r:b.excel_col(end-1)+r[1],x[2])+x[3],text)
                    out.write(text.encode('utf-8'))
                assert current_row is None and n==s['rows'];self.log(stage='saved_sheet',sheet=s['name'],rows=n)
        partial.replace(self.output);self.save('style-extension.json',ids);self.log(stage='saved',bytes=self.output.stat().st_size)

    def verify(self):
        snap=self.get('snapshot');report=self.get('matching_complete');styles=json.loads((self.here/'style-extension.json').read_text(encoding='utf-8'))
        assert b.sha(self.frozen)==snap['sha256']
        current_hash=b.sha(self.input)
        metadata_changes=m.Engine.view_equivalent(self.frozen,self.input) if current_hash!=snap['sha256'] else []
        rows=priced=focus=0;statuses=Counter();focused=Counter();checked_quotes=set()
        with zipfile.ZipFile(self.frozen) as old,zipfile.ZipFile(self.output) as new:
            strings=shared_strings(old)
            assert new.testzip() is None and set(old.namelist())==set(new.namelist())
            changed={s['part'] for s in snap['sheets']}|{'xl/styles.xml'}
            for name in old.namelist():
                if name not in changed:assert old.read(name)==new.read(name),name
            ox=ET.fromstring(old.read('xl/styles.xml'));nx=ET.fromstring(new.read('xl/styles.xml'))
            for tag in ('fonts','fills','borders','cellStyleXfs','cellStyles','dxfs','tableStyles','colors','extLst'):
                a=ox.find('{'+NS+'}'+tag);c=nx.find('{'+NS+'}'+tag)
                assert (ET.tostring(a) if a is not None else None)==(ET.tostring(c) if c is not None else None),tag
            oldxf=ox.find('{'+NS+'}cellXfs');newxf=nx.find('{'+NS+'}cellXfs')
            assert len(newxf)==len(oldxf)+2
            assert all(ET.tostring(a)==ET.tostring(c) for a,c in zip(oldxf,newxf))
            for s in snap['sheets']:
                start=s['extra_col'];end=start+len(EXTRA)
                targets=iter(self.con.execute('SELECT t.*,d.cells AS decided,d.proof FROM targets t JOIN decisions d ON d.tid=t.tid WHERE t.sheet=? ORDER BY t.rn',(s['name'],)))
                target=next(targets,None)
                for a,c in itertools.zip_longest(native_rows(old,s['part']),native_rows(new,s['part'])):
                    assert a is not None and c is not None
                    rn,attrs,before=a;on,oattrs,after=c;assert rn==on
                    patch={}
                    if rn==1:patch={start+j:h for j,h in enumerate(EXTRA)}
                    elif target is not None and rn==target['rn']:
                        staged=json.loads(target['cells']);original=[source_value(before.get(j),strings) for j in range(start)]
                        assert all(a==c or m.blank(a) and m.blank(c) for a,c in zip(staged,original)) and len(staged)==len(original),'Staged identity/cost differs from frozen native input'
                        v=json.loads(target['decided']);proof=json.loads(target['proof'])
                        patch={8:v[0],**{start+j:x for j,x in enumerate(v[1:])}}
                        expected_keys={(k,x) for k,x in identity.keys(original,True) if k!='sku'}
                        assert expected_keys=={(r['kind'],r['k']) for r in self.con.execute('SELECT kind,k FROM target_keys WHERE tid=?',(target['tid'],))}
                        candidates=[(dict(q),json.loads(q['cells'])) for q in self.con.execute('''SELECT DISTINCT q.* FROM target_keys t
                            JOIN quote_keys k ON k.kind=t.kind AND k.k=t.k JOIN quotes q ON q.qid=k.qid WHERE t.tid=?''',(target['tid'],))]
                        check_decision(original,candidates,v,proof);checked_quotes.update(proof['selected'])
                        rows+=1;priced+=decimal(original[7]) is not None;focus+=target['focus'];statuses[v[1]]+=1
                        if target['focus']:focused[v[1]]+=1
                        target=next(targets,None)
                        if rows%50000==0:self.log(stage='verify_rows',rows=rows,priced=priced)
                    assert {k:v for k,v in attrs.items() if k!='spans'}=={k:v for k,v in oattrs.items() if k!='spans'}
                    for col in set(before)|set(after):
                        if col in patch:
                            value=literal(after.get(col));expected=patch[col]
                            assert value==expected or m.blank(value) and m.blank(expected),(s['name'],rn,col)
                            if rn>1 and col==start+2 and value is not None:assert after[col].get('s')==str(styles['currency'])
                            if rn>1 and col==start+4 and value is not None:assert after[col].get('s')==str(styles['date'])
                        else:
                            assert (ET.tostring(before[col]) if col in before else None)==(ET.tostring(after[col]) if col in after else None),(s['name'],rn,col)
                    assert not (set(patch)-set(after)-{j for j,v in patch.items() if m.blank(v)})
                assert target is None
        assert rows==495081 and priced==487190 and focus==154262
        assert dict(statuses)==report['statuses'] and dict(focused)==report['focus_statuses']
        receipt={'result':'PASS','input':str(self.input),'output':str(self.output),'input_sha256':snap['sha256'],
            'sha256':b.sha(self.output),'size_bytes':self.output.stat().st_size,'rows_verified':rows,'prices_preserved':priced,
            'current_input_sha256':current_hash,'current_input_data_unchanged':True,'metadata_only_input_changes':metadata_changes,
            'blank_price_cells_preserved':rows-priced,'requested_subset_verified':focus,'quote_records_checked':len(checked_quotes),
            'all_unrelated_cells_and_quarantine_columns_preserved':True,'all_unrelated_zip_parts_byte_identical':True,
            'all_original_style_ids_preserved':True,'preserved_sheets':['Products','Quarantine','Title Backup'],
            'statuses':dict(statuses),'focus_statuses':dict(focused),'verified_at':now()}
        download=Path('C:/Users/PC/Downloads')/self.output.name
        assert not download.exists() or b.sha(download)==receipt['sha256'],'Refuse to overwrite an existing different Downloads revision'
        shutil.copy2(self.output,download);assert b.sha(download)==receipt['sha256'];receipt['download']=str(download)
        self.save('verification.json',receipt);self.log(**receipt)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['snapshot','sources','repair-units','match','samples','build','verify'])
    p.add_argument('--input',type=Path,default=Path('C:/Users/PC/Downloads/Envision_FMS_Enriched_2026-10-31.xlsx'))
    p.add_argument('--output',type=Path,default=ROOT/'outputs/envision-supplier-verification-20261031/Envision_FMS_Suppliers_Verified_2026-10-31.xlsx')
    p.add_argument('--work-dir',type=Path,default=HERE)
    a=p.parse_args();v=Verification(a)
    try:getattr(v,a.stage.replace('-','_'))()
    finally:v.close()


if __name__=='__main__':main()
