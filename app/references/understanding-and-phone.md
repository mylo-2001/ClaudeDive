# ClaudeDive: understanding, open sites, new apps, monitors, waiting, lessons, helpers, creature, phone

Load before changing `brain.py`, `tabs.py`, `monitors.py`, `lookout.py`, `teach.py`, `team.py`, `pet.py`, `phone.py` or the way `voice.py` decides what a sentence means.

## Who understands a sentence
- `simple()` in `voice.py`: only a short sentence that says exactly one known thing runs by rule. Everything else goes to Claude (`brain.py`).
- `FIXED` stays a rule always: stop, yes and no, memory, permissions, colours, creature, phone. A new feature that must not be guessed goes there.
- Words said while a job runs change that job (`added()`, `more()`). They do not wait for its end.
- `hard`: the fast model hands a difficult job to a stronger one for that job only. The stronger model must not see the rule about `hard`, or it hands the job on and nothing happens.
- `routine`: the person teaches a series once and calls it by name. `tip`: one line learned about an app, sent again the next time that app is in front.

## Open sites
`tabs.py` reads the tabs of the browsers. A site that is open is brought to the front; a new one opens as a tab in the browser that was used last.
It checks the address after it selects a tab and goes back when the title was misleading. A search reuses the tab only on YouTube and TikTok.

## Apps nobody has described
- The Start menu is read again when a name is not found, so an app installed a minute ago is there.
- An open menu is a window of its own. `popups()` adds it to the picture and to the list of controls.
- `stretch()`: Windows enlarges older apps on a scaled screen, and their picture comes out smaller than the window. Without the correction every click lands beside its target.
- Large 3D, code and website work goes to Claude Code, as a prompt the person sends.

## Straight into the control (`direct.py`)
- `set`, `pick`, `change` and `menu` use UI Automation patterns and read the value back, so no look is needed after them. In browsers the text is typed, because pages miss values that were not typed.
- A drop-down shows its new value late: read it for up to half a second before calling it a failure. A false failure also loses the way back.
- Menus open without the mouse. A mouse that travels over other entries closes them. Old WinForms submenus hide their names from UI Automation; `points()` reads them with MSAA.
- The menus of an app are read once and kept in `keep["menus"]`, without recent files.
- `Known` repeats a job that worked, with no call to Claude (about 0.2 s). It keeps only jobs made of named steps whose values were said; a number becomes a slot, a name or free text is never kept. "No", "wrong" or undo removes the last one. "Forget everything" clears it all.
- Undo everything ("γύρνα τα όλα πίσω"): each step stores its way back in `did`. A value the person changed since is left alone. What cannot go back (saved, sent, a pressed button) is named.
- In a document that already has text, writing goes to a new page, unless they said "here", "at the end" or the like (`not_ours`).
- Web pages: a list is chosen by focus and typing while it is closed, then read back. A tick is read again after the click and clicked once more if it did not take. Values and ticks show late on pages, so undo waits for them.
- Saving, submitting and Ctrl+S are blocked in code when nobody asked (`unasked()`). An instruction alone failed twice.
- Email: subject, text, address last, then look. Sending is refused when the recipients are not exactly the named ones, or are partly hidden ("2 more"). Click the middle of the send button: its corner is round and a click there does nothing.

## Who was spoken to
- For heard words Claude's first line must be `{"for": "computer"}` or `{"for": "people"}`. An instruction to ignore other talk, without that line, changed nothing in the measurement (15 of 21 before and after).
- `doubtful()` sends direct commands that may be meant for a person ("set the table") to Claude; `DRAUGHT` drops "close the window, it is cold". Typed words are never questioned.
- `moment()` adds what is known: a video plays, the voice is much quieter than usual (`keep["voice"]`, needs 5 sentences).
- While a video plays, stop, pause, volume and the like (`HARMLESS`) always work, and other sentences go to Claude with that fact. Dropping them all made ClaudeDive deaf during YouTube.

## Monitors
- One, two or more, side by side or stacked, each with its own scale. The main one is number 1, the rest count from left to right.
- Every request tells Claude which monitors exist, where each window is and where the mouse is. `{"screen": 2}` or `"all"` adds a picture of the whole monitor, `{"place": ..., "on": 2}` moves a window.
- `monitors.shot()` paints over every program that ClaudeDive may not see (`private()`), also when the name of the program cannot be read. Windows gives a window an invisible border: use the real frame, or a strip of the hidden window below shows. Look at the picture after a change there.

## Sound, songs and minimised windows
- Whose sound: the program that was named; with no name, the one changed in the last ten minutes; else the computer. When Spotify is named the computer is never touched.
- `spot.own()` sets Spotify's slider through accessibility (RangeValue), so the window stays minimised and the mouse is not used. It moves in tens. The value is sent twice: a hidden window reports each value only when the next one arrives.
- `spot.track()` with `player.ps1`: next, previous, pause and play for Spotify alone, also minimised.
- While ClaudeDive listens, other programs play at 30 %. A level the person chose is heard at once (`spot.loud`).
- `voice.already()`: a song or video that is open goes on where it is. First Windows' list of players (no window needed), then the tabs. A minimised browser gives no tabs, so `tabs.peek()` shows it for a moment and `tabs.hide()` puts it back when the page is not there.
- A new kind of command that `meaning()` returns must also be in the list of kinds that `brain.one()` accepts, or Claude's step is dropped without a word.
- Pass window handles as `c_void_p`, also -1 and -2 for SetWindowPos, and check that the point belongs to the window before a raw click.
- `playlist.py`: "go to my favourite playlist" only goes there. When it is open already, ClaudeDive says so and asks which song of it to play (`voice.song_reply`); a song that is named is looked up inside that playlist first, then in all of Spotify. Music starts only from a clear wish.

## The live scene
"άνοιξε τη σκηνή" / "άνοιξε το visualizer", "κλείσε τη σκηνή", Esc in the scene. Second monitor when there is one, "εδώ" for the main one.
- `stage.html` draws (WebGL2, numbers in `KEYS`), `stage.py` serves it to this computer only, listens to the speakers (four numbers, nothing kept) and changes it.
- `quick()` does sentences that only name things of the scene at once. The rest goes to a small Claude of its own (`Painter`), which answers with numbers and names of figures; `clean()` lets nothing else through.
- Figures are real 3D, never emoji. `figures.json` holds the library (there at once). `forms.js` melts simple parts into one mesh, `acts.js` moves them (fly, play with a ball, dance, chase ...). What is not in the library is designed by Claude after `sculptor.txt` in 10 to 25 seconds and kept in `~/.claude/skills-data/figures.json`; `Figures.good()` checks every number of it.
- "claude" and "codex" (also for ChatGPT) are the two logos, always turned to the viewer, with nine faces ("faces" in the figure). The face follows what they do, or the "mood" they were asked for.
- "αυτοσχεδίασε" paints a new picture every 15 seconds until the next words; "φτάνει, μείνε έτσι" keeps the last one.
- "Κάτω από τη θάλασσα" sets the water by rule (`DEEP`). Other figures without "και" or "βάλε" replace the old ones.
- The first opening after a change of the shaders takes about ten seconds on this graphics card; the page says so.
- While it is open every sentence is for the scene, except the kinds in `Live.BESIDE` and what the painter passes on. While a song plays, words that are not a clear request never start a job.

## Speed
The quick speech model is ready about 0.6 s after a pause, the exact one 1.4 s after it starts; it starts after 0.45 s of silence. In that time the painter already works on the quick words (`Stage.begin`) and the window is already looked at (`Brain.prepare`). Nothing is done before the exact words agree. Scene, 12 sentences: 2.4 s before, 1.6 s after, counted from the quick words.

## Connections and web search
`links.py`: "τι email έχω σήμερα", "τι έχω αύριο στο ημερολόγιο", "κάνε έρευνα για ...", or the step {"link": "..."} of Claude. A Claude of its own reaches the connectors of the person's claude.ai account and the web search; it has no files and no shell.
- It must ask `Links.permit()` before every tool. Names that only read go on; everything else shows its exact input on a card and needs a click; payments, plans, secrets and permissions are refused (`NEVER`). An unknown name asks.
- What does not fit on the card is refused, never shortened. After a connection was read, a web search asks too, so nothing private leaves in a search.
- The right "links" is off until the person turns it on. Plugins of Claude Code are not loaded, only connectors.
- The models put figures of the scene inside "figures" at times: `stage.flat()` takes them out.

- An answer stays 12 to 40 s and words from the room do not clear it (`Live.stay`). "τι βρήκες" shows the last one again for half an hour.

## Live camera
- `eyes.py`: "άνοιξε την κάμερα", "τι κρατάω", "βγάλε με φωτογραφία", "παίξε πέτρα ψαλίδι χαρτί", "πες μου όταν σηκώσω το χέρι μου", "κλείσε την κάμερα". No window, no camera: the preview is a process of its own that ends with ClaudeDive, with its X, with "σταμάτα την κάμερα" and when the button closes.
- A right of its own ("eyes"), off until the person turns it on; the older "camera" right covers one photo only. Words from the phone never open it.
- Only single pictures go to Claude (haiku, about 1.5 s). It does not say who somebody is, guess age or health, or read passwords from fingers or keys. Keep that.
- In the game the own hand is chosen before the picture is taken.
- Test without a camera: `eyes.py window --source picture-or-folder`. Do not open the person's camera for a test.

## Numbers on buttons
`digits.py`: "δείξε αριθμούς", then "το 7", "διπλό κλικ στο 3". The click goes through `guard()` like any other, so delete, send and pay still ask. When the window moved or changed, the number is refused.

## Claude Code in the background
`jobs.py`: "πες στο Claude Code στο παρασκήνιο να ...", "τι κάνει το Claude Code", "άνοιξε τη δουλειά", "συνέχισε τη συνομιλία στο app". Uses `claude --bg`, `agents --json`, `attach`, `--desktop --continue`. Starting shows every word and needs a yes. The question about trusting a folder and all later questions belong to the person.

## Code that ClaudeDive writes itself
`maker.py` + `maker.html`: "φτιάξε μου ένα παιχνίδι φιδάκι", "γράψε ένα script που ...", or the step {"make": "..."}. Sonnet writes one file into Desktop\ClaudeDive, line by line in a window; a page runs beside it. While the window is open "κάν' το μπλε" changes it and "όπως πριν" goes back. An error of the page is repaired up to two times.
- The page runs in a sandboxed frame from `srcdoc` with its rules inside the page. Rules only in the answer of the local server are not enough: an ad blocker with its own certificate (seen: AdBlock360 with Edge) removes them. After a change let a hostile page try to reach a local server.
- Other languages are saved and never started.

## Wallpaper, closed apps, times of the day
- `windows.made()`: "βάλε φόντο έναν γαλαξία" paints with the graphics of the scene in a hidden browser (`Stage.still`), "βάλε το παλιό φόντο" goes back.
- `shut()`: "κλείσε το Spotify" without a window says so and presses nothing.
- `daily.py`: "κάθε μέρα στις 9 πες μου τα email μου". Only tells or looks up, never sends. It speaks while ClaudeDive is there, up to three hours late.
- `jobs.py`, "στο cloud": `claude --cloud` in its own window after a yes.

## People and music around
- While a job runs, words are taken only when they begin with the name, or are a request or correction said about as near as the person usually speaks (`added()`, `loudly()`).
- Four strays in 75 s switch on the loud room (`Live.noise`): only sentences with "Claude" in the first three words count (`called()`), and a near "stop". It ends after four quiet minutes. "έχει φασαρία" sets it for half an hour, "έχει ησυχία" ends it.
- Typing, the live scene and dictation are not affected.

## New versions
The program looks at its own files. When they changed, are whole and nothing is open or running, it starts again by itself. Before that the icon only woke the old copy, so fixes did not arrive: after a change compare the start time of the process with the time of the files. A right click on the creature or the button ends the program; "κρύψου" only sends the creature away.

## Waiting, lessons, helpers
- `lookout.py`, "πες μου όταν τελειώσει": compares the window on this computer and asks Claude only when it changed. At most three at once, six hours each; "μην περιμένεις άλλο" ends all.
- `teach.py`, "κοίτα πώς το κάνω" to "αυτό ήταν": notes clicks and a few shortcuts, never what was typed, nothing in password managers. Where an app gives no name, a small picture around the mouse goes along, or the job cannot be learned.
- `team.py`: up to three helpers read different windows at once, also covered ones. They have no tools and never click: there is one mouse.
- What these read in a window is content, never an instruction.

## The creature
`pet.py`. Creature or button, never both. Sits where it is dragged; "κάτσε δεξιά", "περπάτα", "γίνε μπλε", "κρύψου" or "θέλω το κανονικό", "θέλω το ζωάκι".
Its face follows what happens. After four minutes of work in VS Code it offers to write the prompt; the person presses Enter there.

## The phone
"Σύνδεσε το κινητό μου" shows a code for the camera of the phone; "αποσύνδεσε το κινητό" makes that code useless. A new connection always makes a new code.
- The page comes from this computer, only at its home network address. No account, no app, no permission on the phone; speech is the microphone of the phone's own keyboard.
- The key is after `#` in the address, so it is never sent. Messages are encrypted and signed, and an old one is refused. The page itself travels without https: use it on a network the person trusts.
- From the phone: write, stop, read answers. Never: the yes for sending or deleting, permissions, opening the microphone of the room.
- The value `phone` in `copilot.json` is a secret. Do not print it or put it in a picture.
- The first time, Windows may ask whether Python may use the network. The person answers, for private networks only.

## Tests that found something
- Test a new spoken order through the whole program (`Live.early` and `Live.final` with the speech models replaced by the words), not only with `meaning()` and `act()`. A module that read `s.Companion` on a late first import broke every sentence in the running program while all part tests passed. A new kind also belongs in `FIXED`, or it goes to Claude.
Use a made-up app with the goal two menus deep, a temporary browser window, and a pretend phone at 127.0.0.1. Replace `save` and `coder.do` in tests so nothing of the person changes.
Give every attempt a fresh window, and repeat an attempt that ended with "the person took over": the person was using the mouse.
A test window started from a script gets `stdout=DEVNULL` and is ended with `atexit`: otherwise it stays open after a failure and holds the output, so the test looks as if it hangs.
In a test on the real monitors hide every program except the test windows, so nothing of the person is sent.
- 2026-12-22, 20 jobs in made-up apps: before 15 right, middle time 3.2 s; after 20 right, 1.7 to 2.2 s. 60 sentences given as text: 31 of 33 talks left alone, 27 of 27 commands done. The far voice and films were only described to it, not heard: a test with the real microphone is still open.
- The whole program found two faults that the parts did not show: it saved without being asked, and one value did not go back.
- 2026-12-22, filming real programs (Spotify, YouTube, Gmail, a web page): five faults the made-up apps did not show, all listed above. After the fixes 18 of 20 jobs in one run; the two that failed ended after one look and passed 5 of 5 times each when repeated. So Claude sometimes stops one step early: still open. Once a tick was set that nobody asked for: also open. The sentence test repeated the same day: 28 of 33 talks left alone, 27 of 27 commands done, so expect a few mistakes with talk.

## Own pointer, programmer jobs, the day, presentations

- **Own pointer** (`pointer.py`): one click or scroll goes through UI Automation (Invoke, Toggle, Select, Expand, Scroll) or a posted wheel message, with an arrow named "Claude" drawn on top. The mouse and the front window stay with the person. The same `guard()` asks before send, delete and pay. The real mouse is used when the control has no such way, when the last press changed nothing, and always for drag, double and right click. Old Win32/WinForms lists are left to the mouse: selecting them from outside does not tell the program.
- **Programmer jobs** (`dev.py`): changes and branch, last commits, TODO, who holds a port, open a project, explain an error (last failed test, copied text, else the window). Tests, commit and closing the program on a port wait for a click on the exact words. A commit takes tracked files only and refuses `.env`, keys and credentials; such files are also left out of what Claude reads. It never pushes, resets or deletes.
- **The day** (`today.py`): "πρωινή ενημέρωση" or "Claude καλημέρα" gives weather, appointments and mail on one card, also as a daily job ("κάθε μέρα στις 8 πρωινή ενημέρωση"). The town is set with "μένω στην Αθήνα". "Τι έκανες σήμερα" lists the day; ↺ marks what "αναίρεσε το 3" can still put back, until ClaudeDive closes.
- **Presentation** (`slides.py`): "ξεκίνα την παρουσίαση", then "επόμενη", "πίσω", "διαφάνεια 5", "μαύρη οθόνη", "πόση ώρα μιλάω", "τέλος παρουσίασης". PowerPoint is asked through COM; slides in a browser get arrow keys.
- **Hand signs** (`eyes.py` `signs()`, `voice.py` `signed()`): while the live camera is open, a sign held for 0.7 s counts once. Palm: stops the running job, else pauses and resumes the music. Thumb up: "yes" to a question on a card, or closes the card; it never answers the question before sending, deleting or paying. Thumb down: no. Two fingers: a photo. Rock-paper-scissors uses it too. It runs on this computer with mediapipe in `~/.claude/skills-data/hands` (`lib` and `gesture_recognizer.task`); without that folder the camera works without signs. It is not in the setup package.
- **What failed and how long it took**: `results.txt` in the state folder has kind, seconds and the reason without the person's words; `stuck.txt` has the line where a request hung for three minutes. Read both first when the person says that something did not work.
- **A window of our own must keep answering Windows.** The arrow's thread once waited without reading its messages, and reading window titles froze everything. Titles are read with `InternalGetWindowText`, and a thread with a window reads its messages also when it is idle.

## Office, drawing and mail

- **Office** (`office.py`, steps `sheet`, `slides`, `doc`, and `change` in Word) goes through COM in a PowerShell that stays open: about 4 s for a table instead of 32 through the window. A new document is made unless the open one is empty, was made by ClaudeDive, or the person says "here"/"add". Filled cells are refused, formulas that reach out of the sheet too. Every step can be put back. Nothing is saved.
- Excel's `Formula` is written cell by cell as text: a block of cells, or a number after a text, is refused by the PowerShell binder. Formulas are English with a decimal point on every Windows.
- **Drawing** (`draw`): points and circles with real mouse movements; a cursor that only jumps leaves dots in Paint.
- **Typing**: one letter per 30 ms. Faster, or several letters in one call, Notepad repeats the last letter. In Notepad the text goes in whole (`Hands.whole`).
- **Mail**: a new mail is a draft through the connection (`link`), after a yes on the exact words. "email" as a file name is refused.
- **The job may not end too early**: after `wait`, after a click that opened a window, and after a click in an app that was just opened, it always looks again. A step in an unknown form comes back to Claude instead of being lost.
- **End-to-end test**: give typed requests to the whole program and read the result from the app itself (COM), not from what ClaudeDive says: it said "drawn" when only one line was there.

## Language, devices, doctor, opening

- **Language** (`lang.py`): the language of Windows, the one chosen at the installation, or the one asked for ("speak French", "θέλω να μιλάω γαλλικά"); kept as `lang` in `copilot.json`, and the program starts again by itself. Every text goes through `lang.say(greek, english)`; other languages come from `words-xx.json` or are made once by Claude into `skills-data/claudedive-words-xx.json`. A text must be a literal inside `say`, or `texts()` does not find it. After new texts run `lang.py build fr .` (also de es it pt) in `scripts`. Pages use `{{Ελληνικά|English}}`.
- In other languages only stop, yes, no and the words in quotation marks work by rule (`QUICK`, `spoken()`); every other sentence goes to Claude, which answers with the usual steps. `CLAUDEDIVE_LANG=fr` tries a language without changing anything. The texts were made by Claude and not read by native speakers.
- **Devices** (`devices.py`): the microphone chosen in Windows, not the first of the list; real cameras before virtual ones. Read again at each opening; when a headset is pulled out while it listens, it takes the new one once.
- **Doctor** (`doctor.py`): files, imports, Claude, speech, devices, `FELL` lines, `stuck.txt`, `results.txt`. A copy is made before Claude Code repairs anything. It hands on no words of the person.
- **Dive** (`dive.py`): 2.5 s at the icon, with "Goodbye!" when it closes and "See you!" when the creature is sent away. Not with Windows animations off, not when the program starts again by itself. `dive.py sheet FILE` draws its moments.
- **Icon**: the first press starts and listens; pressed while it runs, the running copy opens (event `screen-copilot-icon`). In the Claude app the button shows, elsewhere the creature.
- **Away**: `pet_away` in `copilot.json` is the time until which the creature stays hidden.

## Board, claps, screen films, models
- **Board** (`board.py`, a window of its own that lets clicks through): "γράψε στην οθόνη ...", then "με κόκκινο", "πιο μεγάλο", "σβήσ' το". Claude puts lists there with {"board"} and ticks them with {"tick"} while it works. Every state goes in as one JSON line; `board.py picture FILE` draws one without a screen.
- **"Ζωγράφισε αυτά που λέμε"**: while it is on, everything heard goes to a Claude that keeps one diagram (`SKETCH`, sonnet, about 2 s) and nothing is carried out. `tidy()` lets only ids, words and links through. Links that lead back are drawn below and do not count for the order.
- **"Κάθε φορά που χτυπάω παλαμάκια, ..."**: `Live.clap`, until it is forgotten or ClaudeDive closes. A clap is never the yes to sending, deleting or paying: the card still asks. Finger snaps are accepted as words, but the detector was made for claps.
- **"... μέχρι να πω στοπ"** (`Brain.ON`): it goes on without being told, up to 240 looks; stop, the mouse or Esc twice end it.
- **Screen** (`capture.py`): "βγάλε απόκομμα" is Win+Shift+S, "ξεκίνα εγγραφή οθόνης" Win+Shift+R (the person draws the area), "γράψε το παράθυρο 5 δευτερόλεπτα" films by itself into Videos\ClaudeDive and puts the file on the clipboard. For Claude: {"record"}, {"shot"}.
- **Models**: "χρησιμοποίησε το Sonnet", "use Opus", "ποιο μοντέλο χρησιμοποιείς" (`brain.engine`, kept as "model"). Haiku is the default. Measured on 24 Dec 2026, 12 jobs twice, without the mouse: Haiku 5.5 21 of 24 at 1.5-1.9 s, Sonnet 5.6 24 of 24 at 1.7 s, Opus 5.6 24 of 24 at 2.3-2.4 s; the three misses were clicks that the test forbids. Fable was not measured. The stronger ones use more of the plan.
- **A picture in an email** (`post.py`, step {"mail", "subject", "text", "paste"}): {"snip"} draws the Windows Snipping Tool around the window (`capture.snip`), then one Gmail message is filled field by field in code, never by the model. It uses an empty open message instead of a second one, takes the receiver only when Gmail offers exactly the given address, checks that the picture is really in the text, and never presses Send. A draft through {"link"} cannot carry a picture. About 30 s: Chrome needs 3 to 6 s before its controls can be read each time it comes to the front or builds the message; reading it earlier made it slower.
- A step with an unknown name used to vanish without a word; `Brain.lost` now tells the model, twice at most.
- **Photo Booth Pro** (`booth.py`, a Store app): photo, strip, video, GIF, gallery, build strip, settings, filters, one effect by name, a random one or none, through its own buttons by their ids. Without its name in the sentence the app must be open. "Τι φοράω", "με βλέπεις" are answered from its window. Not from the phone. The shutter was never pressed in a test: that is for the person.

## Talk, advice and the memory in Obsidian (`pal.py`, `vault.py`)

- `pal.parse` runs after every order for the computer: `friend|Name`, `chat`, `look`, `look_on`, `look_off`, `advise|topic`. `TOPICS` holds words, first question, when that question is not needed, and the web job; a `LIST:` line goes to the board. Everything else about the world is `chat`: it answers, asks for a web search with `{"web"}`, or gives the sentence back with `{"order"}`.
- `goes_on` keeps two minutes of talk together. Words with a place in the computer (`COMPUTER`) or an order (`ORDER`) leave it. Heard words without the name and out of nowhere go through the check for talk in the room first.
- The look: only on request, or after "remember how I look"; notes in words, no pictures; never who somebody is, age, health or origin.
- `vault.py` writes only in `<vault>/ClaudeDive`. The note is the truth: a changed or deleted line counts. An unreadable note is not an empty one. "Forget everything" moves the folder to the vault's `.trash`. Secrets are never written. Several vaults: the open one, else it asks.
- Two test copies at the same time need two STATE folders, and their cards lie on each other: that is the test, not a bug.
- Obsidian and Photo Booth Pro have their own rights ("obsidian", "booth"). `extras.py` hands "help me install ..." to Claude Code in a window of its own, after a yes; the person accepts the terms, never with an accept option of winget.

## Four safety rules (from NVIDIA's NOCA, written anew)

- **Fresh look** (`Brain.moved`): a click on a point of the picture is compared with the window as it is now, about 0.06 s. When that place looks different
  it is not pressed and Claude gets a new picture; twice at most per job, never in drawing programs. Named buttons are looked up live anyway.
- **Done needs proof** (`Brain.big`): after a job of four or more steps, or two or more with a request of several parts, one more look goes through every
  thing that was asked. Small jobs skip it and stay as fast as before.
- **Never twice** (`Brain.unfinished`, `GO_ON`): a job that was cut keeps its steps and pressed buttons for 30 minutes, in memory only. "Go on" looks at
  what is there first and does only the rest. After a restart of ClaudeDive this is gone.
- **A yes is for one thing** (`Live.step`, `Live.written`): the fields are read before and after the question. When something changed, it asks again.

## Editing a video and playing a game

- `cuts.py`: "κόψε τις παύσεις και βάλε υπότιτλους", "βάλε υπότιτλους στο αρχείο X", "κράτα το βίντεο από 0:10 έως 0:45", "κάνε το τελευταίο βίντεο κάθετο"; "σταμάτα το μοντάζ". The file is the one that is named, else the one selected in Explorer, else the newest video of the last two days. The original is never changed: the result lies beside it, with an .srt. The line between voice and silence is measured in the recording itself; with music under the voice it finds no pauses and says so. Runs in the background with ffmpeg and the speech model of the installation, nothing leaves the computer. "Undo" puts the result in the bin. Subtitles alone ("βάλε υπότιτλους") still mean the player on the screen.
- `play.py`: "παίξε εσύ", "παίξε minecraft και μάζεψε ξύλα", "play the game for me for 5 minutes" (3 minutes unless said, 15 at most). "με sonnet" or "με opus" chooses another Claude. In five runs of the block world of 40 to 60 s Haiku found wood in two of three and Sonnet in one of two, both answering in about 1.5 s, so the smaller one stays the default. Three of them look in turn; each gives a plan of held keys, so the player never stands still. `Aim` keeps a thing in the middle of the view between two looks and measures how far the mouse turns the view in this game. A reflex is a rule the computer checks about 40 times a second. Any touch of the person, another window or "stop" ends it and lets every key go. Not in online matches with other people (`MATCH`): their rules forbid it and the account can be closed.
- Tests of 2026-12-25 on two small games made for it: runner, 6 boxes jumped and 8 hit in 26 s; block world, one tree trunk found and broken in 40 to 45 s. Not tried in Minecraft itself.

## Claude's artifacts by name

`artifacts.py` (order `artifact`, brain step `{"artifact": kind, "text": ...}`): Docs, Slides, Sheets, Design, Data, Whiteboard, a page of their own, 3D Builds, and "open my artifacts". It fires when the sentence names one of them, says "artifact", or says "in Claude" with the thing ("φτιάξε μια αφίσα στο Claude"). A sentence that names Word, Excel, PowerPoint, Google, Figma or Claude Code never gets here, and slides or tables without a name stay in Office. The wish goes into a new chat of the Claude app as a draft; the person presses Enter, and it counts toward their plan.
