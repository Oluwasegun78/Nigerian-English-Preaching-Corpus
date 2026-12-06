#!/usr/bin/env python3
"""NEPC correction packages. Python 3.10+; prepare needs ffmpeg/ffprobe, numpy, faster-whisper."""
import argparse, csv, datetime, hashlib, json, math, re, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET

FIELDS = ('speaker','language','status','include_mfa','notes','corrected')
DEFAULT = dict(speaker='UNKNOWN',language='UNKNOWN',status='PENDING',include_mfa='NO',notes='',corrected='')
def run(args):
    return subprocess.run(args,check=True,stdout=subprocess.PIPE).stdout

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()
def write_json(p,obj):
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def stamp(ms):
    s, m = divmod(ms,1000); h,s=divmod(s,3600); n,s=divmod(s,60)
    return f'{h:02}:{n:02}:{s:02}.{m:03}'
def make_eaf(path,units,media):
    root=ET.Element('ANNOTATION_DOCUMENT',AUTHOR='NEPC',DATE=datetime.datetime.now(datetime.timezone.utc).isoformat(),FORMAT='3.0',VERSION='3.0',attrib={'xmlns:xsi':'http://www.w3.org/2001/XMLSchema-instance','xsi:noNamespaceSchemaLocation':'http://www.mpi.nl/tools/elan/EAFv3.0.xsd'})
    header=ET.SubElement(root,'HEADER',MEDIA_FILE='',TIME_UNITS='milliseconds')
    ET.SubElement(header,'MEDIA_DESCRIPTOR',MEDIA_URL=media.resolve().as_uri(),RELATIVE_MEDIA_URL='./'+media.name,MIME_TYPE='audio/x-wav')
    order=ET.SubElement(root,'TIME_ORDER'); times=sorted({v for u in units for v in (u['start_ms'],u['end_ms'])}); slots={v:f'ts{i+1}' for i,v in enumerate(times)}
    for v in times: ET.SubElement(order,'TIME_SLOT',TIME_SLOT_ID=slots[v],TIME_VALUE=str(v))
    tiers=[('Unit_ID',None),('ASR_Transcript','raw'),('Corrected_Transcript','corrected'),('Speaker_ID','speaker'),('Language','language'),('Correction_Status','status'),('Include_MFA','include_mfa'),('Notes','notes')]
    for tier,key in tiers:
        attrs={'TIER_ID':tier,'LINGUISTIC_TYPE_REF':'aligned' if key is None else 'association'}
        if key is not None: attrs['PARENT_REF']='Unit_ID'
        t=ET.SubElement(root,'TIER',attrs)
        for u in units:
            a=ET.SubElement(t,'ANNOTATION'); uid=u['id']
            if key is None:
                node=ET.SubElement(a,'ALIGNABLE_ANNOTATION',ANNOTATION_ID=uid,TIME_SLOT_REF1=slots[u['start_ms']],TIME_SLOT_REF2=slots[u['end_ms']]); value=uid
            else:
                node=ET.SubElement(a,'REF_ANNOTATION',ANNOTATION_ID=uid+'_'+key,ANNOTATION_REF=uid); value=u[key]
            ET.SubElement(node,'ANNOTATION_VALUE').text=value
    ET.SubElement(root,'LINGUISTIC_TYPE',LINGUISTIC_TYPE_ID='aligned',TIME_ALIGNABLE='true',GRAPHIC_REFERENCES='false')
    ET.SubElement(root,'LINGUISTIC_TYPE',LINGUISTIC_TYPE_ID='association',TIME_ALIGNABLE='false',GRAPHIC_REFERENCES='false',CONSTRAINTS='Symbolic_Association')
    ET.SubElement(root,'CONSTRAINT',STEREOTYPE='Symbolic_Association',DESCRIPTION='1-1 association with a parent annotation')
    ET.indent(root); ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
def make_txt(path,units,offset):
    lines=['NEPC correction worksheet. Edit fields only; retain IDs and timestamps. Use one line per field.', 'Review audio for EVERY unit including gaps. See README. Times are relative to review audio.', '']
    for u in units:
        lines += [f"=== {u['id']} | {stamp(u['start_ms'])} --> {stamp(u['end_ms'])} | source {stamp(offset+u['start_ms'])} --> {stamp(offset+u['end_ms'])} ===",'ASR: '+u['raw']]+[k.upper()+': '+u[k] for k in FIELDS]+['']
    path.write_text('\n'.join(lines),encoding='utf-8')
def units_from_segments(segments,duration,prefix):
    # Nonoverlapping ASR spans plus explicit gaps, so omitted speech can be restored.
    rows=[]; pos=0
    def add(a,b,text):
        if b>a:
            text=' '.join(text.split()); rows.append(dict(DEFAULT,id=f'{prefix}_U{len(rows)+1:04}',start_ms=a,end_ms=b,raw=text,corrected=text))
    for a,b,t in sorted(segments):
        a=min(duration,max(pos,a)); b=min(duration,b)
        if b<=a: continue
        if a>pos: add(pos,a,'')
        add(a,b,t); pos=b
    if pos<duration: add(pos,duration,'')
    return rows

def prepare(a):
    import numpy as np
    from faster_whisper import WhisperModel
    src=a.audio.resolve(); duration=float(run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(src)]))
    if not 0<=a.start<a.end<=duration+0.005: raise ValueError(f'Invalid interval; recording duration {duration:.3f}s')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',a.sermon): raise ValueError('Invalid sermon ID')
    out=a.out/a.sermon; out.mkdir(parents=True,exist_ok=False)
    source_hash=digest(src)
    model=WhisperModel(a.model,device='cpu',compute_type='int8',cpu_threads=a.threads,local_files_only=True)
    start=round(a.start*1000); end=round(a.end*1000); span=a.minutes*60000
    for idx,offset in enumerate(range(start,end,span),1):
        folder=out/f'part_{idx:03}'; folder.mkdir(); prefix=f'{a.sermon}_P{idx:03}'; media=folder/'review.wav'
        run(['ffmpeg','-v','error','-nostdin','-ss',str(offset/1000),'-i',str(src),'-t',str(min(span,end-offset)/1000),'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',str(media)])
        import wave
        with wave.open(str(media),'rb') as f:
            arr=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768; ms=round(len(arr)/16)
        segments,info=model.transcribe(arr,language=None if a.language=='auto' else a.language,task='transcribe',beam_size=5,vad_filter=True,condition_on_previous_text=False)
        raw=[(round(s.start*1000),round(s.end*1000),s.text) for s in segments]
        units=units_from_segments(raw,ms,prefix)
        meta=dict(sermon_id=a.sermon,part=idx,source_filename=src.name,source_sha256=source_hash,source_offset_ms=offset,review_duration_ms=ms,review_sha256=digest(media),model=a.model,language_setting=a.language,detected_language=info.language,units=units,raw_segments=raw)
        write_json(folder/'reference.json',meta); make_eaf(folder/'correction.eaf',units,media); make_txt(folder/'correction.txt',units,offset)
        print(prefix,len(units),'units',flush=True)
    print('Complete:',out)

def read_txt(path):
    result={}; uid=None
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if line.startswith('=== '):
            uid=line.split(' | ')[0][4:];
            if uid in result: raise ValueError('Duplicate ID '+uid)
            result[uid]={}
        elif uid and ': ' in line:
            key,val=line.split(': ',1); key=key.lower()
            if key in FIELDS:
                if key in result[uid]: raise ValueError('Duplicate field '+key)
                result[uid][key]=val
        elif uid and line.endswith(':') and line[:-1].lower() in FIELDS: result[uid][line[:-1].lower()]=''
        elif uid and line.strip(): raise ValueError('Unexpected line; keep each field on one line: '+line[:80])
    return result

def read_eaf(path,units):
    root=ET.parse(path).getroot(); slots={x.attrib['TIME_SLOT_ID']:int(x.attrib['TIME_VALUE']) for x in root.findall('./TIME_ORDER/TIME_SLOT') if 'TIME_VALUE' in x.attrib}; ids={}; result={}
    for n in root.findall("./TIER[@TIER_ID='Unit_ID']/ANNOTATION/ALIGNABLE_ANNOTATION"):
        uid=n.findtext('ANNOTATION_VALUE'); ids[n.attrib['ANNOTATION_ID']]=uid
        if uid in result: raise ValueError('Duplicate unit '+uid)
        result[uid]={}; ref=units.get(uid)
        if not ref or (slots[n.attrib['TIME_SLOT_REF1']],slots[n.attrib['TIME_SLOT_REF2']])!=(ref['start_ms'],ref['end_ms']): raise ValueError('Changed unit boundary: '+str(uid))
    for tier,key in [('Corrected_Transcript','corrected'),('Speaker_ID','speaker'),('Language','language'),('Correction_Status','status'),('Include_MFA','include_mfa'),('Notes','notes')]:
        for n in root.findall(f"./TIER[@TIER_ID='{tier}']/ANNOTATION/REF_ANNOTATION"):
            uid=ids[n.attrib['ANNOTATION_REF']]
            if key in result[uid]: raise ValueError('Duplicate annotation '+uid+' '+key)
            result[uid][key]=n.findtext('ANNOTATION_VALUE') or ''
    return result

def export(a):
    meta=json.loads(a.reference.read_text(encoding='utf-8')); units={u['id']:u for u in meta['units']}; edits=read_eaf(a.edited,units) if a.edited.suffix.lower()=='.eaf' else read_txt(a.edited)
    if set(edits)!=set(units): raise ValueError('Missing or extra unit IDs')
    rows=[]; problems=[]
    for uid,u in units.items():
        e=edits[uid]; missing=set(FIELDS)-set(e)
        if missing: problems.append(f'{uid}: missing {missing}'); continue
        for k in ('speaker','language','status','include_mfa'): e[k]=e[k].strip().upper()
        if e['status']!='REVIEWED' or e['speaker'] not in ('TARGET','OTHER','MIXED','NONE','UNKNOWN') or e['language'] not in ('EN','YO','OTHER','MIXED','NONE','UNKNOWN') or e['include_mfa'] not in ('YES','NO'): problems.append(uid+': invalid or pending review fields')
        if e['include_mfa']=='YES' and (e['speaker']!='TARGET' or e['language']!='EN' or not e['corrected'].strip() or '[' in e['corrected'] or ']' in e['corrected']): problems.append(uid+': not eligible for MFA')
        if not e['corrected'].strip() and not e['notes'].strip(): problems.append(uid+': blank correction requires explanation')
        rows.append(dict(sermon_id=meta['sermon_id'],unit_id=uid,start_sec=(meta['source_offset_ms']+u['start_ms'])/1000,end_sec=(meta['source_offset_ms']+u['end_ms'])/1000,raw_asr=u['raw'],**{k:e[k] for k in FIELDS}))
    if problems: raise ValueError('\n'.join(problems))
    if a.output.exists(): raise ValueError('Output exists; choose a new version')
    with a.output.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print('Reviewed units exported:',len(rows),'| proposed MFA:',sum(r['include_mfa']=='YES' for r in rows))
    print('Not MFA-ready until supervisor audio/boundary review and dictionary checks.')

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True); q=sub.add_parser('prepare'); q.add_argument('--audio',type=Path,required=True); q.add_argument('--sermon',required=True); q.add_argument('--start',type=float,required=True); q.add_argument('--end',type=float,required=True); q.add_argument('--out',type=Path,required=True); q.add_argument('--model',default='medium'); q.add_argument('--language',choices=['en','auto'],default='auto'); q.add_argument('--threads',type=int,default=6); q.add_argument('--minutes',type=int,choices=range(1,31),default=10); q.set_defaults(func=prepare)
    q=sub.add_parser('export'); q.add_argument('--reference',type=Path,required=True); q.add_argument('--edited',type=Path,required=True); q.add_argument('--output',type=Path,required=True); q.set_defaults(func=export); a=p.parse_args(); a.func(a)
if __name__=='__main__': main()
