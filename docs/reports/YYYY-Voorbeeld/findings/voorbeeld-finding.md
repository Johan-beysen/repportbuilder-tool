---
title: "Reflected XSS op zoekpagina"
severity: high
owasp: A05:2025
component: "/search?q="
---

### Vaststellingen

De parameter `q` in `/search?q=` wordt zonder encoding gereflecteerd in de HTML-response.
Payload `<script>alert(1)</script>` wordt letterlijk teruggegeven in de paginabron.

```
GET /search?q=<script>alert(1)</script> HTTP/1.1
Host: app.voorbeeld.be
```

Response:
```html
<p>Zoekresultaten voor: <script>alert(1)</script></p>
```

### Impact

Een aanvaller kan via een kwaadaardige link JavaScript uitvoeren in de browser van het slachtoffer.
Dit maakt sessiediefstal, credential harvesting en verdere aanvallen mogelijk.

### Aanbevelingen

- Codeer alle gebruikersinvoer voor output (HTML entity encoding).
- Implementeer een strikte Content Security Policy (CSP).
- Gebruik een web application framework dat automatisch output escaping toepast.

### Referenties

- [OWASP XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [CWE-79: Improper Neutralization of Input During Web Page Generation](https://cwe.mitre.org/data/definitions/79.html)
