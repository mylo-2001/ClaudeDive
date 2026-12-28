# ClaudeDive on your own server

For jobs that should go on while your computer is off: websites and small programs, video editing, web research, questions, and routines at a set time. It also lets your phone reach your computer from anywhere.

It does **not** press buttons in the Windows programs of your computer. It works in its own small world on the server.

## What you need

- A Linux server with Docker and about 4 GB of memory
- Your own Claude account. You sign in on the server yourself, through Claude Code
- [Tailscale](https://tailscale.com) on the server, on your computer and on your phone if you want to use that, or a domain name for https

## Set it up

```bash
git clone https://github.com/mylo-2001/ClaudeDive
cd ClaudeDive/server
echo "BIND=$(tailscale ip -4)" > .env      # the private address of the server
docker compose up -d --build
docker compose exec brain claude           # sign in, once, then /exit
docker compose exec brain key              # shows the key
```

On your computer, in ClaudeDive:

```
/server http://100.x.y.z:8787
```

It asks you first, then opens a small window for the key. The key is kept in Windows Credential Manager.

**If it does not come back after a restart of the server**, Tailscale was probably not ready yet: `docker compose up -d`.

**With a domain instead of Tailscale:** leave `BIND` out, point the name at the server, and start it with
`DOMAIN=dive.example.com docker compose --profile https up -d --build`. Then write `/server https://dive.example.com`. This starts a third container, [Caddy](https://caddyserver.com), for the certificate.

## Use it

| You write | What happens |
|---|---|
| `/server make a website for a bakery` | The files come to `Desktop\ClaudeDive\Server` |
| `/server cut the first 10 seconds of holiday.mp4` | Asks before the video goes up |
| `/server every day at 9 find the news about AI` | Runs also with your computer off |
| `/server` | What it is doing now |
| `/server stop` · `/server routines` · `/server routines off` | Stop jobs, see or remove routines |
| `/server phone` · `/server phone off` | Your phone from anywhere, while your computer is on |
| `/server off` | Forgets the server and its key. Routines go on there, so remove them first |

## How it is kept safe

- Two containers. The one with the browser has no sign-in, no key and no files. The one with Claude never opens a web page itself.
- Neither of the two runs as root, and both have a read-only disk apart from their own data.
- Port 8787 answers only on the server itself, unless you set `BIND`. Do not set it to `0.0.0.0`.
- On the web it reads and fills in forms, but it never sends one. For that there is `/hidden` on your computer, which asks you.
- Messages from your phone are locked on the phone and opened on your computer. What passes through the server is locked. But the page on your phone comes from the server too, so someone who takes over the server could change that page and give commands in your name. Use only a server of your own. Sending and deleting still need a click at the computer.
- Whoever has the key can use your server. If it leaks, stop the server, delete the file `token` in its data and start it again.

## Limits

- Jobs use the limits of your own Claude plan.
- Video jobs do not cut silences or make subtitles. Your computer does that.
- Some websites turn away visitors from servers.
