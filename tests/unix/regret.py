"""Linux and Mac: the moment after a yes, in which a word still takes it back."""
import sys,time,threading; sys.path.insert(0,sys.argv[1]); sys.argv=['x']
import unix,numpy as np
from types import SimpleNamespace as N
bad=0
def go(name,text,act,want,least,most):
    global bad
    a=unix.App.__new__(unix.App); a.GRACE=1.0; a.waves=N(pet=lambda **k:None); unix.server.JOBS.clear(); unix.server.JOBS['1']={'state':'works'}
    if act: threading.Timer(.4,lambda: act(a)).start()
    t=time.time(); r=a.regret(text); t=time.time()-t; ok=r==want and least<=t<=most and not a.grace; bad+=not ok
    print('ok   ' if ok else 'WRONG',name,r,round(t,1))
def talk(a,n=20):
    q=np.full(480,20,np.int16); l=np.full(480,4000,np.int16); a.level_(q)
    for _ in range(n): a.level_(l); time.sleep(.03)
go('nothing said','Shall I press “Send”?',None,True,.9,1.4); go('no','Shall I press “Send”?',lambda a:a.back_('όχι'),False,.3,.7); go('a word that is not clear','Να πατήσω «Αποστολή»;',lambda a:a.back_('ποχι ρε'),False,.3,.7)
go('yes again','Shall I press “Send”?',lambda a:a.back_('Ναι!'),True,.9,1.4); go('job stopped','Shall I press “Send”?',lambda a:unix.server.JOBS['1'].update(state='stopped'),False,.3,.7); go('harmless','Shall I press “Next”?',None,True,0,.1)
go('speaks, then it is read as no','Shall I press “Delete”?',lambda a:(talk(a),setattr(a,'reading',True),time.sleep(.5),a.back_('no wait'),setattr(a,'reading',False)),False,1,2.6)
go('speaks without end: not pressed','Shall I press “Delete”?',lambda a:talk(a,260),False,6.5,7.6)
print('wrong:',bad)
sys.exit(bool(bad))
