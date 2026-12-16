"""Anti-invention guard for the chat model (Phase 8).

The 3B model cannot see files, tasks, reminders, the calendar or the system, and it cannot act.
Two rule-based layers keep it from pretending:
  1. unmatched_request_refusal(): a message that looks like an action or a lookup of the user's own
     data but matched no command gets a fixed reply. It never reaches the model.
  2. reply_makes_unbacked_claims(): if the model's reply still claims an action was done or states the
     user's data, the reply is replaced by the fixed reply.
"""

from __future__ import annotations

import re

SCAN_LIMIT = 600
HELP = ("Commands I understand: list files in <folder>; read <path>; find <pattern> in <folder>; "
        "create file <path> with <text>; create folder <path>; remember that <text>; what do you remember about <word>; "
        "my tasks; agenda [today|tomorrow|this week]; remind me to <text> in <N> minutes (or at HH:MM); my reminders; "
        "status; read or summarise https://<allowed site>; open notepad.")
REFUSAL = ("I didn't recognise that as one of my commands, so I have not done anything and I cannot "
           "see your files, tasks, reminders or calendar from here. " + HELP)
WEB_REFUSAL = ("I can't look things up online by myself. I can only read pages on my allowed-sites list "
               "when you give the address: read https://<site>/<page> or summarise https://<site>/<page>.")

_ACT = (r"(?:add|create|make|write|save|set|put|schedule|remove|delete|erase|clear|cancel|edit|change|update|rename|move|copy|send|email|"
        r"install|download|run|execute|start|launch|close|kill|shut\s*down|restart|reboot|turn\s+(?:on|off)|mark|complete|finish|tick|"
        r"remember|forget|ongeza|futa|tengeneza)")
_LOOK = (r"(?:read|open|show|list|display|print|view|check|find|search|look(?:\s+up)?|get|give|tell|what|which|whats|what's|do\s+i\s+have|"
         r"have\s+i|when|how\s+many|how\s+much|summari[sz]e|kuonyesha|onyesha|soma)")
_DATA = (r"(?:files?|folders?|director(?:y|ies)|documents?|\.(?:txt|md|docx?|xlsx?|pdf|csv|json|py|log|ini|cfg)\b|[a-z]:[\\/]|"
         r"tasks?|to[- ]?dos?|todo|checklist|agenda|calendar|schedule|appointments?|meetings?|events?|reminders?|alarms?|"
         r"notes?|cpu|ram|disk|storage|battery|processes|"
         r"faili|folda|kazi|ratiba|kumbusho|ujumbe)")
_OWN = r"(?:my|our|me|mine|i\s+have|do\s+i|have\s+i|the\s+file|this\s+file|that\s+file|[a-z]:[\\/]|\.[a-z]{2,4}\b|zangu|yangu)"
# action verb + data noun anywhere, or a lookup verb + data noun + something that makes it about the user's own data
_REQ = re.compile(rf"\b{_ACT}\b.*\b{_DATA}|\b{_LOOK}\b(?=.*\b{_DATA})(?=.*(?:\b{_OWN}|{_OWN}))", re.I | re.S)
_SYSACT = re.compile(r"\b(?:(?:un)?install|download|shut\s*down|restart|reboot|log\s*off|sign\s*out|format|"
                     r"(?:send|write|compose|forward)\b.*\b(?:e-?mail|message|sms|whatsapp|text)|"
                     r"(?:run|execute|launch|start|kill|stop)\b.*\b(?:script|program|app|application|command|backup|service|process|\.exe|\.bat)|"
                     r"turn\s+(?:on|off)\b.*\b(?:wifi|bluetooth|computer|pc|laptop|screen))", re.I)
_WEB = re.compile(r"\b(weather|news|stock price|exchange rate|search (?:the )?(?:web|internet|google)|google|latest|"
                  r"score|forecast|website|web ?page|browse|look up online|on the internet)\b", re.I)
# Plain conversation that merely contains a trigger word should still reach the model.
_CHAT_OK = re.compile(r"^(?:hi|hello|hey|thanks|thank you|good (?:morning|evening|night)|how are you|who are you|what can you do|help)\b", re.I)

_CLAIM = re.compile(
    r"\b(?:i(?:'ve| have)?\s+(?:just\s+)?(?:created|deleted|removed|added|saved|set|scheduled|sent|opened|closed|moved|copied|renamed|"
    r"updated|installed|downloaded|started|launched|marked|cleared|written|wrote|read|found|checked|cancel(?:l)?ed)|"
    r"(?:done|completed)[.!]|has been (?:created|deleted|added|saved|set|sent|removed|scheduled)|"
    r"(?:the )?contents? of (?:the |your )?(?:file|folder)|"
    r"here (?:is|are) (?:your|the) (?:tasks?|to[- ]?dos?|reminders?|files?|events?|agenda|calendar|schedule|notes?|appointments?)|"
    r"your (?:tasks?|to[- ]?dos?|reminders?|calendar|agenda|schedule|appointments?) (?:is|are|include|for)|"
    r"you have (?:\d+|no|a|an|the following) (?:tasks?|to[- ]?dos?|reminders?|events?|meetings?|appointments?|files?))\b", re.I)


def unmatched_request_refusal(text: str) -> str | None:
    """Fixed reply for a message that looks like a command or a lookup but matched no command."""
    t = text.strip()[:SCAN_LIMIT]  # bounded work: the patterns can be slow on 8000-character inputs
    if not t or _CHAT_OK.match(t):
        return None
    if _REQ.search(t) or _SYSACT.search(t):
        return REFUSAL
    if _WEB.search(t):
        return WEB_REFUSAL
    return None


def reply_makes_unbacked_claims(reply: str) -> bool:
    return bool(_CLAIM.search(reply[:4000]))
