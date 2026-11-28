# ADR 0002: Keyless authentication everywhere

**Status:** accepted

## Context

Azure OpenAI and Azure AI Search both support API keys. Keys are convenient, but they get
pasted into notebooks, committed by accident, shared across environments and rarely rotated.

## Decision

Disable key auth on both services in Terraform and use Microsoft Entra ID only:

| Where | Identity |
|---|---|
| Developer laptop | `az login` user |
| GitHub Actions | workload identity federation (OIDC), no client secret |
| Container Apps | user-assigned managed identity |

The code uses `DefaultAzureCredential` everywhere, so the same code runs in all three places
unchanged. Access is granted with narrowly scoped RBAC roles (see `infra/rbac.tf`).

## Consequences

- No secrets to store, rotate or leak, and no keys in GitHub.
- A new RBAC assignment can take a few minutes to take effect; the first ingest after
  `terraform apply` may need a retry.
- Whoever runs Terraform needs permission to create role assignments.
