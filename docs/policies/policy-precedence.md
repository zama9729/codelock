# Policy precedence

Deterministic:

1. The project policy must be enabled.
2. The rule must be enabled.
3. The action must be listed on the rule (default mutating actions).
4. The path must match a resource/glob.
5. Highest specificity wins.
6. Equal specificity: later rule in the file wins.
7. No match: ALLOW (unprotected).

Specificity: exact file > folder/`**` glob with a longer literal prefix > broader glob.

Example:

```text
src/**                         ALLOW
src/payroll/**                 PASSWORD
src/payroll/SalaryCalculator.ts BLOCK
```

`src/open.ts` → ALLOW  
`src/payroll/login.ts` → PASSWORD  
`src/payroll/SalaryCalculator.ts` → BLOCK  

`BLOCK` is never bypassed by a temporary unlock.
