// Simulated gh for dev/e2e_canvas.mjs. It answers like the real gh would for two test accounts, from the token it gets
// (GH_TOKEN): tok-default = e2e-user on github.com, tok-molly = molly_e2e on e2e-tenant.ghe.com. The canvas always calls
// gh api --hostname <host> <endpoint> ...
const args = process.argv.slice(2);
const done = (value) => {
    process.stdout.write((typeof value === "string" ? value : JSON.stringify(value)) + "\n");
    process.exit(0);
};
const fail = (message) => {
    process.stderr.write(`gh: ${message}\n`);
    process.exit(1);
};
if (args[0] === "--version") done("gh version 2.99.0 (e2e)");
if (args[0] !== "api" || args[1] !== "--hostname") fail("unexpected command: " + args.join(" "));
const host = args[2];
const endpoint = args[3];
const user = { "tok-default": { host: "github.com", login: "e2e-user" }, "tok-molly": { host: "e2e-tenant.ghe.com", login: "molly_e2e" } }[process.env.GH_TOKEN || ""];
if (!user || user.host !== host) fail("Bad credentials (HTTP 401)");
if (endpoint === "user") done(user.login);
if (endpoint === "repos/e2e-org/demo-repo") done({ admin: false, maintain: false, push: true, triage: true, pull: true });
if (endpoint === "user/orgs") done(user.login === "molly_e2e" ? ["demo-org", "demo-org-2"] : []);
if (endpoint === "user/memberships/orgs/e2e-org") done({ state: "active", role: "member", organization: { login: "e2e-org" } });
if (endpoint === "graphql") {
    const slug = (args.find((a) => a.startsWith("slug=")) || "").slice(5);
    if (slug === "e2e-ent" && user.login === "molly_e2e") done({ data: { enterprise: { slug, viewerIsAdmin: true } } });
    if (slug === "e2e-scope") {
        process.stdout.write(JSON.stringify({ errors: [{ type: "INSUFFICIENT_SCOPES", message: "Your token has not been granted the required scopes to execute this query. The 'slug' field requires one of the following scopes: ['read:enterprise'], but your token has only been granted the: ['read:org', 'repo']" }] }) + "\n");
        process.exit(1);
    }
    process.stdout.write(JSON.stringify({ data: { enterprise: null }, errors: [{ type: "NOT_FOUND", message: `Could not resolve to an Enterprise with the slug of '${slug}'.` }] }) + "\n");
    process.exit(1);
}
fail("Not Found (HTTP 404)");
