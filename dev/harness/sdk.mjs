// Simulated « @microsoft/copilot-sdk/extension » for dev/e2e_canvas.mjs: the canvas extension runs as in the app,
// without the app. The test provides the session (globalThis.__studioHarness.makeSession) and reads what the extension
// declared (globalThis.__studioHarness.options).
export class CanvasError extends Error {
    constructor(code, message) {
        super(message);
        this.code = code;
    }
}

export const createCanvas = (definition) => definition;

export async function joinSession(options = {}) {
    const harness = (globalThis.__studioHarness ||= {});
    harness.options = options;
    harness.session = harness.makeSession ? harness.makeSession() : {};
    return harness.session;
}
