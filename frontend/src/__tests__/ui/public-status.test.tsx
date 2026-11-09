import { describe, expect, it } from "vitest";
import { conversationStage } from "@/lib/chat/stages";

describe("attachments are optional", () => {
  it("lets a case with no reports be reviewed from the written description", () => {
    expect(conversationStage("awaiting_upload", 0, false)).toMatchObject({ canAddReports: true, canReview: true });
    expect(conversationStage("draft", 0, false).canReview).toBe(true);
  });
  it("still blocks a second start while a review runs or after it finished", () => {
    expect(conversationStage("processing", 0, false).canReview).toBe(false);
    expect(conversationStage("complete", 0, true).canReview).toBe(false);
  });
});
