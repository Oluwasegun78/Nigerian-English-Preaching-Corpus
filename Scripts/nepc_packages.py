#!/usr/bin/env python3
"""Create NEPC listening/correction packages; never overwrite. Python 3.10+."""
import argparse, csv, json, shutil, sys, wave, re, tempfile, datetime, importlib.metadata
from pathlib import Path
from types import SimpleNamespace
import nepc_correction as core
ROOT = Path(__file__).resolve().parents[1]
PREACHERS = ('Kumuyi','Adeboye','Oyedepo','Gbile_Akanni','Olukoya')
THEMES = ('Love','Eschatology')
PILOTS = ('Pilot','Pilot_English','Pilot_Large_English','Pilot_Prompt','Pilot_Hotwords','Pilot_Contextual','Pilot_Previous')
YES = {'yes','true','approved','verified','pass'}
def approved(r):
    return all(r.get(k,'').strip().lower() in YES for k in ('approved','speaker_verified','english_verified','theme_verified','date_verified'))
def init(a):
    for p in PREACHERS:
        for t in THEMES: (ROOT/'Human_Correction'/p/t).mkdir(parents=True,exist_ok=True)
    print('Preacher folders ready:',ROOT/'Human_Correction')
def simplified(path, units, offset):
    # Existing exporter accepts omission of ASR field; immutable raw stays in JSON.
    core.make_txt(path,units,offset)
    lines=path.read_text(encoding='utf-8').splitlines()
    path.write_text('\n'.join(x for x in lines if not x.startswith('ASR: '))+'\n',encoding='utf-8')
def blind(a):
    p=ROOT/'Blind_Reference'/'KUM_ESCH_01'/'part_001'
    ref=json.loads((ROOT/'Benchmark'/'ASR_Outputs'/'EXP02.json').read_text())
    if core.digest(a.audio)!=ref['review_sha256']: raise ValueError('Audio hash differs from the seven pilot experiments')
    with wave.open(str(a.audio),'rb') as w:
        if round(w.getnframes()*1000/w.getframerate())!=600000: raise ValueError('Expected exactly 600 seconds')
    target=p/'review.wav'
    if target.exists():
        if core.digest(target)!=ref['review_sha256']: raise ValueError('Existing listening audio has wrong hash')
    else: shutil.copy2(a.audio,target)
    print('Blind reference audio verified:',target)
def prepare(a):
    rows=list(csv.DictReader(a.manifest.open(encoding='utf-8-sig',newline='')))
    ids=[r['sermon_id'] for r in rows]
    if len(set(ids))!=len(ids): raise ValueError('Duplicate sermon IDs in manifest')
    selected=[r for r in rows if (not a.preacher or r['speaker']==a.preacher) and (not a.sermon or r['sermon_id']==a.sermon)]
    if not selected: raise ValueError('No matching manifest rows')
    ready=[]
    for r in selected:
        sid=r['sermon_id']; p=r['speaker']; t=r['theme']
        if not approved(r): print('HOLD',sid,'eligibility flags not all verified'); continue
        if p not in PREACHERS or t not in THEMES or not re.fullmatch(r'[A-Za-z0-9_-]+',sid): raise ValueError('Invalid manifest identity: '+sid)
        if r.get('omit_intervals_sec','').strip(): print('HOLD',sid,'omission intervals require separate approved continuous ranges'); continue
        src=(a.archive/r['source_path']).resolve(); out=ROOT/'Human_Correction'/p/t/sid
        if not src.is_relative_to(a.archive.resolve()): raise ValueError('Source outside archive')
        if out.exists(): print('HOLD',sid,'output exists; inspect, do not overwrite'); continue
        start,end=float(r['start_sec']),float(r['end_sec'])
        if not 0<=start<end: raise ValueError('Invalid bounds '+sid)
        ready.append((sid,src,out,start,end))
        print('READY',sid,src,start,end)
    if not a.execute: print('Preview only;',len(ready),'eligible sermons'); return
    if not ready: print('No eligible sermons to process'); return
    if a.mode is None: raise ValueError('Specify --mode baseline or combined explicitly')
    context={}
    if a.mode=='combined':
        if not a.context: raise ValueError('Combined mode requires independently prepared balanced context JSON')
        context=json.loads(a.context.read_text())
        if not all(isinstance(context.get(k),str) and context[k].strip() for k in ('initial_prompt','hotwords')): raise ValueError('Context JSON requires nonempty initial_prompt and hotwords strings')
    import numpy as np
    from faster_whisper import WhisperModel
    if set(context)-{'initial_prompt','hotwords'}: raise ValueError('Unexpected context options')
    options=dict(language='en',task='transcribe',beam_size=5,vad_filter=True,condition_on_previous_text=False,**context)
    model=WhisperModel(a.model,device='cpu',compute_type='int8',cpu_threads=a.threads,local_files_only=True)
    row_by_id={r['sermon_id']:r for r in selected}
    for sid,src,out,start,end in ready:
        dur=float(core.run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(src)]))
        if end>dur+0.005: raise ValueError('End exceeds recording duration '+sid)
        source_hash=core.digest(src)
        out.mkdir(parents=True,exist_ok=False)
        for idx,offset in enumerate(range(round(start*1000),round(end*1000),600000),1):
            folder=out/f'part_{idx:03}'; folder.mkdir(); media=folder/'review.wav'; prefix=f'{sid}_P{idx:03}'
            span=min(600000,round(end*1000)-offset)
            core.run(['ffmpeg','-v','error','-nostdin','-ss',str(offset/1000),'-i',str(src),'-t',str(span/1000),'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',str(media)])
            with wave.open(str(media),'rb') as w: arr=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(np.float32)/32768
            ms=round(len(arr)/16)
            if abs(ms-span)>20: raise ValueError('Unexpected audio duration '+prefix)
            segments,info=model.transcribe(arr,**options)
            raw=[(round(s.start*1000),round(s.end*1000),s.text) for s in segments]
            units=core.units_from_segments(raw,ms,prefix)
            meta=dict(sermon_id=sid,part=idx,source_filename=src.name,source_sha256=source_hash,source_offset_ms=offset,review_duration_ms=ms,review_sha256=core.digest(media),model=a.model,language_setting='en',detected_language=info.language,units=units,raw_segments=raw,decoding_options=options,mode=a.mode,faster_whisper_version=importlib.metadata.version('faster-whisper'),created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
            meta['sermon_metadata']={k:row_by_id[sid].get(k,'') for k in ('speaker','theme','title','source_url','upload_date','preaching_date_candidate','date_evidence','approved','speaker_verified','english_verified','theme_verified','date_verified')}
            meta['model_runtime']=dict(device='cpu',compute_type='int8',cpu_threads=a.threads,local_files_only=True)
            core.write_json(folder/'reference.json',meta); core.make_eaf(folder/'correction.eaf',units,media); simplified(folder/'correction.txt',units,offset)
            print(prefix,len(units),'units',flush=True)
        (out/'COMPLETE.txt').write_text('Package generation complete; not human verified.\n')
        with (ROOT/'Metadata'/'assignment_register.csv').open('a',newline='',encoding='utf-8') as register:
            w=csv.writer(register)
            for part in sorted(out.glob('part_*')):
                w.writerow([f'{sid}_{part.name}',row_by_id[sid]['speaker'],row_by_id[sid]['theme'],sid,part.name,'','','','','','PENDING','','',''])
def export(a):
    p=a.part.resolve(); edited=a.edited.resolve(); output=a.output.resolve()
    meta=json.loads((p/'reference.json').read_text())
    if core.digest(p/'review.wav')!=meta['review_sha256']: raise ValueError('Review audio hash mismatch')
    if edited.suffix.lower()=='.txt':
        expected=[f"=== {u['id']} | {core.stamp(u['start_ms'])} --> {core.stamp(u['end_ms'])} | source {core.stamp(meta['source_offset_ms']+u['start_ms'])} --> {core.stamp(meta['source_offset_ms']+u['end_ms'])} ===" for u in meta['units']]
        actual=[x for x in edited.read_text(encoding='utf-8-sig').splitlines() if x.startswith('=== ')]
        if actual!=expected: raise ValueError('Changed unit IDs, order or time headers')
    if a.benchmark and meta.get('reference_type')!='blind_human': raise ValueError('Benchmark requires the blind reference package')
    core.export(SimpleNamespace(reference=p/'reference.json',edited=edited,output=output))
    if a.benchmark:
        rows=list(csv.DictReader(output.open(encoding='utf-8-sig')))
        if any(r['speaker'] in ('UNKNOWN','MIXED') or r['language'] in ('UNKNOWN','MIXED','YO','OTHER') or '[' in r['corrected'] or ']' in r['corrected'] for r in rows): raise ValueError('Resolve uncertainty/mixed/non-English intervals before whole-clip scoring; reviewed CSV preserved')
        if any((r['speaker']=='NONE') != (r['language']=='NONE') or (r['speaker']=='NONE') != (not r['corrected'].strip()) for r in rows): raise ValueError('Resolve blank speech or text on silence before scoring')
        dest=ROOT/'Benchmark'/'human_reference.csv'
        if dest.exists(): raise ValueError('Benchmark reference already exists; archive it before revision')
        shutil.copy2(output,dest); print('Reference installed for benchmark:',dest)
def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('init');q.set_defaults(func=init)
    q=sub.add_parser('blind');q.add_argument('--audio',type=Path,required=True);q.set_defaults(func=blind)
    q=sub.add_parser('prepare');q.add_argument('--manifest',type=Path,required=True);q.add_argument('--archive',type=Path,required=True);q.add_argument('--preacher',choices=PREACHERS);q.add_argument('--sermon');q.add_argument('--execute',action='store_true');q.add_argument('--mode',choices=['baseline','combined']);q.add_argument('--context',type=Path);q.add_argument('--model',default='medium');q.add_argument('--threads',type=int,default=6);q.set_defaults(func=prepare)
    q=sub.add_parser('export');q.add_argument('--part',type=Path,required=True);q.add_argument('--edited',type=Path,required=True);q.add_argument('--output',type=Path,required=True);q.add_argument('--benchmark',action='store_true');q.set_defaults(func=export)
    a=p.parse_args();a.func(a)
if __name__=='__main__': main()
