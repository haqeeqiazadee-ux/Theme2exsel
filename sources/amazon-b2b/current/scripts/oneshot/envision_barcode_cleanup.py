"""Products-only barcode relocation; pure rules reused by the ASIN input rebase."""
import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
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

sys.dont_write_bytecode=True
HERE=Path('C:/Users/PC/.codex/artifacts/envision-barcode-cleanup-20261101')
ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path('C:/Users/PC/Downloads/Envision_FMS_Suppliers_Verified_ASINs_2026-11-01.xlsx')
EXPECTED='84a9891a9891db0b26d23979a571581e920e1df419ec35e957a1ed58ae9e9d9b'
FROZEN=HERE/'input-snapshot.xlsx'
OUTPUT=ROOT/'outputs/envision-barcode-cleanup-20261101/Envision_Products_Barcodes_Cleaned_2026-11-01.xlsx'
JOB=Path('C:/Users/PC/.codex/artifacts/envision-products-asin-final-20261101')


def digit_tokens(value):
    if isinstance(value,bool) or value is None:return None
    if isinstance(value,(int,float,Decimal)):
        try:
            number=Decimal(str(value))
            if not number.is_finite() or number<0 or number!=number.to_integral_value():return None
            value=str(int(number))
        except (ValueError,InvalidOperation):return None
    if not isinstance(value,str):return None
    text=re.sub(r'^(?:EAN|GTIN|UPC)\s*:?\s*','',value.strip(),flags=re.I)
    if text.startswith("'"):text=text[1:]
    parts=re.split(r'\s*[;,|]\s*',text)
    return parts if parts and all(re.fullmatch(r'\d{8}|\d{12,14}',part) for part in parts) else None


def move_values(ean,part):
    """Return C, D, moved tokens, added tokens; never infer missing barcode digits."""
    tokens=digit_tokens(part)
    if tokens is None:return ean,part,[],[]
    existing=digit_tokens(ean) or []
    seen={x.zfill(14) for x in existing};added=[]
    for token in tokens:
        key=token.zfill(14)
        if key not in seen:added.append(token);seen.add(key)
    blank=ean is None or isinstance(ean,str) and not ean.strip()
    if not added:return ean,None,tokens,[]
    try:old=str(int(ean)) if type(ean) in (int,float) and ean==int(ean) else str(ean)
    except (ValueError,OverflowError):old=str(ean)
    value='; '.join(added) if blank else old+'; '+'; '.join(added)
    return value,None,tokens,added


def normalized_row(row):
    result=list(row);result[2],result[3],_,_=move_values(result[2],result[3]);return result


def helpers():
    path=ROOT/'scripts/oneshot/verify_envision_suppliers.py'
    spec=importlib.util.spec_from_file_location('barcode_native',path)
    v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
    spec=importlib.util.spec_from_file_location('barcode_sparse',Path('C:/Users/PC/.codex/artifacts/envision-asin-recheck-20261101/recheck.py'))
    r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
    return v,r


def save(name,data):
    (HERE/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')


def plan():
    v,r=helpers();assert v.b.sha(SOURCE)==EXPECTED
    assert not FROZEN.exists();shutil.copy2(SOURCE,FROZEN);assert v.b.sha(FROZEN)==EXPECTED
    live=sqlite3.connect('file:'+str(JOB/'products-asins.sqlite').replace('\\','/')+'?mode=ro',uri=True)
    backup=sqlite3.connect(HERE/'asin-before.sqlite');live.backup(backup);backup.close();live.close()
    c=sqlite3.connect(HERE/'cleanup.sqlite');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE changes(rn INTEGER PRIMARY KEY,sku TEXT,original TEXT,updated TEXT,kind TEXT,flags TEXT)')
    old=sqlite3.connect('file:'+str(HERE/'asin-before.sqlite').replace('\\','/')+'?mode=ro&immutable=1',uri=True)
    stats=Counter();samples=[];flags_count=Counter()
    with (HERE/'barcode-changes.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['Products row','SKU','EAN before','Part before','EAN after','Part after','Action','Review flags'])
        for rn,sku,raw in old.execute('SELECT rn,sku,row FROM catalogue ORDER BY rn'):
            row=json.loads(raw);ean,part,tokens,added=move_values(row[2],row[3]);stats['Products_checked']+=1
            if not tokens:
                if isinstance(row[3],str) and re.fullmatch(r'\s*\d+(?:\.\d+)?[eE][+-]?\d+\s*',row[3]):flags_count['ambiguous_scientific_string_retained']+=1
                continue
            flags=[]
            if any(not v.m.codes(x) or not x.strip('0') for x in tokens):flags.append('Moved code has invalid checksum or is all zeros')
            blank=v.m.blank(row[2])
            kind='filled_blank_EAN' if blank else 'appended_distinct_EAN' if added else 'cleared_duplicate_Part'
            if not blank and added:flags.append('Different existing EAN retained; review multiple product identifiers')
            if not blank and digit_tokens(row[2]) is None:flags.append('Existing EAN value could not be parsed as pure barcode text; retained')
            stats[kind]+=1;stats['Part_cells_cleared']+=1
            if blank and any(v.m.codes(x) and x.strip('0') for x in added):stats['new_checksum_valid_EAN_rows']+=1
            for flag in flags:flags_count[flag]+=1
            updated=row.copy();updated[2:4]=[ean,part]
            c.execute('INSERT INTO changes VALUES(?,?,?,?,?,?)',(rn,sku,json.dumps(row),json.dumps(updated),kind,json.dumps(flags)))
            w.writerow([rn,sku,row[2],row[3],ean,part,kind,'; '.join(flags)])
            if len(samples)<12 and (blank or kind=='cleared_duplicate_Part'):samples.append({'before':row[:5],'after':updated[:5]})
        c.commit()
    assert stats['Products_checked']==260435
    state={key:list(old.execute(query)) for key,query in {
      'attempts':'SELECT * FROM attempts ORDER BY aid','stages':'SELECT * FROM stages ORDER BY name'}.items()}
    save('asin-ledger-before.json',state)
    save('plan.json',{'counts':dict(stats),'flags':dict(flags_count),'samples':samples,'source_sha256':EXPECTED})
    c.close();old.close();print(json.dumps({'counts':dict(stats),'flags':dict(flags_count)}),flush=True)


def build():
    v,r=helpers();assert v.b.sha(FROZEN)==EXPECTED and (HERE/'edit-template.xlsx').exists()
    assert not OUTPUT.exists();OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(HERE/'cleanup.sqlite');c.row_factory=sqlite3.Row
    changes={x['rn']:x for x in c.execute('SELECT * FROM changes')};c.close();applied=0
    with zipfile.ZipFile(FROZEN) as old,zipfile.ZipFile(OUTPUT,'w',zipfile.ZIP_DEFLATED,compresslevel=9,allowZip64=True) as new:
        for info in old.infolist():
            with old.open(info.filename) as src,new.open(info,'w',force_zip64=True) as dst:
                if info.filename!='xl/worksheets/sheet1.xml':shutil.copyfileobj(src,dst,1024*1024);continue
                for isrow,raw in r.segments(src):
                    if isrow:
                        rn=int(re.search(rb'\br="(\d+)"',raw)[1]);change=changes.get(rn)
                        if change:
                            before=json.loads(change['original']);after=json.loads(change['updated'])
                            patch={j:after[j] for j in (2,3) if before[j]!=after[j]}
                            raw=v.m.apply_row_patch(raw,patch);applied+=1
                    dst.write(raw)
    assert applied==len(changes)
    print(json.dumps({'saved':str(OUTPUT),'changed_rows':applied}),flush=True)


def verify():
    v,r=helpers();c=sqlite3.connect(HERE/'cleanup.sqlite');c.row_factory=sqlite3.Row
    changes={x['rn']:x for x in c.execute('SELECT * FROM changes')};c.close()
    rows=changed=0
    with zipfile.ZipFile(FROZEN) as old,zipfile.ZipFile(OUTPUT) as new:
        strings=v.shared_strings(old)
        assert new.testzip() is None and set(old.namelist())==set(new.namelist())
        for name in old.namelist():
            if name=='xl/worksheets/sheet1.xml':continue
            with old.open(name) as a,new.open(name) as b:
                while True:
                    x,y=a.read(1024*1024),b.read(1024*1024);assert x==y,name
                    if not x:break
        for a,b in itertools.zip_longest(v.native_rows(old,'xl/worksheets/sheet1.xml'),v.native_rows(new,'xl/worksheets/sheet1.xml')):
            assert a is not None and b is not None
            rn,attrs,before=a;nr,na,after=b;assert rn==nr and attrs==na
            sku=v.source_value(before.get(1),strings)
            if rn>1 and not v.m.blank(sku):rows+=1
            change=changes.get(rn)
            patch={}
            if change:
                original=json.loads(change['original']);updated=json.loads(change['updated'])
                actual=[v.source_value(before.get(j),strings) for j in range(16)]
                assert actual==original and sku==change['sku']
                assert normalized_row(actual)==updated
                patch={j:updated[j] for j in (2,3) if original[j]!=updated[j]};changed+=1
            for j in set(before)|set(after):
                if j in patch:
                    value=v.source_value(after.get(j),strings);expected=patch[j]
                    assert value==expected or v.m.blank(value) and v.m.blank(expected),(rn,j)
                    if j==2:assert after[j].get('t')=='inlineStr','New EAN must be literal text'
                else:assert (ET.tostring(before[j]) if j in before else None)==(ET.tostring(after[j]) if j in after else None),(rn,j)
        assert rows==260435 and changed==len(changes)
    assert v.b.sha(SOURCE)==v.b.sha(FROZEN)==EXPECTED
    download=Path('C:/Users/PC/Downloads')/OUTPUT.name;assert not download.exists()
    shutil.copy2(OUTPUT,download);assert v.b.sha(download)==v.b.sha(OUTPUT)
    report={'result':'PASS','input':str(SOURCE),'output':str(OUTPUT),'download':str(download),'input_sha256':EXPECTED,'sha256':v.b.sha(OUTPUT),'Products_checked':rows,'changed_rows':changed,'only_Products_C_D_changed':True,'all_ASIN_prices_suppliers_and_other_cells_preserved':True,'Quarantine':'BYTE_IDENTICAL','Title Backup':'BYTE_IDENTICAL','all_other_parts_styles_preserved':True,'source_unchanged':True}
    save('verification.json',report);print(json.dumps(report),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['plan','build','verify'])
    globals()[parser.parse_args().stage]()
