**Ontbrekende security headers**

De applicatie stuurt geen of onvolledige HTTP security headers terug.
Dit vergroot het aanvalsoppervlak voor onder andere clickjacking, MIME-sniffing en XSS.

| Header | Aanbevolen waarde |
|--------|-------------------|
| `Content-Security-Policy` | Strikte allowlist |
| `X-Frame-Options` | `DENY` of `SAMEORIGIN` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Minimale rechten |
