# Snippets

Herbruikbare tekstblokken voor pentest rapporten.
Invoegen in een rapport via Quarto's `include`-shortcode:

```markdown
{{< include ../../snippets/boilerplate/confidentiality.md >}}
```

## Structuur

| Map | Inhoud |
|-----|--------|
| `boilerplate/` | Vertrouwelijkheid, scope-taal, intro-alinea's |
| `methodology/` | Testmethodologie-beschrijvingen (OWASP, PTES, …) |
| `findings/` | Veelvoorkomende finding-beschrijvingen |
| `remediation/` | Standaard remediatie-adviezen per categorie |
