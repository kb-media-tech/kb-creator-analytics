# Importações observadas

O coletor aceita um manifesto privado opcional `state/observed-imports.json`, com
`schema_version: 1` e `files: [{path, sha256}]`. Cada caminho aponta para
`external/observed-<nome>.json`; o SHA-256 é do JSON canônico do snapshot inteiro.
Ausência do manifesto preserva o comportamento anterior. Má integridade, colisão
com ID de fonte configurada, datas inválidas ou unidade incompatível bloqueiam a
promoção inteira. O produtor deve ler uma revisão imutável, conciliar o manifesto
existente e gravar snapshot e manifesto juntos com compare-and-swap da revisão.

Esta versão aceita apenas resumos agregados de busca web observados por
`gsc_wizard.get_site_summary`. O snapshot declara `schema_version`, `source_id`,
`kind: search_console`, `collection_mode: observed_import`, `collected_at`,
`period: {start,end}`, `timezone: America/Los_Angeles`, `coverage: observed_aggregate`,
`limits`, `provenance` e `rows`. Há uma linha de totais com `clicks`, `impressions`,
`ctr_percent` (0–100) e `avg_position`. Os totais são os fornecidos pelo resumo,
sem somar linhas dimensionais. A proveniência contém `provider: gsc_wizard`,
`tool: get_site_summary`, `property`, `search_type: web`, `data_source` e
`settled_through`. Não transportar conta pessoal, tokens ou respostas irrestritas.

O job existente lê esses arquivos, inclui a evidência nos contextos e registra
`observed_import` na cobertura. Ele não consulta o plugin nem renova o snapshot;
OAuth oficial permanece independente e exige autorização própria. O timestamp
observado nunca é renovado pela coleta agendada. Após 48 horas, a cobertura fica
`observed_import_stale` e a recuperação padrão rejeita o contexto por validade.
O consumidor pode solicitar explicitamente até 168 horas usando o contrato de
recuperação existente. Um snapshot histórico não certifica a primeira quinzena
seguinte, receita, sessões, atribuição individual ou tráfego de outro host.

Os contextos citam o caminho privado, os ponteiros de totais, período, fuso,
limites e proveniência, sempre com a revisão do armazém usada na consulta.
O SHA detecta alteração acidental; não é assinatura independente do provedor.
O relatório de negócio continua `awaiting_sources` enquanto a telemetria de
primeira parte não estiver autorizada. Cobertura SEO observada e conexão OAuth
contínua são estados diferentes.

Para atualização, preserve os outros imports e arquivos privados; substitua a
entrada do mesmo snapshot apenas após conferir a revisão esperada. Não gerar
artefatos ou logs públicos com dados reais. A importação inicial deve chegar por
PR privado; o coletor só passa a consumi-la depois da revisão e do merge.
