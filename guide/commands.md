# Everything you can say and type

[← Back to the README](../README.md) · [Ελληνικά](commands.el.md)

Type `/` in the field and choose, or say it. The names work in seven languages, and Greek also in Latin letters.

<div align="center"><img src="../media/skills-menu.webp" width="430" alt="Typing a slash opens a list of commands and skills; choosing model shows the models of the plan; then a skill is chosen and a job is written next to it"></div>

## Commands

### Everyday work

| Command | What it does |
|---|---|
| `/live` | Watches the window in front while you work, tells you when something goes wrong, and guides you: `/live help me make a pivot table` |
| `/text` | What you can do with marked or copied words: translate, more polite, shorter, correct, sum up, explain, reply, to Excel. The quick way is `Ctrl+Alt+W` |
| `/table` | Reads a table on the screen, also in a picture or video, and puts it in Excel |
| `/tidy` | Sorts a folder by kind, month, year or your own rule. You see "before → after" and say yes first |
| `/try` | Shows where it would press and what it would write, and touches nothing: `/try save this as a PDF`. Then `/try yes` does it |
| `/pause`, `/resume` | Stops a job in a program for a moment, so that you do something yourself, and goes on from there. Or say "wait" and "go on" |
| `/history` | What it did today, if it was free, light or heavy for your plan, and puts back what can be put back. `/history 3 again` does a job once more, after asking you. When a job stopped in the middle, say "continue" |
| `/replay` | The last 30 seconds of what it did, step by step. Kept in memory for 10 minutes; a file is made only when you press Save |
| `/ask` | A quick question for a small creature. Write several and up to three look for the answers at the same time |
| `/spotify play jazz /usage /ask …` | Several commands in one line, up to six, one after the other |
| `/meeting` | Writes notes of a call: summary, decisions, who does what. Only when everybody agrees |
| `/mode` | `focus` reminds you when you drift, `gaming` hides everything, `chill` leaves you alone. "When I enter focus, open VS Code and play music" adds your own |
| `/missed` | What happened while you were away: new windows, errors, files and, with Connections on, mail |
| `/seen` | Finds what you saw in the last two hours: `/seen the article about batteries`. Needs its own switch |
| `/computer` | What slows the computer, what hangs, and the volume of each program |

### Bigger jobs

| Command | What it does |
|---|---|
| `/team` | Two or three helpers share a job, search the web together and write one file: `/team compare three laptops up to 900 euros as a Word file` |
| `/hidden` | A web job in a second browser that you do not see, while you keep your mouse: `/hidden find three hotels in Rome and write them in a PDF`. It has none of your accounts, and asks before it sends a form |
| `/trip` | Looks for flights and places to stay on real pages, and writes a plan with the total: `/trip Paris, 3 nights in March, 2 people, up to 900 euros`. `/trip 1` opens the first choice in your browser. It books only when you ask, and pays only with your click |
| `/routine` | Does something by itself at a time you say, and can write the result as PDF, Excel, Word or text |
| `/recipes` | Makes a file of a job it learned, for a friend, and opens the ones friends send |
| `/remote` | Turns on Claude Code's Remote Control, so you can ask this computer from your phone. `/remote off` ends it |
| `/server` | Jobs on a server of your own, also while this computer is off, and `/server phone` for your phone from anywhere. [How to set it up](../server) |

### With Claude Code

| Command | What it does |
|---|---|
| `/plan` | Claude Code writes first what it will do. You approve it or say what to change, and then it starts |
| `/goal` | Goes on until something is reached, like "all tests here pass". It is asked to stop after 20 turns, or the number you say |
| `/continue` | Shows your last Claude Code conversations and opens the one you choose |
| `/fix` | Gives the error you copied, or the window that shows it, to Claude Code to repair |
| `/install` | "npm install …" or the name of a program: shows what it is, then Claude Code installs it with you and teaches you to use it |

### Skills and services

| Command | What it does |
|---|---|
| `/create` | Writes a new skill from what you tell it. You read it in Notepad, change it if you like, and it is saved after your yes |
| `/download` | Brings skills from a GitHub link. It runs nothing, shows the licence, the files and what stands out, and asks |
| `/remove`, `/restore` | Takes one of your skills out, and brings it back |
| `/mcp` | Connects a service, like ElevenLabs, Notion, Figma or Canva. You sign in in your browser |
| `/plugin` | Finds a plugin of Claude Code by name, and adds it or takes it out |

### Model and plan

| Command | What it does |
|---|---|
| `/model`, `/effort` | The models your own plan has, and how much ClaudeDive thinks before it answers |
| `/news` | New models in your plan and new commands of Claude Code. It looks once a day and tells you once. Any command of Claude Code works here too, for example `/deep-research electric boats`: it opens in Claude Code after your yes |
| `/local`, `/openrouter` | Your own model instead of your Claude plan: Ollama or LM Studio here or on your server, or any model of OpenRouter with your key |
| `/control` | The Control Center: model, limits, jobs of today and permissions in one window |
| `/usage` | How much of your plan is used, and when it renews. At 97% a small gauge stays on the screen until you choose to stop or go on. `/usage continue` goes on after a stop |

### TV and home

| Command | What it does |
|---|---|
| `/tv` | A remote for Google TV and Android TV in the same wifi. Turn on “TV” in the permissions, type the code that the TV shows, and then:  apps, volume, pause, writing in a search field, a series by name. `/tv screen` opens the list of Windows to use the TV as a second screen |
| `/home` | Starts a light or a scene by webhook, when you say its name: `/home desk light http://homeassistant.local:8123/api/webhook/…` |

### How it behaves

| Command | What it does |
|---|---|
| `/permissions` | Opens the window with the switches: microphone, camera, browsers, files, connections and the rest. Change them any time |
| `/preferences` | How it should work for you, all in one place: wishes for every program and for single ones, model, look |
| `/rule` | A wish for one program: `/rule in Outlook sign with my first name`. For all of them: `/rule everywhere: short answers`. `/rule` shows the list |
| `/look` (Linux and Mac: `/theme`) | Five sets of colours, three sizes, five creatures |
| `/pet` | Calls the creature, hides it, lets it sit or walk, or gives it another colour |
| `/speed` | How fast it moves the mouse: slow, normal or turbo |
| `/hello` | On or off: a short greeting when headphones, a phone, a drive, a monitor, the charger or another Wi-Fi connects |
| `/language`, `/skills`, `/help` | What they say |
| `/tour` | Five small things to try in your own programs |
| `/update` | Looks for a new version, shows what is in it and installs it after your yes |
| `/doctor` | Examines ClaudeDive. Add the problem: `/doctor it does not hear me`. `/doctor report` writes a page without anything personal, for an issue on GitHub |

## Keys and dropping

| Do this | What happens |
|---|---|
| `Ctrl+Alt+D`, Linux `Ctrl+Alt+Space`, Mac `Ctrl+Option+D` | Opens the field, ready for typing |
| Hold the same keys and speak | It listens only while you hold the keys |
| Mark words, `Ctrl+Alt+W` | Asks what to do with them |
| Drop files on the creature or the button | Asks what to do with them: sum up, answer a question, rename, move, edit a video |

## Examples in your own words

### Everyday work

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

### Ideas, projects and conversation

| You say | It does |
|---|---|
| "what did I change in the project", "run the tests" | works in the project you have open in VS Code |
| "show me three ideas on the screen, then do them" | puts a list there and ticks each one off |
| "draw what we talk about" | turns your conversation into a diagram as it grows |
| "why is the sky blue?", "tell me a joke", "I have exams and I am stressed" | talks with you about anything, remembers what you said before, and looks on the web when it needs facts of today |
| "make a page for my workshop with my skills", "do it with the invoice skill", "which skills do I have?" | chooses one or two of your Claude Code skills that fit, and says which it used |
| "I want to go to Paris", "help me buy a phone", "where can I go in Thessaloniki?" | asks one question first, then gives ideas with the weather, prices it found and a list to pack |

### Music, video and pictures

| You say | It does |
|---|---|
| "turn Spotify up", "next song" | without opening its window |
| "cut the pauses and add subtitles", "make my last video vertical" | edits the video on your PC and puts the result in a new file beside it |
| "take my photo", "record a video", "use the fisheye effect" | presses the buttons of Photo Booth Pro (a separate app from the Microsoft Store) while it is open |
| "take a snip", "record my screen", "record this window for 5 seconds" | uses the Windows Snipping Tool, or films the window by itself |
| "open the visualizer" | paints a moving scene from your words, in time with your music |

### Automation, games and camera

| You say | It does |
|---|---|
| "every time I clap, press next" | does it with each clap, until you tell it to forget |
| "play it yourself", "play minecraft and collect wood" | plays the game that is open, live: three looks at a time, held keys, quick reflexes. Touch anything and it is yours again |
| "I have a new haircut", "I am here with Nick" | looks at you through the open camera only when you ask, and greets your friend by the name you said |

## Good to know before you use them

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

## Works well with

Both are free and optional.

| App | What you gain | Where |
|---|---|---|
| **Obsidian** | A memory you can read and correct. Say "keep the memory in Obsidian" and the notes go in a folder named `ClaudeDive` in your vault. Change or delete a line and ClaudeDive follows. | [obsidian.md](https://obsidian.md) |
| **Photo Booth Pro** (Windows) | Photos, videos, GIFs, filters and effects by voice. While it is open ClaudeDive can also see you when you ask "how do I look?". | Microsoft Store |

**You do not know how?** Say "help me install Obsidian" or "help me install Photo Booth Pro". Claude Code opens in its own window, installs or opens the Store page together with you, and shows you the first steps. It asks before every step.

You accept the terms of each app yourself. In the permissions of ClaudeDive each of the two has its own switch. They are made by other people and have their own terms. The notes are plain text on your computer: anybody who can open your vault can read them, and if you sync the vault they go where it goes.
