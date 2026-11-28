# Incident Response Runbook

This runbook describes how the Nimbus Platform engineering team detects, manages and learns
from production incidents. Nimbus is a fictional company; this corpus is synthetic and exists
to demonstrate retrieval and evaluation.

## Severity levels

Every incident gets a severity as soon as it is declared. Severity can be raised or lowered
as more is learned.

- **SEV1**: full outage or data loss affecting many customers. The primary on-call engineer
  must acknowledge within 5 minutes and an Incident Commander is assigned immediately.
- **SEV2**: a major feature is degraded for many customers, or fully broken for a few.
  Acknowledge within 15 minutes.
- **SEV3**: minor degradation with a workaround available. Handle during business hours.
- **SEV4**: cosmetic issues or internal tooling problems. Track as a normal ticket.

## Roles during an incident

The **Incident Commander (IC)** owns coordination and decisions, not the fix itself. The IC
assigns a **Communications Lead** for any SEV1 or SEV2, who posts customer-facing updates.

The **Operations Lead** drives technical investigation and mitigation and reports progress
to the IC every 15 minutes.

## Communication

For SEV1 and SEV2 incidents the public status page must be updated within 15 minutes of
declaration and then at least every 30 minutes until resolution. Internal updates go to the
#incidents Slack channel.

## Mitigate first, then fix

The priority is to restore service, not to find the root cause. Prefer a rollback, a feature
flag toggle or a traffic shift over a forward fix. Root cause analysis happens after the
incident is resolved.

## Postmortems

A blameless postmortem is required for every SEV1 and SEV2 incident. The draft is due within
5 business days of resolution and is reviewed in the weekly reliability review. Each
postmortem must list action items with an owner and a due date.
