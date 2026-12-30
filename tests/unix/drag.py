"""Does what a file manager does when a file is dropped on a window: python drag.py WINDOW ADDRESS (X11, XDND)."""
import sys
import time

from Xlib import X, Xatom, display, protocol

d = display.Display()
to, uri, a = d.create_resource_object("window", int(sys.argv[1])), sys.argv[2], d.intern_atom
me = d.screen().root.create_window(0, 0, 10, 10, 0, X.CopyFromParent)
me.set_selection_owner(a("XdndSelection"), X.CurrentTime)
aware = to.get_full_property(a("XdndAware"), Xatom.ATOM)
print("aware", list(aware.value) if aware else None)
send = lambda name, *x: (to.send_event(protocol.event.ClientMessage(window=to, client_type=a(name), data=(32, (me.id, *x)))), d.flush())
send("XdndEnter", 5 << 24, a("text/uri-list"), 0, 0)
send("XdndPosition", 0, 330 << 16 | 330, X.CurrentTime, a("XdndActionCopy"))
end = time.time() + 7
while time.time() < end:
    if not d.pending_events():
        time.sleep(.01)
        continue
    e = d.next_event()
    if e.type == X.ClientMessage and d.get_atom_name(e.client_type) == "XdndStatus":
        print("taken", "yes" if e.data[1][1] & 1 else "no")
        send("XdndDrop", 0, X.CurrentTime, 0, 0)
    elif e.type == X.SelectionRequest:
        e.requestor.change_property(e.property, e.target, 8, (uri + "\r\n").encode())
        e.requestor.send_event(protocol.event.SelectionNotify(time=e.time, requestor=e.requestor, selection=e.selection, target=e.target, property=e.property))
        d.flush()
    elif e.type == X.ClientMessage and d.get_atom_name(e.client_type) == "XdndFinished":
        print("finished", "yes" if e.data[1][1] & 1 else "no")
        break
