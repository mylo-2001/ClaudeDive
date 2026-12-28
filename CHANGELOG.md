# Changes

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
