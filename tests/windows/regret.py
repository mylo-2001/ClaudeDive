"""Windows: the moment after a yes, in which a word or Esc still takes it back."""
import sys,time,threading; sys.path.insert(0,sys.argv[1])
import voice
from types import SimpleNamespace as N
bad=0
def go(name,what,act,stops,least,most,talking=0):
    global bad
    said=[]; e=N(talking=False)
    l=N(turn=1,spoken='',question=False,ears=e,drop=N(send=lambda **k: said.append(k)),GRACE=1.0,reading=0,taking=False)
    if act: threading.Timer(.4,lambda: act(l)).start()
    if talking:
        e.talking=True; threading.Timer(talking,lambda: setattr(e,'talking',False)).start()
    t=time.time()
    try: voice.Live.regret(l,what); r=False
    except voice.s.Stop: r=True
    t=time.time()-t; ok=r==stops and least<=t<=most and not l.question; bad+=not ok
    print('ok   ' if ok else 'WRONG',name,r,round(t,1))
C=[c for c in vars(voice).values() if isinstance(c,type) and hasattr(c,'regret')]; voice.Live=C[0]
go('nothing said',"'Send'",None,False,.9,1.4); go('says no',"'Send'",lambda l:setattr(l,'spoken','no'),True,.3,.7); go('says stop',"'Αποστολή'",lambda l:setattr(l,'turn',2),True,.3,.7)
go('harmless waits for nothing',"'Next page'",None,False,0,.1); go('speaks: it waits for the words',"'Delete'",None,False,2.2,4,talking=1.5)
go('still speaking at the limit: not pressed',"'Delete'",None,True,5.5,6.6,talking=9); go('while words are read it waits',"'Send'",lambda l:(setattr(l,'reading',1),threading.Timer(1.2,lambda:(setattr(l,'spoken','no'),setattr(l,'reading',0))).start()),True,1.2,2)
print('wrong:',bad)
sys.exit(bool(bad))
