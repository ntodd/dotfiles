# Threat model

## Scope

- Target:
- Revision:
- In scope:
- Out of scope:

## Assets

- <Data, action, session, credential, or state that must be protected.>

## Actors and capabilities

- Anonymous internet:
- Authenticated user:
- Cross-tenant user:
- Admin or operator:
- Internal service:
- Background worker:

## Trust boundaries and data flows

| Boundary | Data crossing | Direction | Validation | Invariant |
|---|---|---|---|---|
| <Network to app> | <Header, cookie, token, body> | <Inbound> | <Parser or check> | <What must hold> |

## Security invariants

- <A token from another issuer is rejected.>
- <A user cannot read another tenant's row.>
- <A stale cache entry cannot grant a new role.>
- <A failed lookup fails closed.>

## Abuse cases and attack trees

| Asset | Abuse case | Preconditions | Candidate attack class |
|---|---|---|---|
| <Session> | <Use another user's session> | <Shared cookie or store> | <Session confusion> |

## Deployment assumptions

- Reverse proxy header behavior:
- Shared session or multi-app node:
- Network exposure:
- Background workers and queues:
- Default and test strategies:
- Feature flags and debug endpoints:
