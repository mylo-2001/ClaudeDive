# Changes

## 1.9.0

**Linux with Wayland**
- ClaudeDive now works in a Wayland session too, the one many Linux systems start with today. It finds your windows, presses buttons, fills in fields and uses menus, with the same questions before it sends, deletes or pays.
- **For a picture your Linux asks you.** With "what do you see here?" or `/table` the window of your own desktop opens, and you choose which window or part of the screen it may see. ClaudeDive sees only that.
- When Wayland does not say which window is in front, a small list asks you: "In which window?"
- What Wayland does not allow it says plainly: `/live`, games, the key for speaking and programs that do not show their buttons need an X11 session.

**Several jobs at the same time, on Linux and Mac**
- When you correct something, the correction goes to the job you mean: name the program or a word of what you asked. The answer says which job took it. Without a name it goes to the newest one.
- **"Stop" and "wait" are for all of them, and so is every limit**, such as "do not send it". That holds in all seven languages, and also for a job that still waits for its turn.

**Mac**
- Games: it now watches the window as a running picture, 17 to 29 pictures a second on the Macs of GitHub instead of 6 on one of them, and jumps in time in our small test game. We had written that jumps come too late on a Mac. Our test had looked at the wrong place of the picture.
- A slow Intel Mac gets more time to turn what you say into text. Before, it gave up after 90 seconds.
- On some Intel Macs `/visualizer` and the notes of a call now hear the sound of the Mac. Before, one library did not load there.
- The buttons of the Control Center were pressed on two Macs with real mouse presses, and work.

## 1.8.0

**One window for everything: `/control`**
- **Control Center:** the model, how much it thinks, the limits of your plan, the jobs of today, your permissions and new versions, in one window on Windows, Linux and Mac. Say "open the control center" or type `/control`. Every button there does the same as its command.

**You see what was really checked**
- After a job on your screen it says what it looked at again and found right, and what it could not check, instead of only "done".
- **When a job stops in the middle, say "continue".** It looks at what is there now and does only what is missing, for half an hour after the stop. It knows what was done before, and asks you before it presses a button like Save, Send or Pay a second time.
- **Do it again:** `/history 3 again`, or the button beside a job in the Control Center. It asks first. `/help` and the like no longer fill the list.

**Lighter**
- It reserves about **240 MB of memory instead of 1.2 GB** while it listens. What it really uses at a time stays near 285 MB.
- While it waits it needs **2 % of one processor core instead of 8 %**, and 6 % instead of 16 % while it listens. Measured on one Windows laptop, the same test for 1.7.0 and 1.8.0.

**When something does not work**
- **`/doctor report`** writes a page with the version, the kind of system and which checks passed. No names, files, sentences or keys, and it is sent nowhere. Read it and add it to an issue on GitHub.
- A new version is mentioned again every three days until you have it. Before, it was mentioned once and easy to miss.

**For safety**
- Every place in the program that asks for a yes is checked before each release, on all three systems: what happens after a no, a closed window, Esc, silence, and a yes that came too late.
- What a job had done before it stopped stays in the memory only, without keys and card numbers, and reaches Claude apart from your words, so a name in a window cannot become your wish.
- **What you add stays.** "Continue, but do not send it" keeps both the job and the change, also when you said it in the moment it stopped or it needs a second try.
- A rehearsal is never carried out by "do it again", and the first half of a key or a card number is never shown in a report.
- `/history` keeps your sentences of today on your computer, up to 600 characters each, so that "again" asks with all your words. They are removed with the first job of the next day.
- On Linux no key stays down after a game.

## 1.7.0

**It works in any program, on every system**
- **Linux and Mac:** it now works also in programs that do not show their buttons to the system, by the picture of the window: it clicks, double-clicks, drags, scrolls, writes and presses keys. Windows could do this already.
- **One job in several programs.** It opens a program or changes to another window by itself. For a program you did not name it asks first.
- **Say the program and it goes there**, or opens it, also when it was installed a minute ago. You choose from a list only when more than one window fits.
- It notes what it learned about a program and uses that next time, when the memory is on.

**You can change your mind while you speak**
- "Open Spotify, no wait, open Word" opens Word. "Open Spotify, not Word" still opens Spotify. In all seven languages.
- After your yes to something that sends or deletes there are three seconds. Any word but another yes takes it back, and while you are still speaking nothing is pressed.
- **Hold a key and speak**, now also on Linux (`Ctrl+Alt+Space`) and Mac (`Ctrl+Option+D`). It hears only that, for a loud room or an office. Pressed for a moment, the key opens the field.

**It shops and plans trips**
- "Find me a black hoodie at the best price and buy it": it compares the final prices, fills the basket and the address, and stops at the amount. It pays only with your click, with a card the shop already has. Without a saved card it tells you what is left for you to do.
- **`/trip`** looks for flights and places to stay on real pages and writes a plan with the total. `/trip 1` opens a choice in your browser.

**Boring work with files**
- "Rename all photos in Downloads to Summer in Paros 01" gives many files new names at once. You see "before → after" first, and "put it back" brings the old names again.

**It keeps up with Claude**
- **New models and new commands of Claude Code are found by themselves**, once a day, and it tells you once. `/news` shows them. Claude Code gives the list, so nothing has to be updated here first.
- Any command of Claude Code can be written here too, like `/deep-research`. It opens there after your yes.

**Also on Linux and Mac**
- **`/server`** gives jobs to a server of your own, and the answers come back by themselves. **`/text`** works on marked words.
- It looks once a day for a new ClaudeDive, as on Windows. `/update off` ends that.
- When it did not hear you well, it shows what it understood and waits for your yes.
- `/speed` also sets how fast the pointer moves.

**Safety**
- Where a program does not say what a button is, a second Claude that does not know your wish looks at that place first. What sends, deletes or is not clear waits for your yes.
- Before the first picture of such a program goes to Claude, it asks you.
- **Browsers have a switch on Linux and Mac too**, off until you turn it on. On web pages, where strangers write, you read every text before it is written. This is now so on Windows as well.
- **Mail, bank, payment and sign-in pages** work too. It asks before Claude looks at such a page, and again before every step. Passwords, codes and card numbers are always yours to fill in, and numbers of cards are hidden before a picture goes to Claude.
- **It can buy for you with a card the shop has saved**, when you ask for it. It shows the site and the amount, and only a click on "yes" pays. Every total of the page is in the question, and a changed amount needs a new yes. Beside a saved card each button that goes on asks like a payment. An order without a card, like cash on delivery, asks too, and what comes back every month is shown.
- Where the page is too long to read whole, or an amount is not clear, it does not pay: that button is yours.
- **Only documents open without a question.** Everything that could be a program asks first.
- **Donations, bids, trials, sending money and new subscriptions** stay with you.
- A yes for a bank, a sign-in or your mail counts for that one address.
- A mail draft in Gmail is shown to you before it is written there.

**Not tried yet:** Wayland, where working by the picture is not possible, the real Claude inside a whole job on Linux and Mac, and a person at a real microphone there.

## 1.6.0

**Linux and Mac get what was still only on Windows**
- **LibreOffice:** a table, slides or a text go into the open program in one step, and `/undo` takes them back. Words are changed everywhere after your yes. Cells that hold something are never written over without a question.
- **`/visualizer`:** a live scene on the whole screen that paints what you say and moves with the music. With the microphone always on, two claps are enough to be heard.
- **Games:** it plays your single-player games. It stops when you touch a key, when another window comes to the front, or when a message covers the game. On a Mac quick jumps come too late for now.
- **Music by name, next song, snips, films of the screen, marked words** (translate, rewrite, explain), the **memory in Obsidian**, and files dropped on the creature.
- `/meeting` on a Mac writes down the others too, when Screen Recording is on for ClaudeDive.

**On Windows**
- `/visualizer` opens the scene. New work finds its place also when there is no Desktop folder, as with OneDrive.

**Fixed**
- Linux with picom: the card at 97% of your limit could show with a piece missing.
- "Next" during `/tour` goes to the next step and not to the next song.

**Safety**
- The number of a card or of a bank account is never sent with marked words and never kept in the memory.
- Words that were marked in another window, or in a program with a private window open, are not read. What was said before two claps is not an order.
- "Forget everything" also empties the notes in Obsidian when that switch is off. They go to the bin of the vault.
- Formulas that build an address (`INDIRECT`, `IMAGE`, `IMPORT…`) are refused, like those that name one.

**Not tried yet:** Wayland, the real Claude on a Mac, a person speaking to a real microphone on Linux or Mac, and the music programs of a Mac.

## 1.5.0

**Linux and Mac can do much more**
- New there: `/plan`, `/goal`, `/continue`, `/fix`, `/hidden`, `/tidy` with undo, `/computer`, `/mcp`, `/plugin`, `/remote`, `/table`, `/mode`, `/seen`, `/missed`, `/speed`, `/hello`, `/theme`, `/language`, `/tour` and `/update`.
- Still only on Windows: work inside an open Excel or Word, marked words, files dropped on the creature, snips and screen recording, playing music by name, the memory in Obsidian, the visualizer, claps and playing your games.
- `/look` there still means "look at a window", so the colours are called `/theme`. `/look night` works too.

**It listens all the time on Linux and Mac too**, when you turn that on. Macs with Intel can listen now as well. Your voice stays on your computer.

**Each system has its own look**
- Linux: everything on the desktop looks like a terminal, with characters for water. Mac: more liquid glass. Windows stays as it was. The movements are the same everywhere.

**Only the files of your system**
- The installer finds your system and leaves the files of the others out. You can also name it: `npx github:mylo-2001/ClaudeDive -linux`, `-windows` or `-mac`. A release has one ZIP for each system.

**A shorter README**
- What each system can do stands in one table. All commands, the privacy of each feature and the limits have pages of their own in `guide`.

**Safety**
- Remote Control ends together with its permission, with everything it started. If that cannot be checked, it says so and never claims that it is off.
- The memory of the screen is off at first, lives only in memory for two hours, and is emptied when you take the permission back.

**Not tried yet:** Wayland, the real Claude on a Mac, and a person speaking to a real microphone on Linux or Mac.

## 1.4.0

**Circles stay where they belong**
- When it shows you where to press, the circle follows its button: you move the window or scroll, and it goes along. When the button is covered or out of sight, the circle hides. On Linux and Mac it follows the window.

**Your words appear while you speak**
- A longer sentence is written on the screen piece by piece, at the small gaps between words. The whole sentence is still what counts, and short commands take as long as before.
- On Windows, Linux and Macs with Apple silicon.

**`/preferences`**: how it should work for you, in every program
- `/preferences` shows everything in one place: the wishes that hold everywhere, the ones for one program, the model and the look. `/rule everywhere: answer in short sentences` adds one. A wish never replaces a question before sending, deleting or paying.

**`/live` on Linux and Mac looks more often**
- It follows the window several times a second on your computer and asks Claude when something changed. What came and went in between goes along as small pictures, only if "To work in a program" is on, because that is the permission that names them.

**Corrected**
- `/rule in Outlook sign with my first name`, without a comma, was kept for the program in front instead of Outlook.
- The menu of the creature could end with an error when it was drawn while still very small.

**Measured, and you can repeat it**
- `python tests/windows/measure.py` lets the real Claude do three small jobs in a test window on a hidden desktop. The numbers are in the README.

## 1.3.0

**It keeps looking while it works in a program**
- It follows the window several times a second on your own computer. Claude gets the changed part of the picture and small pictures of what came and went, instead of a whole new picture each time. This is a row of pictures, not a video: Claude takes no live video.
- A window that nobody expected, for example an error, stops the plan at once. It looks again before it goes on.
- What you say meanwhile reaches the job: "no, the other name" changes it without starting again.
- **`/pause` and `/resume`**, or "wait" and "go on": you do something yourself in between, and it keeps what you changed. A yes from before the pause does not count any more.
- Fields and ticks of older Windows programs are filled about two seconds sooner.

**Linux and Mac: everything at the creature, as on Windows**
- Permissions, routines, questions, codes and long answers open as a small card beside the creature. The large window opens only with `/window` or `claudedive window`.
- The window in front is meant. When that one is private, it says so and never takes the one behind it.
- During a job in a program it can also look. Pictures go to Claude only after a yes to the new text of the permission, so switch "To work in a program" off and on once if you had allowed it before. A window with a password or key in it is never sent as a picture.

**Tests:** on Windows with the real Claude in a sample program. Two jobs, once each, took 7.4 seconds instead of 12.1 and 5.6 instead of 8.4.

## 1.2.0

**It makes sure that it really happened**
- After each press and each text it reads the window again. When nothing changed, it says so to Claude with the likely reason, and does not go on as if it had worked.
- It does not say "done" while the window shows something else: a text that is gone again, a tick that went off, a message with an error. When it is not sure, it tells you to have a look.
- The same step without effect is not repeated for ever: at most twice, then it needs another way.
- Buttons of older Windows programs answer about two seconds sooner.

**New commands, on Windows, Linux and Mac**
- **`/try`** and a wish: it shows with numbered frames where it would press and what it would write, and touches nothing. `/try yes` then does it. Also in words: "show me first where you would press to save this".
- **`/rule`** and a wish for one program, for example `/rule in Outlook sign with my first name`. It holds only there. `/rule` alone shows the list, `/rule remove 2` takes one away. A rule never allows sending, deleting or paying without a question.

The idea of reading back every step comes from [Freefall](https://github.com/walidboulanouar/freefall) (MIT). The code is our own.

**Tests:** on Windows with the real Claude in a sample program. On Linux and Mac with a stand-in for Claude.

## 1.1.1

**Corrected on Windows: please update if you have 1.1.0**
- In 1.1.0 most sentences and questions did not work on Windows, spoken or typed. A new file had taken the name of an older one, and the camera window was lost with it. Commands with `/` still worked.
- Since 1.0.0 some jobs were done but ended with "Something broke inside me" instead of telling the result, for example in files, computer settings and undo. They tell it again.
- The check that runs before every update now finds both kinds of mistake, so such a version is refused.

To update write `/update`.

## 1.1.0

**New on Linux and Mac**
- **The creature lives on your desktop.** Drag it where you want. Press it and say one sentence: it shows what it heard and starts after two seconds, unless you press it again. A right click opens the large window, hides it or closes it. Without a place of its own it strolls along the edge; `/pet sit` and `/pet walk` decide.
- **It starts without a window.** Press the creature and a small field opens beside it, with the list of commands behind `/`. Questions with yes and no come there too. `/window`, or `claudedive window`, opens the large one.
- **It listens.** One sentence each time you press the microphone or the creature. Your voice becomes text on your own computer. The first time it downloads the speech model, after it asks. Not on Macs with an Intel processor, where the speech parts are not offered ready-made.
- **It works in your programs.** `/do` and a wish: you choose the window, and it writes in its fields and presses its buttons while the mouse stays yours. It asks before it sends, deletes or replaces something. It never pays, and never fills in a password, a code or a card number.
- **`/live`** watches one window while you work and helps when something goes wrong or you need the next step.
- **The commands of Windows:** `/tv`, `/home`, `/team` with its creatures, `/meeting`, `/recipes`, `/model`, `/effort`, `/usage`, `/local`, `/openrouter`, `/create`, `/download`, `/history`, and your own skills by name. All are in the list that opens with `/`.
- **You see what it does.** Its own pointer goes to each button before it presses it. After `/look` and during `/live` it circles the place it means. A porthole shows the hidden browser at work. `/replay` plays the last 30 seconds of work in a program, kept only in memory and only while looking at windows is allowed.
- **The warning at 97%** of a limit of your plan, with "Stop" and "Go on".
- Keys and addresses are kept only in the key store of your system. Without one they are not kept.

**Corrected on all systems**
- In a window that shows a web page, `/do` on Linux and Mac asks before every step, because strangers write what stands there. Browsers and terminals stay closed to it.

**Not there yet on Linux and Mac:** `/hidden`, `/tidy`, `/computer`, `/mcp`, `/plan`, Office files that are open, undo, and listening all the time.

**Tests:** installed and used on a fresh Linux and a fresh Mac computer of GitHub, with a stand-in for Claude. `/tv` (with a pretend TV), `/meeting` and `/live` were tried on Linux only.

## 1.0.2

**Corrected: buttons that were pressed without a question**
- Buttons such as "Make payment", "Überweisen" or "Εξόφληση" are now left to the person. "Reply", "Remove", "Σβήσιμο" and similar words in seven languages ask first. Until 1.0.1 ClaudeDive could press them without asking when they came up in a job.
- Names of buttons are read as a person sees them: invisible letters and words written together no longer hide a "Pay" or a "Delete".
- In the hidden browser a long name frees only a real link to another page, not something that is only called a link.

Everybody who has an older version should update: say "update", or type `/update`.

## 1.0.1

**Corrected**
- `/update` from 0.8.0 stopped at 1.0.0 without changing anything. It goes from 0.8.0 to 1.0.1.
- On Linux and Mac the window showed an unfinished page while Chrome started for the first time on that computer. Now it shows nothing until it is ready, and it waits longer for a slow start.

**Tests:** every change is now installed and used on a fresh Linux and a fresh Mac computer of GitHub, with a stand-in for Claude.

## 1.0.0

**New**
- **ClaudeDive for Linux and Mac, first version.** A window of its own and the command `claudedive` in the terminal: questions, web pages, video editing, web research, routines, `/battle`, the creature and the water effects. On Linux it looks like a terminal, on the Mac like water and glass. It does not press buttons in other programs there; that stays on Windows. One line installs it, and it asks before it adds anything.
- **`/battle`**, a small water duel. Against the robot in three strengths, two at one keyboard, or a friend in the same Wi-Fi who has ClaudeDive too. You make your own fighter from parts, and new ones open as you rise in level. A rematch takes one press, and the score between you and each friend is remembered. Nobody sees you in the network until you open that part.
- **Several commands in one line:** `/spotify play jazz /limits /ask how far is the moon`. They run in order, up to six.
- **`/ask`** gives questions to small creatures that look for the answers at the same time, up to three together, while the other commands go on.
- **`/pet`** calls the creature, hides it, lets it sit or walk, and changes its colour. Its right-click menu is made of bubbles.
- **A switch for the dive at the start** in the permissions, for when you have seen it often enough.
- **New icons** for the three systems.

**Better**
- Orders are understood with typing slips, with Greek and English mixed, in Greeklish, and with short words such as "pls", "btw" or "px".
- When it hears you and is not sure you meant it, it says so instead of staying silent.
- TV sentences that no rule knows are read by Claude, which may only choose from a fixed list of TV actions.

**Corrected**
- The spoken commands for Photo Booth stopped with an error.
- "Take the music off" in Greek is no longer read as "put music on".
- "Stop" also stops the answer about your limits.

**Safer**
- On Linux and Mac a finished page opens in a window without internet, so a page made from strange material cannot send anything out. Programs, scripts and Mac bundles among the results are never started.
- Windows of password managers are refused by any name they give themselves.

**Not tried yet:** a real Mac, Wayland on Linux, and `/battle` between two real computers. Linux was tested in Docker (Debian with X11) with a stand-in for Claude.

## 0.8.0

**New**
- **Work that leaves your mouse alone.** `/hidden` gives a web job to a second browser that you do not see: "/hidden find three hotels in Rome and write them in a PDF". You go on with your own work, and a small porthole shows what it does. It has none of your accounts, and before it sends a form it shows you the button, the site and what it wrote.
- **A server of your own.** `/server` gives it websites, small programs, video editing, web research, questions and routines, also while this computer is off. The files come back by themselves. How to set it up: [`server`](server).
- **Your phone from anywhere.** `/server phone` sends the messages of your phone through your own server, locked on the way. Before, the phone page worked only in the same Wi-Fi.
- **Your TV.** `/tv` turns ClaudeDive into a remote for a TV with Google TV or Android TV in the same wifi: "open Netflix on the TV", "put One Piece on Netflix on the TV", "turn it down by 3", "pause", "turn it off", or choose a profile by its place. Turn on “TV” in the permissions: the TV shows a code by itself and a window opens where you type it.
- **`/team`**: two or three helpers in different colours share one job, search the web at the same time and write one Word, Excel, PDF or text file. Each has a drop of its own colour on the screen, because none of them has the mouse. Say “faster!” and see what the boss does.
- **A warning at 97%** of a limit of your plan. A small gauge fills with water and stays until you choose: stop, or go on. It looks only at the limits your plan has. Watching is free; only when you are already close to a limit it asks Claude one tiny question every ten minutes to stay exact.
- **A model of your own.** `/local` uses Ollama or LM Studio, on this computer or on your server. `/openrouter` uses any model there that sees pictures, with your own key, and shows the price first.
- **`/replay`** shows the last 30 seconds of what it did, picture by picture, with the step that went wrong in red.
- **Taught jobs repair themselves.** When a button has a new name, it looks again, finishes, and asks if it should keep the corrected words.
- **`/computer`**: what slows it, what hangs, and the volume of each program: "turn Spotify down to 30".
- **`/home`**: lights and scenes by webhook, for example Home Assistant. One called "focus" or "meeting" starts with it.
- **Hello, headphones.** A short greeting when something connects: headphones, a phone, a drive, a monitor, the charger or another Wi-Fi. It is found out on this computer, costs nothing and is kept nowhere. `/hello off` stops it.
- **New windows.** The replay, the field for a key and the code for the phone have the look of ClaudeDive, and the permissions fit a small screen in three columns.

**Safer**
- Something that looks like a key (`sk-…`, `ghp_…`) is now treated like a password everywhere, also without a word beside it.
- The TV has a permission of its own and it is off at first.
- Keys and webhook addresses are kept in the Credential Manager of Windows, never in a file of ClaudeDive or in its history.
- “Put an appointment in my calendar tomorrow at 5” is no longer taken for a reminder.
- The hidden browser cannot reach your router, other devices at home or this computer.
- On the server the browser and Claude live in separate containers, and the one with the browser has no key and no sign-in.
- The key of your server is kept in the Credential Manager and goes only to its address.
- With a model of your own, mail, calendar and other connections stay closed, and the sign-in of your Claude account is never sent to it.

## 0.5.1

- Dropped files: more kinds of lists with passwords are refused, and more lines that look like passwords are left out.
- More names of private browser windows are recognised.

## 0.5.0

**New**
- **Marked text, anywhere.** Mark words in any program and press `Ctrl+Alt+W`, or say "translate this", "make it more polite", "shorter", "explain this", "reply to it", "put it in Excel". In a field that can be written in, the words are replaced. It works with copied text too.
- **Drop files on the creature.** A PDF, picture, Word, Excel or text file, or a video: it asks what to do with it.
- **`/tidy`** sorts a folder by kind, by month or by your own rule. You see "before → after" first, and the whole job can be put back.
- **`/table`** reads a table or text out of a picture, video or PDF on the screen, for Excel or the clipboard.
- **"What does this do?"** explains the thing under your mouse.
- **`/mode`**: focus reminds you when you drift, gaming hides everything, and each mode can open what you choose.
- **`/missed`** says what happened while you were away.
- **`/seen`** finds what you saw in the last two hours. It has its own switch and is off at first.
- **Hold `Ctrl+Alt+D` while you speak**: the microphone closes when you let go.
- "Open Excel and …" brings Excel up while you are still speaking.
- **`/speed`**: slow, normal or turbo.
- A frame shows which button a question is about.
- `/history` shows whether a request was free, light or heavy for your plan.
- One line installs it: `npx github:mylo-2001/ClaudeDive`.

**Safer**
- The installer loads nothing from the folder it is started in.

Older versions are described on the [releases page](https://github.com/mylo-2001/ClaudeDive/releases).
