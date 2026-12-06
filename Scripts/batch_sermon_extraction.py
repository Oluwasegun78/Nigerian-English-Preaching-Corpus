#!/usr/bin/env python3
"""Preview or extract explicitly approved sermon intervals; no third-party Python packages."""
import argparse,csv,json,math,subprocess,sys,re,datetime
from pathlib import Path

def probe(path):
    d=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=codec_name,sample_rate,channels,bits_per_sample:format=duration','-of','json',str(path)],text=True))
    return float(d['format']['duration']),d['streams'][0]

def safe(root,value):
    p=(root/value).resolve()
    if not p.is_relative_to(root): raise ValueError('Path outside project')
    return p

def intervals(row,duration):
    a,b=float(row['start_sec']),float(row['end_sec'])
    if not all(map(math.isfinite,[a,b])) or not 0<=a<b<=duration+0.5: raise ValueError('Invalid start/end for actual source duration')
    b=min(b,duration); spans=[]; cursor=a
    omit=[]
    for item in row['omit_intervals_sec'].split(';'):
        if item.strip():
            x,y=map(float,item.split(':')); omit.append((x,y))
    for x,y in sorted(omit):
        if not cursor<=x<y<=b: raise ValueError('Invalid or overlapping exclusion intervals')
        if x>cursor: spans.append((cursor,x))
        cursor=y
    if cursor<b: spans.append((cursor,b))
    if not spans: raise ValueError('No retained audio')
    return spans

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',type=Path,default=Path.cwd()); ap.add_argument('--manifest',type=Path); ap.add_argument('--execute',action='store_true'); args=ap.parse_args()
    root=args.root.resolve(); manifest=args.manifest or root/'Metadata/sermon_extraction_manifest.csv'
    with manifest.open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
    logs=[]; mapping=[]
    for row in rows:
        sid=row['sermon_id']; result={'sermon_id':sid,'status':'','detail':'','output_path':'','duration_sec':''}
        try:
            src=safe(root,row['source_path']); out=safe(root,row['output_path']);
            # Existing filenames can carry a date not present in the source stem.
            existing=[p for p in out.parent.glob('*.wav') if re.fullmatch(re.escape(sid)+r'(?:_\d{4}-\d{2}-\d{2})?_main_sermon\.wav',p.name)]
            if existing:
                if len(existing)!=1: raise ValueError('Multiple existing main WAV files; review manually')
                dur,st=probe(existing[0]); result.update(status='existing_preserved',output_path=str(existing[0].relative_to(root)),duration_sec=round(dur,3),detail='Technical check only; content not validated' if st.get('codec_name')=='pcm_s16le' and st.get('sample_rate')=='44100' and st.get('channels')==1 else 'Existing WAV format needs review')
            elif row['review_status']=='exclude': result.update(status='excluded',detail=row['notes'])
            elif not src.is_file(): result.update(status='missing_source',detail=str(src))
            elif row['approved'].strip().lower()!='yes': result.update(status='pending_review',detail=row['notes'])
            else:
                dur,_=probe(src); spans=intervals(row,dur); expected=sum(y-x for x,y in spans)
                result.update(status='preview',detail=str(spans),output_path=str(out.relative_to(root)),duration_sec=round(expected,3))
                if args.execute:
                    out.parent.mkdir(parents=True,exist_ok=True); temp=out.with_name(out.stem+'.partial.wav')
                    if temp.exists(): raise ValueError('Partial output already exists; inspect manually')
                    try:
                        if len(spans)==1:
                            x,y=spans[0]; cmd=['ffmpeg','-v','error','-n','-ss',str(x),'-i',str(src),'-t',str(y-x),'-map','0:a:0']
                        else:
                            filters=';'.join(f'[0:a:0]atrim=start={x}:end={y},asetpts=PTS-STARTPTS[a{i}]' for i,(x,y) in enumerate(spans))+';'+''.join(f'[a{i}]' for i in range(len(spans)))+f'concat=n={len(spans)}:v=0:a=1[out]'
                            cmd=['ffmpeg','-v','error','-n','-i',str(src),'-filter_complex',filters,'-map','[out]']
                        subprocess.run(cmd+['-vn','-ac','1','-ar','44100','-c:a','pcm_s16le',str(temp)],check=True)
                        actual,st=probe(temp)
                        if abs(actual-expected)>0.5 or st.get('codec_name')!='pcm_s16le' or st.get('sample_rate')!='44100' or st.get('channels')!=1: raise ValueError('Output failed technical QC')
                        # Atomic no-overwrite publication on the same filesystem.
                        import os
                        os.link(temp,out); temp.unlink()
                        result.update(status='extracted',duration_sec=round(actual,3))
                        offset=0
                        for x,y in spans:
                            mapping.append(dict(sermon_id=sid,output_path=str(out.relative_to(root)),source_start_sec=x,source_end_sec=y,output_start_sec=round(offset,6),output_end_sec=round(offset+y-x,6))); offset+=y-x
                    except Exception:
                        # Preserve partial file for inspection; never overwrite final WAV.
                        raise
        except Exception as e: result.update(status='error',detail=str(e))
        logs.append(result); print(sid,'|',result['status'],'|',result['duration_sec'],flush=True)
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'); meta=root/'Metadata'; meta.mkdir(exist_ok=True)
    for name,data in [('extraction_log',logs),('extraction_time_mapping',mapping)]:
        if data:
            with (meta/f'{name}_{stamp}.csv').open('x',encoding='utf-8-sig',newline='') as f:
                w=csv.DictWriter(f,fieldnames=data[0]);w.writeheader();w.writerows(data)
    from collections import Counter
    print(dict(Counter(r['status'] for r in logs)))
    return int(any(r['status']=='error' for r in logs))
if __name__=='__main__': sys.exit(main())
