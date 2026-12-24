# Testing ClaudeDive

Load this before testing a change or when the person says that something still does not work.

1. **Which copy runs?** Compare the start time of the `voice.py` process with the time of the changed files. A fix counts
   only when the running copy has it. Try every instruction for the person (close, reopen) once, in the creature and in
   the button mode.
2. **What failed?** Read `results.txt` and `stuck.txt` in the state folder before looking for a new fault.
3. **Judge by the target.** Read the result from the program: its document (COM), its text box, a picture. ClaudeDive said
   "drawn" when one line was there.
4. **Each path alone.** For an action with a fallback, run the main path with the fallback off, with the window shown,
   covered and minimised.
5. **Unknown and old programs.** Keep one small program it has never seen, with a nested menu and a text field, on a scaled
   screen. Modern programs hide faults of menus and of picture size.
6. **Real programs.** Word, Excel, PowerPoint, Notepad, Paint, one mail as a draft. Made-up windows did not show the
   start screens, loading pictures and decimal commas.
7. **Input speed.** Try a change in at least three kinds of text box. Several letters per call worked in Word and wrote
   "ααααα" in Notepad.
8. **A long run.** Twenty mixed jobs in one process with a limit per step that prints all stacks. A new window or thread
   froze the program only at the sixth job.
9. **Prompt changes.** Old and new version on the same cases; errors counted apart from answers.
10. **Hidden windows in a picture.** Exactly zero leaked pixels, and look at the picture.
11. **Beside the person's copy.** Own state folder, no use of its lock, mouse and keyboard blocked unless the test is about
    them. Afterwards check that their copy still runs. Close only documents the test made.
