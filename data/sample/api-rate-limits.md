# Public API Rate Limits

Rate limits for the Nimbus Platform public REST API (synthetic example corpus).

## Limits per plan

| Plan       | Sustained limit          | Burst                         |
|------------|--------------------------|-------------------------------|
| Free       | 60 requests per minute   | 2x for up to 10 seconds       |
| Pro        | 600 requests per minute  | 2x for up to 10 seconds       |
| Enterprise | Custom, set per contract | Agreed with the account team  |

Limits apply per API key, not per IP address.

## Response headers

Every response includes these headers:

- `X-RateLimit-Limit`: the sustained limit for the key
- `X-RateLimit-Remaining`: requests left in the current window
- `X-RateLimit-Reset`: Unix timestamp when the window resets

## When a limit is exceeded

The API returns HTTP 429 Too Many Requests with a `Retry-After` header giving the number of
seconds to wait. Clients should back off exponentially with jitter and must not retry
before `Retry-After` has elapsed.

## Requesting a higher limit

Pro customers can request a temporary increase of up to 3x for planned events, such as a
product launch, by opening a support ticket at least 5 business days in advance.
