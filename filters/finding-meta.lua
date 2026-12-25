-- Voegt een gestyled header-blok in op finding- en exploit-detailpagina's:
-- zwarte balk met severity-badge + titel, gevolgd door een metadata-tabel.
-- Verbergt het standaard Quarto-titelblok (#title-block-header).
--
-- Wordt toegepast via docs/reports/*/findings/_metadata.yml
--                 en docs/reports/*/uitgevoerde-exploits/_metadata.yml

function Pandoc(doc)
  local meta = doc.meta
  if not meta.severity then return doc end

  local function str(val)
    if not val then return "" end
    return pandoc.utils.stringify(val)
  end

  local title     = str(meta.title)
  local severity  = str(meta.severity):lower()

  -- Bouw rijen op basis van aanwezige velden
  local rows = {}
  rows[#rows+1] = '<tr><td>Severity</td><td><span class="sev-' .. severity .. '">' .. severity:upper() .. '</span></td></tr>'

  local owasp = str(meta.owasp)
  if owasp ~= "" then
    rows[#rows+1] = '<tr><td>OWASP</td><td>' .. owasp .. '</td></tr>'
  end

  local component = str(meta.component)
  if component ~= "" then
    rows[#rows+1] = '<tr><td>Component</td><td>' .. component .. '</td></tr>'
  end

  local target = str(meta.target)
  if target ~= "" then
    rows[#rows+1] = '<tr><td>Target</td><td>' .. target .. '</td></tr>'
  end

  local duration = str(meta.duration)
  if duration ~= "" then
    rows[#rows+1] = '<tr><td>Uitvoeringstijd</td><td>' .. duration .. '</td></tr>'
  end

  local html = table.concat({
    '<style>#title-block-header { display: none; }</style>',
    '<div class="finding-detail-header">',
    '  <div class="finding-card-header">',
    '    <span class="sev-' .. severity .. '">' .. severity:upper() .. '</span>',
    '    &mdash; ' .. title,
    '  </div>',
    '  <table class="finding-card-meta">',
    '    ' .. table.concat(rows, '\n    '),
    '  </table>',
    '</div>',
  }, "\n")

  table.insert(doc.blocks, 1, pandoc.RawBlock("html", html))
  return doc
end
