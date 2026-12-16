"""Prova del riepilogo del mattino: invio solo alle 8 di Roma, una volta al giorno, contenuti corretti. Nessuna rete, nessun segreto."""
import sys,json,os,tempfile
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scanner'))
import scan
d=Path(tempfile.mkdtemp());(d).mkdir(exist_ok=True)
json.dump({"market":{"regime":"Ribassista"},"items":[{"t":"DIA.MI","n":"Diasorin"}]},open(d/'m.json','w'))
json.dump({"log":[{"t":"DIA.MI","d":"2026-12-16","sc":71},{"t":"ITX.MC","d":"2026-12-16","sc":84},{"t":"OLD","d":"2026-11-01","sc":90}]},open(d/'s.json','w'))
json.dump({"items":{"IT0005716839":{"p":99.13,"y":3.35,"d":"2026-12-16"}}},open(d/'b.json','w'))
scan.OUT,scan.SIG,scan.BTPF=d/'m.json',d/'s.json',d/'b.json'
scan.load_events=lambda:[{"d":"2026-12-17","k":"BCE","t":"Riunione BCE: decisione sui tassi","n":"Muove i tassi."}]
docs={("alerts","state"):{}, ("quotes","latest"):{"updated":"2026-12-16T21:00:00+00:00","q":{"VNGA60.MI":{"p":34.65},"ISP.MI":{"p":4.1}}},
      ("extras","latest"):{"exits":{}}, ("settings","plan"):{"btp":[{"name":"BTP 3% set 2029 IT0005716839","isin":"IT0005716839"}]}}
puts=[];sent=[]
scan.cloud_ready=lambda:True;scan.rooms=lambda:["room1"]
scan.cloud_get=lambda c,i:json.loads(json.dumps(docs.get((c,i)))) if (c,i) in docs else None
def put(c,i,data): docs[(c,i)]=data;puts.append((c,i));return True
scan.cloud_put=put
scan.load_watch_one=lambda:[{"t":"ISP.MI","target":4.0,"dir":"down"}]
scan.load_journal=lambda:[{"id":"a","t":"VNGA60.MI","entry":34,"stop":31,"target":38.5}]
scan.telegram=lambda t:sent.append(t)
class FDT(datetime):
    H=8
    @classmethod
    def now(cls,tz=None): return datetime(2026,12,17,cls.H,11,tzinfo=ZoneInfo("Europe/Rome"))
scan.datetime=FDT
sys.argv=['scan.py','--mattina']
FDT.H=7;scan.mattina_main();print('alle 7 a Roma -> messaggi:',len(sent))
FDT.H=8;scan.mattina_main();print('alle 8 -> messaggi:',len(sent));print(sent[0] if sent else '')
scan.mattina_main();print('seconda esecuzione stesso giorno -> messaggi:',len(sent),'(atteso 1)')
sys.argv.append('--force');scan.mattina_main();print('con --force -> messaggi:',len(sent),'(atteso 2)')
ok=len(sent)==2 and ('alerts','state') in docs and len(puts)==1 and 'OLD' not in sent[0] and 'ITX.MC' in sent[0] and 'BTP 3%' in sent[0]
print('RISULTATO:','TUTTO OK' if ok else 'PROBLEMA'); sys.exit(0 if ok else 1)
