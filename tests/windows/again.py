"""A job that was cut goes on, and a finished one is done again only when asked."""
import sys,time,types; sys.path.insert(0,sys.argv[1]); sys.argv=['x']
import retry,proof,commands,today,re
bad=0
def ok(n,g,m=''):
    global bad; print('ok   ' if g else 'WRONG',n,'' if g else m); bad+=not g
ok('do it again',[retry.again(x) for x in ("κάν' το 3 ξανά","ξανακάνε το 3","do 3 again","repeat 12","redo 4","κάν' το ξανά","do it again","κάνε το πάλι")]==[3,3,3,12,4,0,0,0],[retry.again(x) for x in ("κάν' το 3 ξανά","ξανακάνε το 3","do 3 again","repeat 12","redo 4","κάν' το ξανά","do it again","κάνε το πάλι")])
ok('other sentences are left alone',not [x for x in ("άνοιξε ξανά το Spotify","play it again Sam","κάνε 3 φορές το ίδιο","run the tests again","do 3 push ups and again 5","κάνε μια αφίσα","repeat after me hello") if retry.again(x) is not None],[(x,retry.again(x)) for x in ("άνοιξε ξανά το Spotify","play it again Sam","κάνε 3 φορές το ίδιο","run the tests again","do 3 push ups and again 5","repeat after me hello")])
ok('as commands',commands.parse("κάν' το 3 ξανά")==('history','3 again') and commands.parse("do it again")==('history','0 again') and commands.parse('/history 3 again')==('history','3 again'),(commands.parse("κάν' το 3 ξανά"),commands.parse('/history 3 again')))
ok('go on',all(retry.fits(('g',[],set(),time.time()),x) for x in ('συνέχισε','continue','κάνε τα υπόλοιπα','keep going')) and not retry.fits(('g',[],set(),time.time()-4000),'continue') and not retry.fits(None,'continue'))
P=proof.Proof(); L=lambda s,**f:{'shape':s,'fields':f,'windows':{}}
P.before({'click':'A'},L(1)); P.after({'click':'A'},L(1),L(2)); P.after({'click':'Save'},L(2),L(2),name='Save',kind='Button',once=True); P.after({'type':'hi'},L(2,x=''),L(3,x='hi'),'x','Name','Edit'); print(P.report.words())
ok('the report',P.report.good==2 and P.report.blind==['Save'])
P2=proof.Proof(); P2.after({'click':'A'},L(1),L(2)); ok('one small step says nothing',P2.report.words()=='')
r=retry.Report(); r.missed('sk-ant-api03-'+'a'*40); r.missed('B'); ok('a secret name is not told','aaaa' not in r.words() and 'B' in r.words(),r.words())
class Live:
    keep={}; past={}; way=[]; turn=1; did=[]
    def __init__(s): s.asked=[]; s.sent=[]; s.brain=types.SimpleNamespace(job=[('x',None)],proof=P); s.hand=types.SimpleNamespace(submit=lambda *a:s.sent.append(a[1:]))
    def allowed(s,n): return True
    def save(s): pass
    def answer(s,t,hold=0): s.told=t
    def sure(s,k,w,a): s.asked.append((k,w)); return s.yes
    def do(s): pass
def order(t): return 'ask',t
l=Live(); long='write the numbers of the sales of this week into the sheet and make a chart of them, then close everything'
today.note(l,'ask',long); x=l.keep['did'][-1]; ok('kept whole, with what was checked',x['whole']==long and 'Save' in x['seen'],x)
today.history(l,'1'); ok('the entry shows both',long in l.told and 'Save' in l.told,l.told); print(l.told)
l.yes=False
try: today.history(l,'1 again'); r='went'
except today.s.Stop: r='stopped'
ok('without a yes nothing',r=='stopped' and not l.sent and l.asked[-1]==('redo',long))
l.yes=True; today.history(l,'1 ξανά'); ok('with a yes the whole sentence',l.sent[-1][1:4]==('ask',long,long),l.sent)
today.note(l,'ask','my password is hunter22 and then a lot more words so that it gets longer than the eighty letters of the list'); ok('a secret is not kept',len(l.keep['did'])==1)
print('wrong:',bad)
sys.exit(bool(bad))
