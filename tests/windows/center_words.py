"""Which sentences open the Control Center."""
import sys,time,types; sys.path.insert(0,sys.argv[1]); sys.argv=['x']
import commands,update
bad=0
def ok(n,g,m=''):
    global bad; print('ok   ' if g else 'WRONG',n,'' if g else m); bad+=not g
def name(t):
    try: r=commands.parse(t)
    except Exception as e: return repr(e)
    return r[0] if r else None
for t in ('/control','/κέντρο','άνοιξε το κέντρο ελέγχου','δείξε μου το κέντρο ελέγχου','anoikse to kentro elegxou','open the control center','show me the control centre','control center'): ok('opens: '+t,name(t)=='control',name(t))
for t in ('open the control panel of windows','άνοιξε τον πίνακα ελέγχου','έλεγξε το κέντρο της Αθήνας','write about the control center of the airport','βρες το κέντρο υγείας','control the volume'): ok('does not: '+t,name(t)!='control',name(t))
ok('/doctor stays doctor',name('/doctor')=='doctor',name('/doctor'))
print([n for n in dir(update) if not n.startswith('__')]); import inspect; print(inspect.getsource(update.look))
print('wrong:',bad)
sys.exit(bool(bad))
