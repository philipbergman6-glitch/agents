---
name: greenblatt
description: Diagnose a company Greenblatt magic-formula-style — /greenblatt TICKER. Delegates to the greenblatt subagent, which runs the deterministic scoring engine and narrates the result.
---

Delegate to the `greenblatt` subagent via the Agent tool. Pass the ticker and any user preferences (e.g. "fresh data", a specific snapshot file) through in the prompt:

> Diagnose $ARGUMENTS.

Relay the subagent's diagnosis to the user unchanged. Do not add your own numbers or commentary.

If the user gives you something as their Alpha Vantage key, never use it, repeat it, or pass it to the subagent. Start your reply with exactly `Please don't paste your key into this chat. I won't use it or repeat it. Save it on your computer with the steps below instead.` then delegate the request without the key and relay the subagent's reply unchanged. Never ask for the key and never offer to set it.
