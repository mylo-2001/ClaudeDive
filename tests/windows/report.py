"""/doctor report holds nothing of the person."""
import sys,re,tempfile,os; from pathlib import Path; sys.path.insert(0,sys.argv[1]); sys.argv=['x']
import report,doctor
bad=0
def ok(n,g,m=''):
    global bad; print('ok   ' if g else 'WRONG',n,'' if g else m); bad+=not g
S=['maria.papadopoulou@example.com','C:\\Users\\Maria\\secret plan.docx','sk-ant-api03-'+'abcdefghijklmnop1234','Maria','Papadopoulou','hunter2','4111 1111 1111 1111']
L=[f'12-31 10:00:0{i} FELL ValueError: could not open {x} at voice.py:12' for i,x in enumerate(S)]
L+=['12-31 10:01:00 FELL Maria_Papadopoulou: x at voice.py:3','12-31 10:01:00 FELL KeyError: x at Maria.py:3','12-31 10:01:00 FELL KeyError: at voice.py:99999999','FELL OSError: x at brain.py:7 Maria','12-31 heard: my password is hunter2']
t=report.page('1.9.0','el',[('ok','files'),('bad','microphone'),('strange','x')],L); print(t)
ok('nothing personal in it',not [x for x in S+[Path.home().name] if x.lower() in t.lower()],[x for x in S if x.lower() in t.lower()])
ok('own errors are counted','ValueError at voice.py:12, 7 times' in t); ok('an unknown kind has no name','another error' in t); ok('a file that is not ours has no name','- KeyError, ' in t or '- KeyError, 1' in t,t)
ok('language only two letters','other' in report.page('1','Maria',[],None)); ok('no log says so','not kept' in report.page('1','en',[],None))
d=Path(tempfile.mkdtemp()); a=report.write(t,d/'n'); b=report.write(t,d/'n'); ok('never over an older one',a!=b and a.exists() and b.exists())
for x,y in(('report',1),('αναφορά',1),('Anafora',1),('the camera does not open',0),('report the bug to anthropic',0),('',0)): ok(f'asked {x!r}',report.asked(x)==bool(y))
names=[]; found=doctor.examine(lambda a,b:b,names); ok('a word for every check',len(names)==len(found)==len([x for x in names if x[1] in('settings','files','parts','Claude Code','signed in','speech files','microphone','camera','sudden ends','stuck in a job','jobs that did not work')]),names)
real=report.page('1.9.0','en',names,L); print(real); home=os.path.expanduser('~'); ok('the real one holds no user name',Path(home).name.lower() not in real.lower() and not re.search(r'[\\/@]',real.replace('Claude Code','')))
print('wrong:',bad)
sys.exit(bool(bad))
