#!/usr/bin/env node
// npx github:mylo-2001/ClaudeDive            installs or updates
// npx github:mylo-2001/ClaudeDive check      only shows what is there and what is missing
// npx github:mylo-2001/ClaudeDive remove     takes it out
//   -windows, -linux, -mac   the system. Without it the right one is found. Only the files of that system are installed.
// It only starts the installer that lies beside it. That one lists what it would download and asks.
const { spawnSync } = require("node:child_process");
const { join } = require("node:path");

const here = { win32: "windows", darwin: "mac", linux: "linux" }[process.platform];
const systems = { windows: "windows", win: "windows", linux: "linux", mac: "mac", macos: "mac", "mac-os": "mac", osx: "mac" };
const known = { install: [], add: [], update: [], check: ["-Check"], remove: ["-Uninstall"], uninstall: ["-Uninstall"] };
const words = process.argv.slice(2).map((x) => x.toLowerCase().replace(/^-+/, ""));
if (words.join(" ") === "mac os") words.splice(0, 2, "mac");
const asked = words.filter((x) => Object.hasOwn(systems, x)).map((x) => systems[x]);
const rest = words.filter((x) => !Object.hasOwn(systems, x));
const wish = rest[0] || "install";
if (!Object.hasOwn(known, wish) || rest.length > 1 || asked.length > 1) {
  console.log("npx github:mylo-2001/ClaudeDive [-windows | -linux | -mac] [install | check | remove]");
  process.exit(wish === "help" || wish === "h" ? 0 : 1);
}
if (!here) {
  console.log("ClaudeDive runs on Windows, Linux and Mac.");
  process.exit(1);
}
if (asked[0] && asked[0] !== here) {
  console.log(`This computer runs ${here}, so the files for ${asked[0]} would not work on it. Leave the choice out and the right one is found.`);
  process.exit(1);
}
let run;
if (process.platform === "win32") {
  const shell = join(process.env.SystemRoot || "C:\\Windows", "System32", "WindowsPowerShell", "v1.0", "powershell.exe");
  run = [shell, ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", join(__dirname, "install.ps1"), ...known[wish]]];
} else if (wish === "check") {
  run = ["sh", [join(__dirname, "install.sh"), "check"]];
} else if (wish === "remove" || wish === "uninstall") {
  run = ["sh", [join(__dirname, "install.sh"), "remove"]];
} else {
  run = ["sh", [join(__dirname, "install.sh")]];
}
// in its own folder: nothing that lies where the person happens to be is loaded
const r = spawnSync(run[0], run[1], { stdio: "inherit", cwd: __dirname });
if (r.error) console.error(r.error.message);
process.exit(r.status ?? 1);
