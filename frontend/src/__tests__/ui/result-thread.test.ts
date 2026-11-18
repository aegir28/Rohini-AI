import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = readFileSync(join(__dirname, "..", "..", "components/chat/case-conversation.tsx"), "utf8").replace(/\r\n/g, "\n"); // a Windows checkout has CRLF

/**
 * Once the result is here the thread is the answer: the short summary, what was found, the questions. The intake notes
 * (reports added, what was hard to read) and the second-opinion card are not in the thread any more. They sit under
 * "More about this case", so nothing is lost and nothing competes with the answer.
 */
describe("the thread once the result is ready", () => {
  it("hides the intake messages while the result is shown", () => {
    // Neither once the result is shown, nor while a finished review's result is still arriving (no flash of old notes).
    expect(src).toContain("{!stage.hasResults && !settling && (\n          <AssistantMessage>");
    expect(src).toContain("{!stage.hasResults && !settling && issuesBlock}");
    expect(src).toContain("{settling && (");
  });

  it("no longer puts the second-opinion card in the thread, and keeps a link to it under More", () => {
    expect(src).not.toContain("<SecondOpinionCard");
    expect(src).toContain('data-testid="second-opinion-link"');
    expect(src).toContain("{stage.hasResults && issuesNote}");
  });
});
