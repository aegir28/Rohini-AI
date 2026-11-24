"""The ONLY texts the reminder channel may send. Fixed, with no variables: no name, no clinic, no time, no
health detail. The same sentences are what the founder submits for the SMS
DLT content template (company/engineering/reminder-channel.md). Changing a word means re-approval, so the test
pins them. Hindi wording is a draft for a native-speaker check before it is submitted."""

TEMPLATE_KEY = "appointment_day_before_v1"

REMINDER_TEXT: dict[str, str] = {
    "en": "Reminder: you have an appointment tomorrow. To stop these reminders reply STOP. - Rohini AI",
    "hi": "याद दिलाना: कल आपका अपॉइंटमेंट है। ये संदेश रोकने के लिए STOP लिखें। - Rohini AI",
}

# Words that mean "stop". Compared after trimming, lower-casing and removing trailing punctuation.
STOP_WORDS = frozenset({"stop", "unsubscribe", "cancel", "end", "quit", "बंद", "रुको", "रोकें"})


def reminder_text(locale: str) -> str:
    return REMINDER_TEXT["hi" if locale == "hi" else "en"]


def is_stop(text: str) -> bool:
    return text.strip().strip(".!। ").lower() in STOP_WORDS
