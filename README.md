<div align="center">

# ClaudeDive

**Say or type what you want. Your own Claude does it on your computer.**

<a href="https://github.com/mylo-2001/ClaudeDive/releases/tag/v1.9.0"><img src="https://img.shields.io/badge/version-1.9.0-8250df" alt="Version 1.9.0"></a>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-1f6feb" alt="Windows 10 | 11">
<img src="https://img.shields.io/badge/Linux%20%7C%20Mac-new-1f6feb" alt="Linux and Mac: new">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ea043" alt="MIT"></a>
<a href="#known-limits"><img src="https://img.shields.io/badge/status-early-d29922" alt="Status: early"></a>

[Website](https://mylo-2001.github.io/ClaudeDive/) · [Install](#install) · [Commands](guide/commands.md) · [Privacy](#privacy-and-permissions) · [Ελληνικά](README.el.md)

<a href="https://mylo-2001.github.io/ClaudeDive/"><img src="media/film-67s.webp" width="720" alt="ClaudeDive in 67 seconds: one sentence makes a website, others turn up Spotify, sort 40 files, add up receipts in Excel, plan a trip and write a game"></a>

<sub><a href="https://mylo-2001.github.io/ClaudeDive/">Watch the film with sound, and play the game it wrote</a></sub>

</div>

ClaudeDive is a free, open source assistant for Windows, Linux and Mac. It works in the programs you already have open, through your own Claude account: it fills in forms, sorts files, edits videos, plans trips and builds small websites. It asks before it sends, publishes or deletes anything, and it can put back most of what it changed.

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

## See it

<div align="center">

<a href="media/new/three-systems.mp4"><img src="media/new/three-systems.webp" width="820" alt="Windows, Mac and Linux side by side: the same dive and the same question, each with its own look"></a>

<b>Three systems, three looks.</b> The same creature and the same movements on Windows, Mac and Linux.

<a href="media/new/battle.mp4"><img src="media/new/battle.webp" width="640" alt="The battle game: a fighter gets a new body, colour, hat and weapon, meets a friend, fights with water and wins"></a>

<b><code>/battle</code></b>: make your own fighter and challenge a friend in the same Wi-Fi.

<img src="media/new/control.webp" width="640" alt="The Control Center: model, how much it thinks, limits of the plan, the jobs of today with a button to do them again, and permissions">

<b><code>/control</code></b>: everything you may want to change, in one window.

<table>
<tr><td width="50%"><img src="media/new/team.webp" alt="Three small creatures share one job; a tamer with a whip appears"></td><td width="50%"><img src="media/new/hidden.webp" alt="A small porthole shows a second browser searching for hotels and writing a PDF"></td></tr>
<tr><td><b><code>/team</code></b>: two or three helpers share one job.</td><td><b><code>/hidden</code></b>: a web job in a browser of its own, while the mouse stays yours.</td></tr>
</table>

<sub>Drawn by the program itself, with sample names, pages and prices.</sub>

</div>

## Install

**With one line** in Terminal, if you have [Node.js](https://nodejs.org) and [Git](https://git-scm.com):

```
npx github:mylo-2001/ClaudeDive
```

**With a ZIP:**

1. Download the file of your system from the [newest release](https://github.com/mylo-2001/ClaudeDive/releases/latest): `windows.zip`, `linux.zip` or `mac.zip`. Extract all of it.
2. **Windows:** double click **Install ClaudeDive**. **Linux and Mac:** run `sh install.sh` in that folder.
3. Open Terminal, type `claude`, and sign in with your own account.
4. Open ClaudeDive from its icon and choose what it may do.

Both ways find your system, install only its files, show what they would download, and ask before they start.

> [!IMPORTANT]
> Windows may warn you, because the files have no digital signature. The code is all here to read first.

**You need** a [Claude](https://claude.ai) account that works with Claude Code, and about 1 GB for speech, or none if you only type. On Windows: Windows 10 (2004) or newer. On Linux and Mac: Python 3.11 or newer.

<details>
<summary><b>More ways, checking and removing</b></summary>

<br>

| Line | What it does |
|---|---|
| `npx github:mylo-2001/ClaudeDive check` | Only shows what is there and what is missing |
| `npx github:mylo-2001/ClaudeDive remove` | Takes ClaudeDive out |
| `npx github:mylo-2001/ClaudeDive -windows`, `-linux` or `-mac` | Names your system yourself. You do not need it: the right one is found, and one that does not fit this computer is refused |
| `npx skills add mylo-2001/ClaudeDive` | Adds only the skill to Claude Code: no button, no voice, no Python packages. For the whole program use the first line |

- **With Claude Code:** open the extracted folder there and say "set this up". [`CLAUDE.md`](CLAUDE.md) tells it what to look at and what it must never do.
- **What it downloads, only if missing:** on Windows Python and Claude Code (winget), FFmpeg, Python packages, and the Whisper speech models from Hugging Face, whose checksums are verified. On Linux and Mac Python packages, and the speech model when you first use the microphone.
- **To remove it on Windows,** double click **Remove ClaudeDive**. On Linux and Mac run `sh install.sh remove`; your files stay. Python, FFmpeg and Claude Code stay too, because other programs may need them.

</details>

## Windows, Mac and Linux

<div align="center"><img src="media/icons.png" width="600" alt="The icons of ClaudeDive for Windows, Mac and Linux, each with the same creature"></div>

The heart is the same everywhere. What differs is how it looks, and how deep it reaches into the system.

| | Windows | Linux | Mac |
|---|---|---|---|
| **Where you find it** | | | |
| On your desktop | Button, drop and creature | Creature, and a terminal window | Creature, and a window of water and glass |
| Without a window | — | The command `claudedive "…"` | The command `claudedive "…"` |
| Hears you: always, or when you press | ✅ | ✅ | ✅ Intel Macs need a larger file, about 480 MB |
| **Your programs and files** | | | |
| Presses and types for you | Every program, browsers after you allow it | The same. On Wayland in programs that show their buttons | The same |
| One job in several programs | ✅ | ✅ | ✅ |
| Shops, bookings, mail and bank pages, with your yes | ✅ | ✅ | ✅ |
| Hold a key and speak | `Ctrl+Alt+D` | `Ctrl+Alt+Space`, with X11 | `Ctrl+Option+D` |
| `/live`: watches and guides you | The window in front | In one window you choose, with X11 | In one window you choose |
| Works inside an open office program | Excel, Word, PowerPoint | LibreOffice | LibreOffice |
| `/table`: a table from the screen into Excel | ✅ | ✅ | ✅ |
| `/tidy` a folder or rename many files, and put it back | ✅ | ✅ | ✅ |
| Dropped files | On the creature or the button | On the creature or in its window | On the creature or in its window |
| Marked words: translate, rewrite, explain | ✅ | ✅ On Wayland copy them first | ✅ |
| `/computer`: what slows it, and the volume | Volume of each program | Volume of each program | Volume of Spotify and Music only |
| **Work and code** | | | |
| Answers, web research, websites, videos | ✅ | ✅ | ✅ |
| `/team`, `/hidden`, `/trip`, `/routine`, `/recipes` | ✅ | ✅ | ✅ |
| `/plan`, `/goal`, `/continue`, `/fix` with Claude Code | ✅ | ✅ | ✅ |
| Your skills, `/mcp`, `/plugin`, connected services | ✅ | ✅ | ✅ |
| `/remote`: jobs from your phone | ✅ | ✅ | ✅ |
| `/meeting`: notes of a call | You and the others | You and the others | You and the others, with Screen Recording on |
| `/control`: model, limits, jobs of today and permissions in one window | ✅ | ✅ | ✅ |
| `/model`, `/effort`, `/usage`, `/local`, `/openrouter` | ✅ | ✅ | ✅ |
| `/news`: new models and Claude Code commands, found by themselves | ✅ | ✅ | ✅ |
| `/server`: jobs on a server of your own | ✅ and from your phone | ✅ | ✅ |
| **The day around you** | | | |
| `/mode`, `/seen`, `/missed`, `/hello` | ✅ | ✅ | ✅ `/seen` leaves Safari out |
| `/tv` and `/home` | ✅ | ✅ | ✅ |
| Next song, and playing music by name | Spotify | Spotify and other players | Spotify and Music |
| Snips and recording the screen | ✅ | ✅ | ✅ |
| Memory as notes in Obsidian | ✅ | ✅ | ✅ |
| **Fun** | | | |
| Creature, dive, drops, `/replay`, `/theme` | ✅ | ✅ in terminal style | ✅ in liquid glass |
| `/battle` with a friend | ✅ | ✅ | ✅ |
| `/visualizer`: a scene that moves with the music | ✅ | ✅ | ✅ The sound of the Mac needs Screen Recording |
| Two claps, and it listens | ✅ | ✅ | ✅ |
| Plays your single-player games | ✅ | ✅ With X11 | ✅ |
| Camera program | Photo Booth Pro | Snapshot or Cheese | Photo Booth |
| **How far it was tried** | | | |
| Tested on | One real Windows 11 laptop | Ubuntu on computers of GitHub: X11, and Wayland with GNOME and Sway | Macs of GitHub, Apple silicon and Intel |
| Not tried yet | Windows 10, ARM, desktop PCs | KDE on Wayland, a person at a real microphone | The real Claude, a person at a real microphone |

**✅** is there · **—** not on this system yet. The files behind each system, for your own Claude Code: [PORTING.md](PORTING.md).

## Commands

Say what you want in your own words, or type `/` and choose. These are the ones to start with:

| Command | What it does |
|---|---|
| `/permissions` | Opens the window with the switches: microphone, camera, browsers, files, connections and the rest. Change them any time |
| `/live` | Watches the window in front while you work, tells you when something goes wrong, and guides you: `/live help me make a pivot table` |
| `/tidy` | Sorts a folder by kind, month, year or your own rule. You see "before → after" and say yes first |
| `/table` | Reads a table on the screen, also in a picture or video, and puts it in Excel |
| `/plan` | Claude Code writes first what it will do. You approve it or say what to change, and then it starts |
| `/team` | Two or three helpers share a job, search the web together and write one file: `/team compare three laptops up to 900 euros as a Word file` |
| `/hidden` | A web job in a second browser that you do not see, while you keep your mouse: `/hidden find three hotels in Rome and write them in a PDF`. It has none of your accounts, and asks before it sends a form |
| `/trip` | Looks for flights and places to stay on real pages, and writes a plan with the total: `/trip Paris, 3 nights in March, 2 people, up to 900 euros`. `/trip 1` opens the first choice in your browser. It books only when you ask, and pays only with your click |
| `/routine` | Does something by itself at a time you say, and can write the result as PDF, Excel, Word or text |
| `/remote` | Turns on Claude Code's Remote Control, so you can ask this computer from your phone. `/remote off` ends it |
| `/seen` | Finds what you saw in the last two hours: `/seen the article about batteries`. Needs its own switch |
| `/control` | The Control Center: model, limits, jobs of today and permissions in one window |
| `/usage` | How much of your plan is used, and when it renews. At 97% a small gauge stays on the screen until you choose to stop or go on. `/usage continue` goes on after a stop |
| `/update` | Looks for a new version, shows what is in it and installs it after your yes |
| `/doctor` | Examines ClaudeDive. Add the problem: `/doctor it does not hear me`. `/doctor report` writes a page without anything personal, for an issue on GitHub |

Press `Ctrl+Alt+D` to open the field, or hold it and speak. Mark words and press `Ctrl+Alt+W` to change them. On Linux the first is `Ctrl+Alt+Space`, on a Mac `Ctrl+Option+D`; the second is for Windows.

**[All commands, with examples, skills and services](guide/commands.md)**

## How it works

1. **It hears you.** Whisper turns your voice into text on your computer. Typed requests skip this step.
2. **It decides who does the job.** Simple commands run at once, without asking Claude. For the rest your Claude gets a picture of one window and the names of its buttons, and answers with steps. It has no tools of its own there.
3. **It checks every step.** Sending, publishing and deleting wait for your yes.
4. **It works in your program.** Buttons and fields are used through the system itself where possible, so your mouse stays where it is.

## Privacy and permissions

<div align="center"><img src="media/permissions.png" width="680" alt="The permissions window: a switch each for screen, microphone, camera, browsers, files, VS Code, connections and memory"></div>

Everything except the screen starts switched off, and you choose what to turn on.

- **Goes to Anthropic, with your account:** your request, a picture of the window you work in and the names of its buttons, when Claude has to think.
- **Stays on your computer:** your voice, the memory of the screen, and what you ask it to remember.
- **Always asks first:** before it sends, publishes or deletes.
- **Pays only with your click:** when you asked it to buy, with a card the shop already has. You see the shop and the amount first. It never sees or fills in card numbers.
- **Never does:** passwords, codes, sending money to people, accepting terms, signing in.
- **Stops** when you move the mouse.

There is no server of ours and no tracking. It uses the limits of your own Claude plan.

[What each feature sends, one by one](guide/privacy.md)

## Known limits

- Tested on **one** Windows 11 laptop. Windows 10, ARM and desktop PCs are untested, and so are most real Linux and Mac computers.
- It can stop one step early in long jobs. Check important results.
- It sometimes takes talk with other people for an order. Hold the key while you speak (`Ctrl+Alt+D`, on Linux `Ctrl+Alt+Space`, on a Mac `Ctrl+Option+D`) and it hears only that.
- Terminals and code editors are never pressed or written in. Code goes through Claude Code.
- Some features were tried only with stand-ins, for example your own models and the smart home.

[All limits, and the speed that was measured](guide/tested.md)

## Languages

It follows the language of your computer. Greek and English are written by hand. French, German, Spanish, Italian and Portuguese are included. For another language it asks your Claude to translate its texts once.

Change it whenever you like: *"I want to talk and write in French"*.

The translations were made by Claude and not checked by native speakers. Corrections are welcome.

## Help and contributing

- **Something broke?** Say *"doctor"*, or double click **Doctor ClaudeDive**. It checks files, sign-in, microphone and speech. If it finds a fault, it can hand it to your Claude Code, after you say yes.
- **Still broken, or have an idea?** [Open an issue](https://github.com/mylo-2001/ClaudeDive/issues/new/choose) and write what you said and what happened. Issues are public, so leave out private things.
- **Want to help?** Corrections to the translations and reports from other computers are the most useful: Windows 10, ARM and desktop PCs are untested.

<details>
<summary><b>What is in each folder</b></summary>

<br>

| Folder | What is in it |
|---|---|
| [`app/scripts`](app/scripts) | The program |
| [`guide`](guide) | Every command, privacy in detail, and what was tested |
| [`app/references`](app/references) | Notes on testing, understanding speech and the phone page |
| [`server`](server) | For a server of your own: two Docker containers and a guide |
| [`docs`](docs) | The website, with the game and the site from the film |
| [`CHANGELOG.md`](CHANGELOG.md) | What is new in each version |
| [`CLAUDE.md`](CLAUDE.md), [`setup-check.py`](setup-check.py) | For your Claude Code: what to look at on your computer, what is missing and what to do |
| [`PORTING.md`](PORTING.md) | How to adapt it to macOS or Linux |

</details>

## Credits

The idea of reading back every step comes from [Freefall](https://github.com/walidboulanouar/freefall) (MIT).

[whisper.cpp](https://github.com/ggml-org/whisper.cpp) for speech, [FFmpeg](https://ffmpeg.org) for sound, and [auto-backlight-for-thinkpad](https://github.com/pspatel321/auto-backlight-for-thinkpad) and [kb_light](https://github.com/valinet/kb_light) for how ThinkPad keyboard lights are reached. The messages of the TV remote follow the description in [androidtvremote2](https://github.com/tronikos/androidtvremote2).

Film music: "Happy Beats, Business Moves Vol. 1" by Sascha Ende, [ende.app](https://ende.app/en), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), rearranged. Sounds: Kenney and unicae_games, CC0. The site, the game, the trip plan and the painted scenes in it are real results; files are samples, some windows are redrawn and waiting time is cut.

## License

[MIT](LICENSE) © 2026 mylo-2001
