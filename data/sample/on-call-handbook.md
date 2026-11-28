# On-Call Handbook

Expectations for engineers in the Nimbus Platform on-call rotation (synthetic example corpus).

## Rotation

The rotation is weekly. Handoff happens every Monday at 10:00 UTC. The outgoing engineer
writes handoff notes in the #oncall-handoff channel covering open incidents, noisy alerts and
anything risky planned for the coming week.

Each shift has a primary and a secondary on-call engineer.

## Responding to pages

The primary must acknowledge a page within 10 minutes, at any hour. If the primary does not
acknowledge within 15 minutes the page escalates automatically to the secondary, and after
30 minutes to the engineering manager.

While on call you must be able to reach a laptop with VPN access within 15 minutes.

## Alert hygiene

An alert that fires without needing human action is a bug. Any alert that pages more than
three times in a week without an actionable cause must get a ticket to tune or delete it.

## Compensation and time off

Engineers receive a fixed on-call allowance per week of rotation. If you are paged between
midnight and 06:00 local time, you may start work late the next day without using leave.

## Swapping shifts

Swaps are allowed as long as both engineers agree and the schedule in the paging tool is
updated before the shift starts. Tell your manager about any swap longer than two days.
