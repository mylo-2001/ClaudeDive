#!/usr/bin/env node
// npx github:mylo-2001/ClaudeDive            installs or updates
// npx github:mylo-2001/ClaudeDive check      only shows what is there and what is missing
// npx github:mylo-2001/ClaudeDive remove     takes it out
// It only starts the installer that lies beside it. That one lists what it would download and asks.
const { spawnSync } = require("node:child_process");
const { join } = require("node:path");

const wish = (process.argv[2] || "install").toLowerCase().replace(/^-+/, "");
const known = { install: [], add: [], update: [], check: ["-Check"], remove: ["-Uninstall"], uninstall: ["-Uninstall"] };
if (!Object.hasOwn(known, wish) || process.argv.length > 3) {
  console.log("npx github:mylo-2001/ClaudeDive [install | check | remove]");
  process.exit(wish === "help" || wish === "h" ? 0 : 1);
}
let run;
if (process.platform === "win32") {
  const shell = join(process.env.SystemRoot || "C:\\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
  run = [shell, ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", join(__dirname, "install.ps1"), ...known[wish]]];
} else if (wish === "check") {
  run = ["python3", [join(__dirname, "setup-check.py")]];
} else if (wish === "remove" || wish === "uninstall") {
  console.log("ClaudeDive is installed by this command on Windows only.");
  process.exit(1);
} else {
  run = ["sh", [join(__dirname, "install.sh")]];
}
// in its own folder: nothing that lies where the person happens to be is loaded
const r = spawnSync(run[0], run[1], { stdio: "inherit", cwd: __dirname });
if (r.error) console.error(r.error.message);
process.exit(r.status ?? 1);
