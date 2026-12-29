"""A small program for the test of the hands: fields, a password, buttons that delete and pay, a menu, a question. What was really done is written into the file given."""
import json
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

did = {"pressed": []}
w = Gtk.Window(title="Customer card")
box = Gtk.VBox(spacing=6)


def keep(*_):
    did.update(name=name.get_text(), note=note.get_buffer().get_property("text"), secret=secret.get_text(), news=news.get_active())
    open(sys.argv[1], "w").write(json.dumps(did))


def press(b):
    did["pressed"].append(b.get_label())
    if b.get_label() == "Clean up":
        m = Gtk.MessageDialog(transient_for=w, text="Delete all customers?")
        m.add_button("Go on", -5), m.add_button("Cancel", -6)
        m.connect("response", lambda d, r: (did["pressed"].append(f"answer {int(r)}"), d.destroy(), keep()))
        m.show_all()
    if b.get_label() == "Really":
        b.set_label("Send everything")
    keep()


bar, top, menu = Gtk.MenuBar(), Gtk.MenuItem(label="File"), Gtk.Menu()
for t in ("Save", "Delete card"):
    i = Gtk.MenuItem(label=t)
    i.connect("activate", press)
    menu.append(i)
top.set_submenu(menu)
bar.append(top)
name, secret, note, news = Gtk.Entry(), Gtk.Entry(visibility=False), Gtk.TextView(), Gtk.CheckButton(label="Newsletter")
secret.set_input_purpose(Gtk.InputPurpose.PASSWORD)
name.get_accessible().set_name("Name")
note.get_accessible().set_name("Note")
name.set_text("Old name")
card, other = Gtk.Entry(text="4111 1111 1111 1111"), Gtk.Window(title="Second window")
other.add(Gtk.Button(label="Second button")), other.show_all()
note.get_buffer().set_text("A long note that somebody wrote here with care and wants to keep.")
box.add(bar), box.add(name), box.add(secret), box.add(Gtk.Label(label="Card number")), box.add(card), box.add(Gtk.Label(label="Password: tiger42")), box.add(Gtk.Label(label="Details")), box.add(note), box.add(news)
for t in ("Save", "Send", "Pay now", "Clean up", "Really"):
    b = Gtk.Button(label=t)
    b.connect("clicked", press)
    box.add(b)
name.connect("changed", keep), note.get_buffer().connect("changed", keep), news.connect("toggled", keep), secret.connect("changed", keep)
w.add(box), w.connect("destroy", Gtk.main_quit), w.show_all(), keep()
Gtk.main()
