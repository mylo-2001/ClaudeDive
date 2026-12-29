# Changes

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
