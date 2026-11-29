---
name: read-linkedin
description: "Read-only: check Mariana's LinkedIn inbox and summarize recruiter and job messages. Use when she asks about LinkedIn messages, recruiters reaching out, or her LinkedIn inbox."
---

# Read LinkedIn

Follow the linkedin-basics skill first.

**Needs:** the browser, signed in to LinkedIn.
**Never:** replies, sends, archives, or opens links found in messages.

## Each run
1. Open `https://www.linkedin.com/messaging/` and return `main`'s `innerText`: the
   conversation list, with each person's name, latest line, time and unread marker.
2. Pick the threads that matter: recruiters, hiring managers and anyone writing about a
   role, plus anything unread. Skip ads, sponsored InMail and social chat unless she asks.
3. Open at most 5 of them, by clicking the row (snapshot to find it by the person's
   name). Read the thread's text and note its URL, `/messaging/thread/<id>/`.
4. Stop there unless she asks for more.

Opening a thread marks it read on LinkedIn, and so does the newest thread the inbox opens
by itself. Say which threads you opened.

## What it sends
One line per thread: who (name, company), the role, what they want, when, whether it
needs a reply, and the thread link. What needs her goes first. Nothing relevant: say so
in one line.
