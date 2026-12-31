# What was tested, and the limits

[← Back to the README](../README.md) · [Ελληνικά](tested.el.md)

What each system can do stands in the [README](../README.md#windows-mac-and-linux).

## Known limits

- Tested on **one** Windows 11 laptop. Windows 10, ARM processors and desktop PCs are supported in the code but untested.
- New in 1.9.0: Wayland was tried on two computers of GitHub without a screen, with GNOME and with Sway: finding windows, pressing buttons and filling fields. The picture that you choose was tried with Sway, where a small program marked the part of the screen instead of a person. KDE and a real screen are untested. Games, `/live`, the key for speaking and work by the picture need an X11 session.
- The Control Center was pressed on all three systems, on Mac with real mouse presses on the computers of GitHub. Memory and processor use were measured on one Windows laptop, for 1.8.0.
- It sometimes takes talk with other people for an order. Hold `Ctrl+Alt+D` while you speak and it hears only that.
- `/hidden` works only on pages without sign-in. It does not work in Windows programs, and some websites turn it away.
- `/server` does not press buttons in the Windows programs of this computer, and the way for the phone through it is only for Windows. It does not cut pauses or write subtitles there. Its two containers were built and tested on Linux in Docker on one computer, without signing in to Claude in them. Its jobs with Claude were tested outside Docker. A rented server, Tailscale, a domain name and a real phone on this way are not tested yet.
- New in 0.8.0: the TV was tried on one TCL with Google TV (connecting, opening Netflix, choosing a profile); the rest of its remote only against a pretend TV. It cannot see what the TV shows. Own models were tested with a stand-in server, not yet with a real Ollama, LM Studio or paid OpenRouter model. Home Assistant was tested with a stand-in too, and the greetings with pretend devices.
- New in 0.5.0 and tested so far mostly with test windows and files: marked words, dropped files, tidying, tables, modes and the memory of the screen. Some programs do not give out what is marked.
- An email with a picture is written in the Gmail page and takes about half a minute; other mail pages are untested for this.
- Speed depends on what else is open. On one evening every press took about 2 seconds more than in the table above; the cause was not found.
- Jobs with many steps take longer, and it can stop one step early. Check important results.
- Microphone and camera are the ones chosen in Windows. If it hears nothing, look there first.
- Claps are tested with typed words and in code, not yet with real hands in a noisy room.
- Playing is new and still a beginner. In two small games made for the test it jumped about half of the boxes, and in a 3D block world it found one tree in about 40 seconds, not every time. Minecraft itself is untested. On the Macs of GitHub it sees 17 to 29 pictures a second and jumped over the blocks of the same small game. It refuses work programs, mail, chat, shops and banks, never types into a text field, and stops at a button that sends, buys or deletes. It refuses games where you play against other people, because they can close your account for it.
- Subtitles are heard by a speech model on your PC, so a word may be wrong. With music under the voice it finds no pauses to cut.
- Skills written by others are only guidance for a page here, and cannot press or send anything. In Claude Code they work with its own tools and questions, so use skills you trust.
- Hand signs need extra files that this package does not include.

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
