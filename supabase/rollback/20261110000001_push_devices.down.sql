-- Reverses 20261110000001_push_devices.sql. Registered phones are dropped (people turn notifications on again).
drop function if exists public.push_device_forget(text);
drop function if exists public.push_devices_for_owner(uuid);
drop function if exists public.push_device_unregister(text);
drop function if exists public.push_device_register(text, text);
drop table if exists public.push_devices;
