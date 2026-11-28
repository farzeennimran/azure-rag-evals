# Deployment Policy

How code reaches production at Nimbus Platform (synthetic example corpus).

## Deployment windows

Production deployments are allowed Monday to Thursday between 09:00 and 16:00 UTC. No
deployments on Fridays, weekends or public holidays, and none during a declared change
freeze. Emergency fixes for an active SEV1 or SEV2 incident are exempt from the window.

## Approvals

Every change needs one approving review from a code owner before merge. Hotfixes deployed
outside the normal window need two approvals, one of which must come from the on-call
Incident Commander.

## Canary releases

All services roll out through a canary stage. The new version first receives 5% of traffic
for 30 minutes. The rollout is automatically rolled back if, during the canary stage, the
HTTP 5xx error rate exceeds 1% or p95 latency rises by more than 20% compared with the
stable version.

## Rolling back

Any engineer may roll back a deployment without asking for permission. Use:

```
nimbusctl rollout undo <service-name>
```

After a rollback, post in #deployments with the service name, the version rolled back and a
link to the incident or ticket.

## Database migrations

Schema migrations must be backward compatible with the currently running version, so that
application rollbacks never require a database rollback. Destructive changes such as
dropping a column happen in a separate release at least one week later.
