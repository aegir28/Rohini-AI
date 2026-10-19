import { z } from "zod";
import { ChatHistorySchema, ChatKindSchema, ChatMessageSchema, ReportLanguageSchema } from "@/domain/schemas";
import type { ChatHistory } from "@/domain/types";

/** Wire <-> domain for /cases/{id}/chat. Strict snake_case wire; optional means ABSENT (never null). */
export const ChatMessageWireSchema = z.strictObject({
  id: z.string().min(1),
  role: z.enum(["user", "assistant"]),
  kind: ChatKindSchema,
  text: z.string().min(1),
  created_at: z.string(),
  language: ReportLanguageSchema.optional(),
  section: z.string().optional(),
  sources: z.array(z.strictObject({ id: z.string(), title: z.string() })).optional(),
});

export const ChatHistoryWireSchema = z.strictObject({
  messages: z.array(ChatMessageWireSchema),
  remaining: z.number().int().min(0),
  limit: z.number().int().min(1),
});

export function decodeChat(wire: unknown): ChatHistory {
  const w = ChatHistoryWireSchema.parse(wire);
  return ChatHistorySchema.parse({
    messages: w.messages.map((m) =>
      ChatMessageSchema.parse({
        id: m.id,
        role: m.role,
        kind: m.kind,
        text: m.text,
        createdAt: m.created_at,
        language: m.language ?? "en",
        section: m.section,
        sources: m.sources ?? [],
      }),
    ),
    remaining: w.remaining,
    limit: w.limit,
  });
}
