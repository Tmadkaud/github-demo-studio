// Simulated skills/github-demo-video/capture/login.mjs for dev/e2e_canvas.mjs: no Edge window. Sign-in marks the profile
// and writes "SIGNED IN as e2e-user" after 300 ms; --check reads the mark. Same arguments and status lines as login.mjs.
import fs from "node:fs";
import path from "node:path";

const args = process.argv.slice(2);
const check = args[0] === "--check";
if (check) args.shift();
const [profile, , status] = args;
const log = (m) => fs.appendFileSync(status, `${new Date().toISOString()} ${m}\n`);
const mark = path.join(profile, "e2e-signed-in");
if (check) {
    log(fs.existsSync(mark) ? "SIGNED IN as e2e-user" : "NOT SIGNED IN");
} else {
    log(`login page opened for e2e (profile ${profile})`);
    setTimeout(() => {
        fs.mkdirSync(profile, { recursive: true });
        fs.writeFileSync(mark, "1");
        log("SIGNED IN as e2e-user");
    }, 300);
}
