-- Reverses 20261029000001_case_chat_messages.sql (the chat history is dropped with its data).
drop table if exists public.case_chat_messages;
drop function if exists app_private.case_chat_messages_append_only();
