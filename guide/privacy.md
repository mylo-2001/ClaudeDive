# Privacy in detail

[← Back to the README](../README.md) · [Ελληνικά](privacy.el.md)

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
- **Pages with mail, a bank, a payment or a sign-in:** it asks before it looks. On mail and bank pages it also asks before each step. No picture of a bank, payment or sign-in page leaves the computer, only the list of buttons and texts, without card numbers.
- **Paying:** only when you asked it to buy, with a card the shop already has, and with your click after you saw the shop and the amount. A spoken word does not count.
- **Never does:** passwords, card details, sending money to people, accepting terms, signing in, installing programs.
- **Stops** when you move the mouse.

It uses your Claude plan's limits. There is no server of ours and no tracking.
