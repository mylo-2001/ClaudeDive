<div align="center">

# ClaudeDive

**Say or type what you want. Your own Claude does it on your computer.**

<a href="https://github.com/mylo-2001/ClaudeDive/releases/tag/v1.4.0"><img src="https://img.shields.io/badge/version-1.4.0-8250df" alt="Version 1.4.0"></a>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-1f6feb" alt="Windows 10 | 11">
<img src="https://img.shields.io/badge/Linux%20%7C%20Mac-first%20version-d29922" alt="Linux and Mac: first version">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ea043" alt="MIT"></a>
<a href="#known-limits"><img src="https://img.shields.io/badge/status-early-d29922" alt="Status: early"></a>

[Website](https://mylo-2001.github.io/ClaudeDive/) · [Install](#install) · [Privacy and permissions](#privacy-and-permissions) · [Known limits](#known-limits) · [Ελληνικά](README.el.md)

<a href="https://mylo-2001.github.io/ClaudeDive/"><img src="media/film-67s.webp" width="720" alt="ClaudeDive in 67 seconds: one sentence makes a website, others turn up Spotify, sort 40 files, add up receipts in Excel, plan a trip and write a game"></a>

<sub><a href="https://mylo-2001.github.io/ClaudeDive/">Watch the film with sound, and play the game it wrote</a></sub>

</div>

ClaudeDive is a free, open source assistant for Windows, with a [first version for Linux and Mac](#windows-mac-and-linux). On Windows it works in the programs you already have open, through your own Claude account: it fills in forms, sorts files, edits videos, plans trips and writes small programs. It asks before it sends, publishes or deletes anything, and it can put back most of what it changed.

> [!NOTE]
> **Unofficial.** A personal project, not made, endorsed or supported by Anthropic or OpenAI. "Claude", "Codex" and their logos belong to their owners.

## What it does

| Area | For example |
|---|---|
| **Your programs** | Fills in fields, makes tables in Excel, prepares an email and waits for your word to send it |
| **Files and video** | Finds and moves files, cuts pauses, adds subtitles, makes a video vertical |
| **Development** | Shows what changed in the project open in VS Code, runs the tests, prepares a commit |
| **Planning and answers** | Talks with you, searches the web when it needs facts of today, plans a trip with prices it found |
| **Music and screen** | Controls Spotify, takes snips, records the screen, draws diagrams and scenes while you talk |
| **Your own skills** | Uses the skills of your Claude Code: type `/` and choose, or name one |
| **At a set time** | "Every day at 9 check my emails and write a PDF with those that need an answer" |
| **From your phone** | Ask this computer for things from the Claude app while you are away, after you turn it on |
| **Any text or file** | Mark words and press `Ctrl+Alt+W` to translate or rewrite them, or drop a file on the creature and say what you want |
| **A game for two** | `/battle`: make your own fighter and play against the robot, someone next to you, or a friend in the same Wi-Fi |
| **Undo** | Puts a whole job back, and names what cannot go back |

## New, in moving pictures

<div align="center">

<a href="media/new/three-systems.mp4"><img src="media/new/three-systems.webp" width="820" alt="Windows, Mac and Linux side by side: the same dive and the same question, each with its own look"></a>

<b>One ClaudeDive, three looks.</b> The same creature and the same dive. On Windows it lives on your desktop, on the Mac it is water and glass, on Linux it is a terminal.


<a href="media/new/battle.mp4"><img src="media/new/battle.webp" width="640" alt="The battle game: a fighter gets a new body, colour, hat and weapon, meets a friend, fights with water and wins"></a>

**`/battle`**: make your own fighter and challenge a friend in the same Wi-Fi. The score between you is remembered.

<table>
<tr><td width="50%"><img src="media/new/team.webp" alt="Three small creatures share one job; a tamer with a whip appears"></td><td width="50%"><img src="media/new/hidden.webp" alt="A small porthole shows a second browser searching for hotels and writing a PDF"></td></tr>
<tr><td><b><code>/team</code></b>: two or three helpers share one job. Say “faster!” and see what happens.</td><td><b><code>/hidden</code></b>: a web job in a browser of its own, while the mouse stays yours.</td></tr>
<tr><td><img src="media/new/replay.webp" alt="A player shows each step of a job, with the step that failed in red"></td><td><img src="media/new/limit.webp" alt="A gauge fills with water at 97 percent of the limit"></td></tr>
<tr><td><b><code>/replay</code></b>: the last 30 seconds of what it did, step by step.</td><td><b>97%</b>: it warns you before your Claude plan reaches a limit.</td></tr>
</table>

<sub>Drawn by the program itself, with sample names, pages and prices. In the game film both fighters are moved by the robot. The three systems are shown with a sample question; the Mac window has not been tried on a real Mac yet.</sub>

</div>

<details>
<summary><b>Everything you can say, with examples</b></summary>

<br>

**Everyday work**

| You say | It does |
|---|---|
| "write customer Maria and quantity 3" | finds the fields in the window you work in and fills them |
| "undo all of it" | puts the whole job back, and names what cannot go back |
| "make me a table of expenses in Excel" | opens a new file, never writes over your open one |
| "translate this", "make it more polite", "explain this" | works on the words you marked, or the ones you copied. In a field you can write in, the new words take their place |
| "what does this do?" | explains the thing under your mouse |
| "put this table in Excel", "copy the text from the picture" | reads it from the screen, also out of a picture, a video or a PDF |
| "tidy my Downloads by month" | shows "before → after" first, moves only after your yes, and can put all of it back |
| "good morning" | weather, appointments and mail in one card |
| "take a snip of this window and put it in an email to anna@example.com" | takes it with the Windows Snipping Tool, writes one Gmail message, pastes the picture in the text, and waits for your word to send |
| "keep the memory in Obsidian", "what did we say about Paris?" | writes what it learns about you, and your talks, as notes in your own vault |
| "make 8 slides in Claude Slides", "put our ideas on a whiteboard in Claude", "open my artifacts" | writes the request for one of Claude's own artifacts (Docs, Slides, Sheets, Design, Data, Whiteboard, a page of your own, 3D Builds) in a new chat of the Claude app; you press Enter, and it counts toward your plan. Your library opens in the browser. Name Word, Excel or PowerPoint and it works there instead |

**Ideas, projects and conversation**

| You say | It does |
|---|---|
| "what did I change in the project", "run the tests" | works in the project you have open in VS Code |
| "show me three ideas on the screen, then do them" | puts a list there and ticks each one off |
| "draw what we talk about" | turns your conversation into a diagram as it grows |
| "why is the sky blue?", "tell me a joke", "I have exams and I am stressed" | talks with you about anything, remembers what you said before, and looks on the web when it needs facts of today |
| "make a page for my workshop with my skills", "do it with the invoice skill", "which skills do I have?" | chooses one or two of your Claude Code skills that fit, and says which it used |
| "I want to go to Paris", "help me buy a phone", "where can I go in Thessaloniki?" | asks one question first, then gives ideas with the weather, prices it found and a list to pack |

**Music, video and pictures**

| You say | It does |
|---|---|
| "turn Spotify up", "next song" | without opening its window |
| "cut the pauses and add subtitles", "make my last video vertical" | edits the video on your PC and puts the result in a new file beside it |
| "take my photo", "record a video", "use the fisheye effect" | presses the buttons of Photo Booth Pro (a separate app from the Microsoft Store) while it is open |
| "take a snip", "record my screen", "record this window for 5 seconds" | uses the Windows Snipping Tool, or films the window by itself |
| "open the visualizer" | paints a moving scene from your words, in time with your music |

**Automation, games and camera**

| You say | It does |
|---|---|
| "every time I clap, press next" | does it with each clap, until you tell it to forget |
| "play it yourself", "play minecraft and collect wood" | plays the game that is open, live: three looks at a time, held keys, quick reflexes. Touch anything and it is yours again |
| "I have a new haircut", "I am here with Nick" | looks at you through the open camera only when you ask, and greets your friend by the name you said |

</details>

A small creature sits on your screen and shows whether it listens, thinks or works. Hide it for today, or until you call it.

<div align="center"><img src="media/visualizer.webp" width="300" alt="The visualizer: a galaxy, a lake with northern lights, small figures playing with a ball, a dragon over a castle, fireworks"><br><sub>The visualizer. Waiting time is cut from this film, usually 1 to 4 seconds a sentence.</sub></div>

## Commands

<div align="center"><img src="media/skills-menu.webp" width="430" alt="Typing a slash opens a list of commands and skills; choosing model shows the models of the plan; then a skill is chosen and a job is written next to it"></div>

Type `/` in the field and choose, or say it. The names work in English, Greek, French, German, Spanish, Italian and Portuguese, and Greek in Latin letters.

| Command | What it does |
|---|---|
| `/permissions` | Opens the window with the switches: microphone, camera, browsers, files, connections and the rest. Change them any time |
| `/live` | Watches the window in front while you work, tells you when something goes wrong, and guides you: `/live help me make a pivot table` |
| `/text` | What you can do with marked or copied words: translate, more polite, shorter, correct, sum up, explain, reply, to Excel. The quick way is `Ctrl+Alt+W` |
| `/tidy` | Sorts a folder by kind, month, year or your own rule. You see "before → after" and say yes first |
| `/table` | Reads a table on the screen, also in a picture or video, and puts it in Excel |
| `/mode` | `focus` reminds you when you drift, `gaming` hides everything, `chill` leaves you alone. "When I enter focus, open VS Code and play music" adds your own |
| `/missed` | What happened while you were away: new windows, errors, files and, with Connections on, mail |
| `/seen` | Finds what you saw in the last two hours: `/seen the article about batteries`. Needs its own switch |
| `/speed` | How fast it moves the mouse: slow, normal or turbo |
| `/tour` | Five small things to try in your own programs |
| `/history` | What it did today, if it was free, light or heavy for your plan, and puts back what can be put back |
| `/recipes` | Makes a file of a job it learned, for a friend, and opens the ones friends send |
| `/meeting` | Writes notes of a call: summary, decisions, who does what. Only when everybody agrees |
| `/look` | Five sets of colours, three sizes, five creatures |
| `/mcp` | Connects a service, like ElevenLabs, Notion, Figma or Canva. You sign in in your browser |
| `/plugin` | Finds a plugin of Claude Code by name, and adds it or takes it out |
| `/create` | Writes a new skill from what you tell it. You read it in Notepad, change it if you like, and it is saved after your yes |
| `/download` | Brings skills from a GitHub link. It runs nothing, shows the licence, the files and what stands out, and asks |
| `/install` | "npm install …" or the name of a program: shows what it is, then Claude Code installs it with you and teaches you to use it |
| `/plan` | Claude Code writes first what it will do. You approve it or say what to change, and then it starts |
| `/goal` | Goes on until something is reached, like "all tests here pass". It is asked to stop after 20 turns, or the number you say |
| `/continue` | Shows your last Claude Code conversations and opens the one you choose |
| `/fix` | Gives the error you copied, or the window that shows it, to Claude Code to repair |
| `/routine` | Does something by itself at a time you say, and can write the result as PDF, Excel, Word or text |
| `/remote` | Turns on Claude Code's Remote Control, so you can ask this computer from your phone. `/remote off` ends it |
| `/model`, `/effort` | The models your own plan has, and how much ClaudeDive thinks before it answers |
| `/tv` | A remote for Google TV and Android TV in the same wifi. Turn on “TV” in the permissions, type the code that the TV shows, and then:  apps, volume, pause, writing in a search field, a series by name. `/tv screen` opens the list of Windows to use the TV as a second screen |
| `/team` | Two or three helpers share a job, search the web together and write one file: `/team compare three laptops up to 900 euros as a Word file` |
| `/hidden` | A web job in a second browser that you do not see, while you keep your mouse: `/hidden find three hotels in Rome and write them in a PDF`. It has none of your accounts, and asks before it sends a form |
| `/server` | Jobs on a server of your own, also while this computer is off, and `/server phone` for your phone from anywhere. [How to set it up](server) |
| `/hello` | On or off: a short greeting when headphones, a phone, a drive, a monitor, the charger or another Wi-Fi connects |
| `/try` | Shows where it would press and what it would write, and touches nothing: `/try save this as a PDF`. Then `/try yes` does it |
| `/preferences` | How it should work for you, all in one place: wishes for every program and for single ones, model, look |
| `/rule` | A wish for one program: `/rule in Outlook sign with my first name`. For all of them: `/rule everywhere: short answers`. `/rule` shows the list |
| `/pause`, `/resume` | Stops a job in a program for a moment, so that you do something yourself, and goes on from there. Or say "wait" and "go on" |
| `/replay` | The last 30 seconds of what it did, step by step. Kept in memory for 10 minutes; a file is made only when you press Save |
| `/computer` | What slows the computer, what hangs, and the volume of each program |
| `/home` | Starts a light or a scene by webhook, when you say its name: `/home desk light http://homeassistant.local:8123/api/webhook/…` |
| `/local`, `/openrouter` | Your own model instead of your Claude plan: Ollama or LM Studio here or on your server, or any model of OpenRouter with your key |
| `/usage` | How much of your plan is used, and when it renews. At 97% a small gauge stays on the screen until you choose to stop or go on. `/usage continue` goes on after a stop |
| `/ask` | A quick question for a small creature. Write several and up to three look for the answers at the same time |
| `/pet` | Calls the creature, hides it, lets it sit or walk, or gives it another colour |
| `/spotify play jazz /limits /ask …` | Several commands in one line, up to six, one after the other |
| `/update` | Looks for a new version, shows what is in it and installs it after your yes |
| `/doctor` | Examines ClaudeDive. Add the problem: `/doctor it does not hear me` |
| `/remove`, `/restore` | Takes one of your skills out, and brings it back |
| `/language`, `/skills`, `/help` | What they say |

**Keys and dropping**

| Do this | What happens |
|---|---|
| `Ctrl+Alt+D` | Opens the field, ready for typing |
| Hold `Ctrl+Alt+D` and speak | It listens only while you hold the keys |
| Mark words, `Ctrl+Alt+W` | Asks what to do with them |
| Drop files on the creature or the button | Asks what to do with them: sum up, answer a question, rename, move, edit a video |

**Before you use them**

- **Marked text:** only those words go to Claude, not the window. When a program does not let ClaudeDive read them, it copies them and puts the words of your clipboard back; with a picture or formatted words on it, it asks you to press Ctrl+C yourself. It replaces words only while the same ones are still marked, and never types a Tab or, outside text editors, an Enter: then you get the result to paste. Read it before you send it.
- **Dropped files:** the text of a document goes to Claude when you ask about it; pictures and PDFs go whole. Files that look like keys or passwords are refused.
- **`/seen`:** off until you turn on **Memory of the screen**. It keeps titles and visible words of windows for two hours, in the memory of the computer only, never on the disk and never as pictures. Windows whose title speaks of mail, chat, banks, signing in or private browsing are left out, and so are lines that look like passwords or cards. A title does not always tell, so turn it off for private work. When you ask, the entries that fit best go to Claude.
- **`/table`:** a picture of the window goes to Claude. Compare important numbers with the original. Windows that look like a bank, a sign-in or private browsing are refused here and in `/live`. A normal request still looks at the window you are in, whatever it is.
- **`/live`:** it compares pictures of the window on your computer, several times a second, and sends a few of them to Claude when something changed: at most 20 times a minute, for at most half an hour. That is quick looking, not real video, and it uses your plan. It does not watch password managers, terminals, or windows whose title speaks of mail, messages, banks or signing in. The small creature reminds you every five minutes that it looks, and "stop" ends it. A title does not always tell, so close what is private.
- **`/meeting`:** it hears the microphone and the sound of the computer, and turns it into words on your computer. No sound is saved; the words are written to a text file as they come. At the end the words go to Claude once, for the notes. In many countries everybody has to agree first: ask them. It mishears names and numbers, so read the notes.
- **`/recipes`:** a recipe is only text. One from somebody else is shown whole before each run. It may not use the steps that send mail, run code, handle files or remember something, it opens only programs and pages that stand in it, and it asks before it touches each program. After your yes it does click and write there, so read it first.
- **`/mcp`:** give only addresses that come from the service itself. ClaudeDive reads there freely, and asks each time before it makes, sends, changes or spends something. Pictures, voices and video use your credits at that service.
- **`/plugin`:** a plugin can run programs on your computer. ClaudeDive shows where it comes from and does not examine it.
- **`/download`:** the check finds known signs only. It does not prove that a skill is safe, so take them from people you trust.
- **`/plan`, `/goal`, `/fix`:** each opens a Claude Code window after your yes, and Claude Code asks its own permissions there. `/goal` uses your plan while it works, and Claude Code counts the turns itself, so look in now and then. For `/fix` without a copied error, Claude Code gets a picture of that window.
- **`/routine`:** the computer has to be on, with ClaudeDive open. When they come on up to three hours late, it does the job then. When you say it in free words, it shows the day, the hour and the job for your yes first. It can only read: it never sends, changes or deletes anything at a set time. Files go to `Desktop\ClaudeDive\Routines`.
- **`/remote`:** whoever is signed in to your Claude account can use it while it is on. Clicks in windows need an unlocked screen. Claude Code asks for its permissions on the phone.
- **`/update`:** ClaudeDive asks GitHub once a day for the number of the newest version. `/update off` stops that.

## Your own skills

If you have skills in Claude Code, ClaudeDive can use them. Turn on **My skills** in the permissions, then:

- **Say it:** "make a page for my pottery workshop with my skills", or "use the PDF skill to join these two files".
- **Type `/`** in the field and choose. English names work whatever language you speak, and you can search in your own: Greek words find skills with English names. When nothing matches, Enter lets Claude look for one.
- **Do nothing:** for a new page or game it chooses one or two skills by itself, and tells you which.

A page or game is written in ClaudeDive's own workshop. Everything else, like a video or a PDF, starts in Claude Code with that skill, after you say yes to the whole order.

It does not make the work faster. In one comparison the same page took 64 seconds with skills and 31 without, but the one with skills had a pot that visitors shape with the mouse. Say "without skills" to skip them once.

## Your services

What is connected to your Claude account on claude.ai, like Gmail or Google Drive, ClaudeDive can use already, when **Connections and search** is on. With `/mcp` you add more:

1. Type `/mcp elevenlabs`, or say "connect ElevenLabs", and say yes.
2. Sign in in the browser that opens. ClaudeDive never sees your password and takes no keys.
3. Ask: "with ElevenLabs, make a warm voice that says welcome back". It shows you exactly what it will send, and waits for your yes.

A connection that a plugin brought to Claude Code belongs to that plugin. To use the same service here, connect it once with `/mcp`.

## Install

**One line in Terminal** (needs [Node.js](https://nodejs.org) and [Git](https://git-scm.com)):

```
npx github:mylo-2001/ClaudeDive
```

It starts the same installer as the ZIP: it reads your computer, lists what it would download, and asks before it starts.

| Line | What it does |
|---|---|
| `npx github:mylo-2001/ClaudeDive check` | Only shows what is there and what is missing |
| `npx github:mylo-2001/ClaudeDive remove` | Takes ClaudeDive out |
| `npx skills add mylo-2001/ClaudeDive` | Adds only the skill to Claude Code: no button, no voice, no Python packages. For the whole program use the first line |

**With Claude Code:** open the downloaded folder in Claude Code and say "set this up". [`CLAUDE.md`](CLAUDE.md) tells it what to look at, what to fetch and what it must never do.

**With the ZIP:** as below.

**You need**

- Windows 10 (2004) or newer
- a [Claude](https://claude.ai) account that works with Claude Code
- about 1 GB of space for speech, or none of it if you only type

**Steps**

1. [Download the ZIP](https://github.com/mylo-2001/ClaudeDive/archive/refs/heads/main.zip), right click it and choose **Extract all**.
2. Double click **Install ClaudeDive**. Choose your language. It reads your computer, lists what it would download, and asks before it starts.
3. Open Terminal, type `claude`, and sign in.
4. Press the ClaudeDive icon and choose what it may do.

> [!IMPORTANT]
> Windows may warn you, because the files have no digital signature. The code is all here to read first.

**What it downloads, only if missing:** Python and Claude Code (winget), Python packages, FFmpeg, and the Whisper speech models from Hugging Face, whose checksums are verified. You can leave speech out and type instead.

To remove everything, double click **Remove ClaudeDive**. It asks separately whether to delete what it remembers and the speech files. Python, FFmpeg and Claude Code stay, because other programs may need them.

## How it works

1. **It hears you.** Whisper turns your voice into text on your computer. Typed requests skip this step.
2. **It decides who does the job.** Simple commands run at once, without asking Claude. For the rest your Claude gets a picture of one window and the names of its buttons, and answers with steps. It has no tools of its own there.
3. **It checks every step.** Sending, publishing and deleting wait for your yes.
4. **It works in your program.** Buttons and fields are used through Windows itself where possible, so your mouse stays where it is.

## Privacy and permissions

<div align="center"><img src="media/permissions.png" width="680" alt="The permissions window: a switch each for screen, microphone, camera, browsers, files, VS Code, connections and memory"></div>

Everything except the screen starts switched off. **Turn all on** leaves out Memory of the screen: that one you turn on yourself.

- **Sent to Anthropic, with your account:** a picture of the window you work in, the names of its buttons, and your request, when it has to think.
- **During a job in a program:** more pictures of that window, one after the other, each time Claude looks again. ClaudeDive follows the window on your PC and sends only what helps with the next step. On Linux and Mac no picture goes out while the window shows a password field or a key.
- **With "My skills" on:** the names and descriptions of your skills, and the text of the ones it chooses, go there too.
- **With `/live` on:** a few pictures of the window in front, whenever something in it changed. With `/meeting`: the words of the call, once, at the end.
- **Marked words, dropped files and `/table`:** the words, the content of the file or a picture of the window, when you ask about them. With `/seen`: up to 14 short entries of what was on the screen.
- **To a service you connected:** what your request needs. Before anything is made, sent or changed there, you see the exact words.
- **With a model of your own:** the same pictures and words go to that address instead: your computer, your server, or OpenRouter and whoever runs the model. Anthropic does not support other models in Claude Code, and OpenRouter guarantees only the ones of Anthropic.
- **With `/hidden`:** the pages it opens and your request go to Anthropic too, and those websites see a visitor from your address, without your accounts.
- **To your own server, with `/server`:** the job, the video you agreed to send, and with `/server phone` the locked messages of your phone. It uses your Claude account there, after you signed in on it yourself.
- **To your TV and your webhooks:** only the key, app or call you asked for, inside your own network or to the address you gave. A series asked by name is looked up on the web by Claude.
- **Asked elsewhere:** GitHub once a day for the newest version number, and GitHub or npm when you use `/download`, `/install` or `/update`. They get the name you asked for, nothing about you.
- **Stays on your PC:** the sound of your voice and of a meeting, and what you ask it to remember. The memory of the screen, and the titles of windows that opened while you were away, are gone when ClaudeDive closes.
- **Always asks first:** before it sends, publishes or deletes.
- **Never does:** passwords, payments, accepting terms, signing in, installing programs.
- **Stops** when you move the mouse.

It uses your Claude plan's limits. There is no server of ours and no tracking.

## Models and speed

Haiku 5.5 does the everyday jobs and hands hard ones to Sonnet. Say *"use Sonnet"*, *"use Opus"* or *"use Fable"* to change that, and *"which model do you use"* to check.

The same 12 small jobs in a test window, done twice, from the request to the finished job:

| Model | Finished | Usual time |
|---|---|---|
| Haiku 5.5 (default) | 21 of 24 | 1.5 to 1.9 s |
| Sonnet 5.6 | 24 of 24 | 1.7 s |
| Opus 5.6 | 24 of 24 | 2.3 to 2.4 s |
| Fable | not measured | |

Two of these runs are not a benchmark, and in this test Haiku's misses were clicks that needed the real mouse, which the test forbids. Requests were typed, so speech is not in the times. Stronger models use up your plan's limits faster.

**Three small jobs in a test window, each done five times** with version 1.4.0 and Haiku 5.5, on one laptop:

| Job | Right | First action | Whole job | New tokens read | Written |
|---|---|---|---|---|---|
| two fields and a box | 5 of 5 | 1.8 s | 3.5 s | 2,328 | 67 |
| a button three times | 5 of 5 | 1.6 s | 6.0 s | 2,187 | 69 |
| press, look, decide | 5 of 5 | 1.7 s | 8.6 s | 3,092 | 83 |

Middle values. All 15 ended right. ClaudeDive itself used 14 % of one processor core and at most 88 MB.

Try it on your computer with `python tests/windows/measure.py`. It uses your own plan. The jobs are typed and reach the buttons through the program, so speech and mouse movements are not in these times.

## Languages

It follows the language of Windows. Greek and English are written by hand. French, German, Spanish, Italian and Portuguese are included. For another language it asks your Claude to translate its texts once.

Change it whenever you like: *"I want to talk and write in French"*.

The translations were made by Claude and not checked by native speakers. Corrections are welcome.

## Works well with

Both are free and optional.

| App | What you gain | Where |
|---|---|---|
| **Obsidian** | A memory you can read and correct. Say "keep the memory in Obsidian" and the notes go in a folder named `ClaudeDive` in your vault. Change or delete a line and ClaudeDive follows. | [obsidian.md](https://obsidian.md) |
| **Photo Booth Pro** (Windows) | Photos, videos, GIFs, filters and effects by voice. While it is open ClaudeDive can also see you when you ask "how do I look?". | Microsoft Store |

**You do not know how?** Say "help me install Obsidian" or "help me install Photo Booth Pro". Claude Code opens in its own window, installs or opens the Store page together with you, and shows you the first steps. It asks before every step.

You accept the terms of each app yourself. In the permissions of ClaudeDive each of the two has its own switch. They are made by other people and have their own terms. The notes are plain text on your computer: anybody who can open your vault can read them, and if you sync the vault they go where it goes.

## Known limits

- Tested on **one** Windows 11 laptop. Windows 10, ARM processors and desktop PCs are supported in the code but untested.
- It sometimes takes talk with other people for an order. Hold `Ctrl+Alt+D` while you speak and it hears only that.
- `/hidden` works only on pages without sign-in. It does not work in Windows programs, and some websites turn it away.
- `/server` does not press buttons in the Windows programs of this computer, and does not cut pauses or write subtitles there. Its two containers were built and tested on Linux in Docker on one computer, without signing in to Claude in them. Its jobs with Claude were tested outside Docker. A rented server, Tailscale, a domain name and a real phone on this way are not tested yet.
- New in 0.8.0: the TV was tried on one TCL with Google TV (connecting, opening Netflix, choosing a profile); the rest of its remote only against a pretend TV. It cannot see what the TV shows. Own models were tested with a stand-in server, not yet with a real Ollama, LM Studio or paid OpenRouter model. Home Assistant was tested with a stand-in too, and the greetings with pretend devices.
- New in 0.5.0 and tested so far mostly with test windows and files: marked words, dropped files, tidying, tables, modes and the memory of the screen. Some programs do not give out what is marked.
- An email with a picture is written in the Gmail page and takes about half a minute; other mail pages are untested for this.
- Speed depends on what else is open. On one evening every press took about 2 seconds more than in the table above; the cause was not found.
- Jobs with many steps take longer, and it can stop one step early. Check important results.
- Microphone and camera are the ones chosen in Windows. If it hears nothing, look there first.
- Claps are tested with typed words and in code, not yet with real hands in a noisy room.
- Playing is new and still a beginner. In two small games made for the test it jumped about half of the boxes, and in a 3D block world it found one tree in about 40 seconds, not every time. Minecraft itself is untested. It refuses work programs, mail, chat, shops and banks, never types into a text field, and stops at a button that sends, buys or deletes. It refuses games where you play against other people, because they can close your account for it.
- Subtitles are heard by a speech model on your PC, so a word may be wrong. With music under the voice it finds no pauses to cut.
- Skills written by others are only guidance for a page here, and cannot press or send anything. In Claude Code they work with its own tools and questions, so use skills you trust.
- Hand signs need extra files that this package does not include.

## Windows, Mac and Linux

<div align="center"><img src="media/icons.png" width="600" alt="The icons of ClaudeDive for Windows, Mac and Linux, each with the same creature"></div>

**✅** works and was tried · **🟡** is there, not tried yet · **⏳** is not made yet

| | Windows 10 and 11 | Linux | Mac |
|---|---|---|---|
| **State** | Runs. Built and tested on Windows 11 | New. Tested on Debian with X11, in a container. Not yet on Wayland or on many real computers | New. Installed and used on a Mac of GitHub, with a stand-in for Claude. Nobody has told us yet how it runs on a Mac of their own |
| **Look** | On your desktop: button, drop, creature | The creature on your desktop, a terminal window, and the `claudedive` command | The creature on your desktop, and a window of water and glass |
| **Questions, sites, files, video** | ✅ | ✅ | ✅ |
| **Step by step jobs on web pages** | ✅ | ✅ | 🟡 |
| **Creature, drop, dive** | ✅ | ✅ | ✅ |
| **Small field with the `/` list, own pointer, circles, porthole, `/replay`, warning at 97%** | ✅ | ✅ | ✅ |
| **Routines, `/battle`** | ✅ | ✅ | 🟡 |
| **Looks at a window you choose** | ✅ | ✅ | ✅ |
| **`/live`: watches while you work** | ✅ the whole screen | ✅ one window | 🟡 one window |
| **Listens to your voice** | ✅ always, or when you press | ✅ one sentence when you press | ✅ one sentence when you press. Only Macs with Apple silicon: for Intel there are no ready speech parts |
| **Presses and types in your programs** | ✅ everywhere | ✅ in one window you choose, through its buttons and fields | ✅ in one window you choose, through its buttons and fields |
| **`/tv`, `/home`, `/team`, `/recipes`, `/model`, `/effort`, `/usage`, `/local`, `/openrouter`, your skills** | ✅ | ✅ | 🟡 |
| **`/meeting`** | ✅ you and the others | ✅ you and the others | 🟡 only your microphone |
| **`/hidden`, `/tidy`, `/computer`, `/mcp`, `/plan`, Excel and Office, undo** | ✅ | ⏳ | ⏳ |
| **Camera program** | Photo Booth Pro | Snapshot or Cheese | Photo Booth |

**Whichever system you download it on, it looks first at what your computer needs.** The check only reads:

- `python setup-check.py` (on Mac and Linux: `python3 setup-check.py`) recognises the system and lists what is there, what is missing and which settings you have to give.
- **On Windows** the installer then gets what is missing, after it asks once.
- **On Mac and Linux** run `sh install.sh`. It says what it will put in your home folder, asks once, and never needs `sudo`. `sh install.sh check` only looks, `sh install.sh remove` takes it away again and keeps your files.
- Something missing on your system? [PORTING.md](PORTING.md) tells your own Claude Code file by file what each part does.

## Help and contributing

- **Something broke?** Say *"doctor"*, or double click **Doctor ClaudeDive**. It checks files, sign-in, microphone and speech. If it finds a fault, it can hand it to your Claude Code, after you say yes.
- **Still broken, or have an idea?** [Open an issue](https://github.com/mylo-2001/ClaudeDive/issues/new/choose) and write what you said and what happened. Issues are public, so leave out private things.
- **Want to help?** Corrections to the translations and reports from other computers are the most useful: Windows 10, ARM and desktop PCs are untested.

| Folder | What is in it |
|---|---|
| [`app/scripts`](app/scripts) | The program |
| [`app/references`](app/references) | Notes on testing, understanding speech and the phone page |
| [`server`](server) | For a server of your own: two Docker containers and a guide |
| [`docs`](docs) | The website, with the game and the site from the film |
| [`CHANGELOG.md`](CHANGELOG.md) | What is new in each version |
| [`CLAUDE.md`](CLAUDE.md), [`setup-check.py`](setup-check.py) | For your Claude Code: what to look at on your computer, what is missing and what to do |
| [`PORTING.md`](PORTING.md) | How to adapt it to macOS or Linux |

## The first film

<a href="media/claudedive.mp4"><img src="media/first-film.webp" width="420" alt="The first film: the creature dives and fills in a form, makes a table, turns up the music and opens the visualizer"></a>

Made before the one at the top. Its windows are drawn and the test result in it is staged, not a real run. [Watch it with sound](media/claudedive.mp4)

## Credits

The idea of reading back every step comes from [Freefall](https://github.com/walidboulanouar/freefall) (MIT).

[whisper.cpp](https://github.com/ggml-org/whisper.cpp) for speech, [FFmpeg](https://ffmpeg.org) for sound, and [auto-backlight-for-thinkpad](https://github.com/pspatel321/auto-backlight-for-thinkpad) and [kb_light](https://github.com/valinet/kb_light) for how ThinkPad keyboard lights are reached. The messages of the TV remote follow the description in [androidtvremote2](https://github.com/tronikos/androidtvremote2).

Film music: "Happy Beats, Business Moves Vol. 1" by Sascha Ende, [ende.app](https://ende.app/en), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), rearranged. Sounds: Kenney and unicae_games, CC0. The site, the game, the trip plan and the painted scenes in it are real results; files are samples, some windows are redrawn and waiting time is cut.

## License

[MIT](LICENSE) © 2026 mylo-2001
