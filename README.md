<div align="center">

<a href="https://mylo-2001.github.io/ClaudeDive/"><img src="media/film-67s.webp" width="720" alt="ClaudeDive in 67 seconds: one sentence makes a website, others turn up Spotify, sort 40 files, add up receipts in Excel, plan a trip and write a game"></a>

<a href="https://mylo-2001.github.io/ClaudeDive/">Watch the film with sound, and play the game it wrote</a>

# ClaudeDive

Say or type what you want. Your own Claude does it on your Windows PC.

[Ελληνικά](README.el.md) · [Install](#install) · [What it may do](#what-it-may-do) · [Known limits](#known-limits)

</div>

> **Unofficial.** A personal project, not made, endorsed or supported by Anthropic or OpenAI. "Claude", "Codex" and their logos belong to their owners.

## What it does

| You say | It does |
|---|---|
| "write customer Maria and quantity 3" | finds the fields in the window you work in and fills them |
| "undo all of it" | puts the whole job back, and names what cannot go back |
| "turn Spotify up", "next song" | without opening its window |
| "make me a table of expenses in Excel" | opens a new file, never writes over your open one |
| "good morning" | weather, appointments and mail in one card |
| "what did I change in the project", "run the tests" | works in the project you have open in VS Code |
| "show me three ideas on the screen, then do them" | puts a list there and ticks each one off |
| "draw what we talk about" | turns your conversation into a diagram as it grows |
| "every time I clap, press next" | does it with each clap, until you tell it to forget |
| "play it yourself", "play minecraft and collect wood" | plays the game that is open, live: three looks at a time, held keys, quick reflexes. Touch anything and it is yours again |
| "cut the pauses and add subtitles", "make my last video vertical" | edits the video on your PC and puts the result in a new file beside it |
| "take a snip of this window and put it in an email to anna@example.com" | takes it with the Windows Snipping Tool, writes one Gmail message, pastes the picture in the text, and waits for your word to send |
| "take my photo", "record a video", "use the fisheye effect" | presses the buttons of Photo Booth Pro (a separate app from the Microsoft Store) while it is open |
| "why is the sky blue?", "tell me a joke", "I have exams and I am stressed" | talks with you about anything, remembers what you said before, and looks on the web when it needs facts of today |
| "I want to go to Paris", "help me buy a phone", "where can I go in Thessaloniki?" | asks one question first, then gives ideas with the weather, prices it found and a list to pack |
| "I have a new haircut", "I am here with Nick" | looks at you through the open camera only when you ask, and greets your friend by the name you said |
| "keep the memory in Obsidian", "what did we say about Paris?" | writes what it learns about you, and your talks, as notes in your own vault |
| "take a snip", "record my screen", "record this window for 5 seconds" | uses the Windows Snipping Tool, or films the window by itself |
| "make 8 slides in Claude Slides", "put our ideas on a whiteboard in Claude", "open my artifacts" | writes the request for one of Claude's own artifacts (Docs, Slides, Sheets, Design, Data, Whiteboard, a page of your own, 3D Builds) in a new chat of the Claude app; you press Enter, and it counts toward your plan. Your library opens in the browser. Name Word, Excel or PowerPoint and it works there instead |
| "open the visualizer" | paints a moving scene from your words, in time with your music |

A small creature sits on your screen and shows whether it listens, thinks or works. Hide it for today, or until you call it.

<div align="center"><img src="media/visualizer.webp" width="300" alt="The visualizer: a galaxy, a lake with northern lights, small figures playing with a ball, a dragon over a castle, fireworks"><br><sub>The visualizer. Waiting time is cut from this film, usually 1 to 4 seconds a sentence.</sub></div>

## Install

You need Windows 10 (2004) or newer, a [Claude](https://claude.ai) account that works with Claude Code, and about 1 GB of space for speech.

1. **Code → Download ZIP**, then right click the zip and choose **Extract all**.
2. Double click **Install ClaudeDive**. Choose your language. It reads your computer, lists what it would download, and asks before it starts.
3. Open Terminal, type `claude`, and sign in.
4. Press the ClaudeDive icon and choose what it may do.

Windows may warn you, because the files have no digital signature. The code is all here to read first.

**What it downloads, only if missing:** Python and Claude Code (winget), Python packages, FFmpeg, and the Whisper speech models from Hugging Face, whose checksums are verified. You can leave speech out and type instead.

### Mac and Linux

It does not run there yet. The parts that see and press windows are written for Windows. `sh install.sh` recognises the system and offers to give your own Claude Code the job of adapting it, following [PORTING.md](PORTING.md). Nobody has tried this to the end, so expect real work.

## Better with two free apps

ClaudeDive works without them. If you do not have them, we recommend that you get them:

| App | What you gain | Where |
|---|---|---|
| **Obsidian** | A memory you can read and correct. Say "keep the memory in Obsidian" and the notes go in a folder named `ClaudeDive` in your vault. Change or delete a line and ClaudeDive follows. | [obsidian.md](https://obsidian.md) |
| **Photo Booth Pro** (Windows) | Photos, videos, GIFs, filters and effects by voice. While it is open ClaudeDive can also see you when you ask "how do I look?". | Microsoft Store |

**You do not know how?** Say "help me install Obsidian" or "help me install Photo Booth Pro". Claude Code opens in its own window, installs or opens the Store page together with you, and shows you the first steps. It asks before every step.

You accept the terms of each app yourself. In the permissions of ClaudeDive each of the two has its own switch. They are made by other people and have their own terms. The notes are plain text on your computer: anybody who can open your vault can read them, and if you sync the vault they go where it goes.

## Your language

It follows the language of Windows. Greek and English are written by hand. French, German, Spanish, Italian and Portuguese are included. For another language it asks your Claude to translate its texts once.

Change it whenever you like: *"I want to talk and write in French"*.

The translations were made by Claude and not checked by native speakers. Corrections are welcome.

## Which Claude it uses

Haiku 5.5 does the everyday jobs and hands hard ones to Sonnet. Say *"use Sonnet"*, *"use Opus"* or *"use Fable"* to change that, and *"which model do you use"* to check.

The same 12 small jobs in a test window, done twice, from the request to the finished job:

| Model | Finished | Usual time |
|---|---|---|
| Haiku 5.5 (default) | 21 of 24 | 1.5 to 1.9 s |
| Sonnet 5.6 | 24 of 24 | 1.7 s |
| Opus 5.6 | 24 of 24 | 2.3 to 2.4 s |
| Fable | not measured | |

Two of these runs are not a benchmark, and in this test Haiku's misses were clicks that needed the real mouse, which the test forbids. Requests were typed, so speech is not in the times. Stronger models use up your plan's limits faster.

## What it may do

<img src="media/permissions.png" width="420" align="right" alt="The permissions window: a switch each for screen, microphone, camera, browsers, files, VS Code, connections and memory">

Everything except the screen starts switched off.

- **Sent to Anthropic, with your account:** a picture of the window you work in, the names of its buttons, and your request, when it has to think.
- **Stays on your PC:** the sound of your voice, and what you ask it to remember.
- **Always asks first:** before it sends, publishes or deletes.
- **Never does:** passwords, payments, accepting terms, signing in, installing programs.
- **Stops** when you move the mouse.

It uses your Claude plan's limits. There is no server of ours and no tracking.

<br clear="both">

## When something breaks

Say *"doctor"*, or double click **Doctor ClaudeDive**. It checks files, sign-in, microphone and speech. If it finds a fault, it can hand it to your Claude Code, after you say yes.

**Still broken, or have an idea?** [Open an issue](https://github.com/mylo-2001/ClaudeDive/issues/new/choose) and write what you said and what happened. Issues are public, so leave out private things.

To remove everything, double click **Remove ClaudeDive**. It asks separately whether to delete what it remembers and the speech files. Python, FFmpeg and Claude Code stay, because other programs may need them.

## Known limits

- Tested on **one** Windows 11 laptop. Windows 10, ARM processors and desktop PCs are supported in the code but untested.
- It sometimes takes talk with other people for an order.
- An email with a picture is written in the Gmail page and takes about half a minute; other mail pages are untested for this.
- Speed depends on what else is open. On one evening every press took about 2 seconds more than in the table above; the cause was not found.
- Jobs with many steps take longer, and it can stop one step early. Check important results.
- Microphone and camera are the ones chosen in Windows. If it hears nothing, look there first.
- Claps are tested with typed words and in code, not yet with real hands in a noisy room.
- Playing is new and still a beginner. In two small games made for the test it jumped about half of the boxes, and in a 3D block world it found one tree in about 40 seconds, not every time. Minecraft itself is untested. It refuses work programs, mail, chat, shops and banks, never types into a text field, and stops at a button that sends, buys or deletes. It refuses games where you play against other people, because they can close your account for it.
- Subtitles are heard by a speech model on your PC, so a word may be wrong. With music under the voice it finds no pauses to cut.
- Hand signs need extra files that this package does not include.

## The first film

<a href="media/claudedive.mp4"><img src="media/first-film.webp" width="420" alt="The first film: the creature dives and fills in a form, makes a table, turns up the music and opens the visualizer"></a>

Made before the one at the top. Its windows are drawn and the test result in it is staged, not a real run. [Watch it with sound](media/claudedive.mp4)

## Thanks

[whisper.cpp](https://github.com/ggml-org/whisper.cpp) for speech, [FFmpeg](https://ffmpeg.org) for sound, and [auto-backlight-for-thinkpad](https://github.com/pspatel321/auto-backlight-for-thinkpad) and [kb_light](https://github.com/valinet/kb_light) for how ThinkPad keyboard lights are reached.

Film music: "Happy Beats, Business Moves Vol. 1" by Sascha Ende, [ende.app](https://ende.app/en), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), rearranged. Sounds: Kenney and unicae_games, CC0. The site, the game, the trip plan and the painted scenes in it are real results; files are samples, some windows are redrawn and waiting time is cut.

[MIT](LICENSE) © 2026 mylo-2001
