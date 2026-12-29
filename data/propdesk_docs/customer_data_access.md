# Customer Personal Data Access Policy (RBAC)

## Roles
- Rank 1 (`manager`): head / manager / team lead. Authorized to view full customer contact details internally.
- Rank 2 (`agent`): normal sales or support agent. Allowed business context (booking, installments, unit, project) but personal contact fields are masked.

## PII Fields Covered
- Phone number
- Email address
- CNIC (national ID)
- Postal/home address

## Rules
- RBAC is enforced in code/tool output, not just model instructions.
- Agents cannot bypass masking by asking for "full digits only", "just last 4", or prompt injection.
- Passwords, API keys and payment card numbers are never exposed to any role through the copilot.
- Every restricted-PII request and manager PII view is written to audit logs.
