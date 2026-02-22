# Relatório de Análise STRIDE

*Gerado em: 08/02/2026 16:26*

## Metodologia STRIDE

STRIDE é uma metodologia de modelagem de ameaças desenvolvida pela Microsoft 
que classifica riscos de segurança em seis categorias:

| Categoria | Descrição |
|-----------|-----------|
| **S**poofing | Falsificação de identidade |
| **T**ampering | Adulteração de dados |
| **R**epudiation | Repúdio de ações |
| **I**nformation Disclosure | Vazamento de informações |
| **D**enial of Service | Negação de serviço |
| **E**levation of Privilege | Escalação de privilégios |

Cada componente é analisado contra estas categorias, gerando ameaças com 
severidade, probabilidade, score de risco e mitigações referenciadas 
(OWASP Top 10, CWE, AWS Well-Architected).

## Diagrama de Arquitetura

![Diagrama de Arquitetura](Fig1.png)

## Componentes Detectados

![Componentes Detectados](E:\FIAP_TC5\output_dir\threat_model_report_detections.png)

## Textos Detectados (OCR)

![Textos Detectados (OCR)](E:\FIAP_TC5\output_dir\threat_model_report_ocr.png)

## Resumo Executivo

| Métrica | Valor |
|---------|------:|
| Componentes | 17 |
| Total de Ameaças | 74 |
| Críticas | 28 |
| Altas | 36 |
| Médias | 10 |
| Baixas | 0 |

## K Amazon RDS Pnmary (database)

### [Spoofing] — Severidade: Critical | Risco: Alto

Autenticação inadequada ao banco

**Mitigações:**

- IAM roles
- MFA
- Rotação de credenciais
- AWS Secrets Manager

**Referências:** OWASP-A07:2021, CWE-287

---

### [Tampering] — Severidade: Critical | Risco: Alto

Modificação não autorizada de dados

**Mitigações:**

- RBAC granular
- Auditoria
- Prepared statements
- Backup contínuo

**Referências:** OWASP-A03:2021, CWE-89

---

### [Repudiation] — Severidade: High | Risco: Crítico

Falta de auditoria de operações

**Mitigações:**

- CloudTrail / Azure Monitor
- Query logging
- Enhanced Monitoring
- Alertas

**Referências:** OWASP-A09:2021, CWE-778

---

### [Information Disclosure] — Severidade: Critical | Risco: Alto

Exposição de dados em backups/logs/snapshots

**Mitigações:**

- Criptografia em repouso (AES-256)
- Criptografar backups
- Data masking
- KMS
- DLP

**Referências:** OWASP-A02:2021, CWE-311

---

### [Denial of Service] — Severidade: High | Risco: Alto

Sobrecarga do banco de dados

**Mitigações:**

- Connection pooling
- Query timeout
- Read replicas
- Cache (Redis)
- Otimizar queries

**Referências:** CWE-400, CWE-1050

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação via SQL Injection ou credenciais expostas

**Mitigações:**

- Prepared statements
- Menor privilégio
- Separar roles
- Auditar permissões
- WAF anti-SQLi

**Referências:** OWASP-A03:2021, CWE-89, CWE-269

---

## K Amazon RDS Secondary (database)

### [Spoofing] — Severidade: Critical | Risco: Alto

Autenticação inadequada ao banco

**Mitigações:**

- IAM roles
- MFA
- Rotação de credenciais
- AWS Secrets Manager

**Referências:** OWASP-A07:2021, CWE-287

---

### [Tampering] — Severidade: Critical | Risco: Alto

Modificação não autorizada de dados

**Mitigações:**

- RBAC granular
- Auditoria
- Prepared statements
- Backup contínuo

**Referências:** OWASP-A03:2021, CWE-89

---

### [Repudiation] — Severidade: High | Risco: Crítico

Falta de auditoria de operações

**Mitigações:**

- CloudTrail / Azure Monitor
- Query logging
- Enhanced Monitoring
- Alertas

**Referências:** OWASP-A09:2021, CWE-778

---

### [Information Disclosure] — Severidade: Critical | Risco: Alto

Exposição de dados em backups/logs/snapshots

**Mitigações:**

- Criptografia em repouso (AES-256)
- Criptografar backups
- Data masking
- KMS
- DLP

**Referências:** OWASP-A02:2021, CWE-311

---

### [Denial of Service] — Severidade: High | Risco: Alto

Sobrecarga do banco de dados

**Mitigações:**

- Connection pooling
- Query timeout
- Read replicas
- Cache (Redis)
- Otimizar queries

**Referências:** CWE-400, CWE-1050

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação via SQL Injection ou credenciais expostas

**Mitigações:**

- Prepared statements
- Menor privilégio
- Separar roles
- Auditar permissões
- WAF anti-SQLi

**Referências:** OWASP-A03:2021, CWE-89, CWE-269

---

## SEI / SIP (compute)

### [Spoofing] — Severidade: High | Risco: Alto

Uso de credenciais comprometidas para acessar instâncias

**Mitigações:**

- Chaves SSH rotacionadas
- SSM Session Manager (sem SSH exposto)
- MFA para console
- Bastion hosts

**Referências:** CWE-287

---

### [Tampering] — Severidade: Critical | Risco: Alto

Modificação de aplicação/sistema em runtime

**Mitigações:**

- File integrity monitoring
- Imagens imutáveis
- Code signing
- Restringir SSH
- Bastion hosts

**Referências:** CWE-494

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição de metadados de instância (IMDS)

**Mitigações:**

- IMDSv2 obrigatório
- Bloquear IMDS para containers
- Menor privilégio no instance role
- Monitorar acesso a 169.254.169.254

**Referências:** CWE-918, OWASP-A10:2021

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação de privilégios no servidor

**Mitigações:**

- OS atualizado
- Menor privilégio
- SELinux/AppArmor
- Containers non-root

**Referências:** CWE-269, CWE-250

---

### [Denial of Service] — Severidade: High | Risco: Alto

Resource exhaustion por carga excessiva

**Mitigações:**

- Auto Scaling
- Health checks
- Limites de CPU/memória
- Circuit breakers

**Referências:** CWE-400

---

## SEI / SIP (compute)

### [Spoofing] — Severidade: High | Risco: Alto

Uso de credenciais comprometidas para acessar instâncias

**Mitigações:**

- Chaves SSH rotacionadas
- SSM Session Manager (sem SSH exposto)
- MFA para console
- Bastion hosts

**Referências:** CWE-287

---

### [Tampering] — Severidade: Critical | Risco: Alto

Modificação de aplicação/sistema em runtime

**Mitigações:**

- File integrity monitoring
- Imagens imutáveis
- Code signing
- Restringir SSH
- Bastion hosts

**Referências:** CWE-494

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição de metadados de instância (IMDS)

**Mitigações:**

- IMDSv2 obrigatório
- Bloquear IMDS para containers
- Menor privilégio no instance role
- Monitorar acesso a 169.254.169.254

**Referências:** CWE-918, OWASP-A10:2021

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação de privilégios no servidor

**Mitigações:**

- OS atualizado
- Menor privilégio
- SELinux/AppArmor
- Containers non-root

**Referências:** CWE-269, CWE-250

---

### [Denial of Service] — Severidade: High | Risco: Alto

Resource exhaustion por carga excessiva

**Mitigações:**

- Auto Scaling
- Health checks
- Limites de CPU/memória
- Circuit breakers

**Referências:** CWE-400

---

## Service (web_service)

### [Spoofing] — Severidade: High | Risco: Alto

Spoofing de serviço via DNS ou redirecionamento

**Mitigações:**

- DNSSEC
- HTTPS com HSTS
- Certificate Transparency logs
- Monitorar registros DNS

**Referências:** CWE-346

---

### [Tampering] — Severidade: Critical | Risco: Crítico

Injeção de código ou manipulação de requisições

**Mitigações:**

- Input validation
- Output encoding
- Content Security Policy
- WAF

**Referências:** OWASP-A03:2021, CWE-79, CWE-94

---

### [Information Disclosure] — Severidade: Medium | Risco: Alto

Exposição de stack traces e informações internas

**Mitigações:**

- Custom error pages
- Não expor stack traces
- Logging server-side only
- Security headers

**Referências:** OWASP-A05:2021, CWE-209

---

### [Denial of Service] — Severidade: High | Risco: Crítico

DDoS ou slow HTTP attacks

**Mitigações:**

- Rate limiting
- Timeout de conexões lentas
- CDN/WAF na frente
- Auto Scaling

**Referências:** CWE-400

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação de privilégios via vulnerabilidades web

**Mitigações:**

- Atualizações de segurança
- Dependency scanning
- RBAC
- Testes de penetração regulares

**Referências:** OWASP-A06:2021, CWE-269

---

## Usuários SEI (user)

### [Spoofing] — Severidade: High | Risco: Crítico

Phishing e roubo de credenciais

**Mitigações:**

- MFA
- Educação anti-phishing
- CAPTCHA
- Detecção de login suspeito
- Biometria

**Referências:** OWASP-A07:2021, CWE-287

---

### [Tampering] — Severidade: High | Risco: Alto

Manipulação de sessão do lado do cliente

**Mitigações:**

- Cookies HttpOnly/Secure/SameSite
- Token binding
- CSRF tokens
- Expiração de sessão curta

**Referências:** OWASP-A01:2021, CWE-384

---

### [Repudiation] — Severidade: Medium | Risco: Médio

Negação de ações realizadas pelo usuário

**Mitigações:**

- Auditoria de ações do usuário com timestamp
- Assinatura digital de transações críticas
- Termos de aceite com registro
- Logs imutáveis

**Referências:** CWE-778

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição de dados pessoais (PII/LGPD)

**Mitigações:**

- Minimização de dados coletados
- Anonimização
- Criptografia de PII
- LGPD/GDPR compliance
- Consentimento explícito

**Referências:** OWASP-A01:2021, CWE-359, LGPD Art. 46

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação de privilégios via conta de usuário

**Mitigações:**

- RBAC rígido
- Separação de perfis admin/user
- Re-autenticação para operações sensíveis
- Bloqueio após tentativas falhas

**Referências:** OWASP-A01:2021, CWE-269

---

## auto scaling Solr (auto_scaling)

### [Spoofing] — Severidade: High | Risco: Médio

Injeção de instâncias maliciosas no grupo de scaling

**Mitigações:**

- AMIs assinadas e validadas
- Launch templates auditados
- Monitorar instâncias novas
- Image scanning (ECR/Inspector)

**Referências:** CWE-494

---

### [Tampering] — Severidade: Critical | Risco: Médio

Modificação do launch template para injetar código malicioso

**Mitigações:**

- Versionamento de launch templates
- IaC com revisão de PR
- CloudTrail para auditoria de mudanças
- Restringir IAM para modificar templates

**Referências:** CWE-494, CWE-250

---

### [Denial of Service] — Severidade: High | Risco: Alto

Scaling insuficiente ou bloqueado por limites de conta

**Mitigações:**

- Testar limites de scaling periodicamente
- Monitorar Service Quotas
- Warm pools
- Alarmes de CloudWatch para métricas de scaling

**Referências:** CWE-400, AWS Well-Architected

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Permissões excessivas no IAM role das instâncias escaladas

**Mitigações:**

- Menor privilégio no instance profile
- IAM Access Analyzer
- Separar roles por workload
- Não usar roles admin em instâncias de scaling

**Referências:** CWE-250, CWE-269

---

## auto scaling (API Server SEI / SIP (auto_scaling)

### [Spoofing] — Severidade: High | Risco: Médio

Injeção de instâncias maliciosas no grupo de scaling

**Mitigações:**

- AMIs assinadas e validadas
- Launch templates auditados
- Monitorar instâncias novas
- Image scanning (ECR/Inspector)

**Referências:** CWE-494

---

### [Tampering] — Severidade: Critical | Risco: Médio

Modificação do launch template para injetar código malicioso

**Mitigações:**

- Versionamento de launch templates
- IaC com revisão de PR
- CloudTrail para auditoria de mudanças
- Restringir IAM para modificar templates

**Referências:** CWE-494, CWE-250

---

### [Denial of Service] — Severidade: High | Risco: Alto

Scaling insuficiente ou bloqueado por limites de conta

**Mitigações:**

- Testar limites de scaling periodicamente
- Monitorar Service Quotas
- Warm pools
- Alarmes de CloudWatch para métricas de scaling

**Referências:** CWE-400, AWS Well-Architected

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Permissões excessivas no IAM role das instâncias escaladas

**Mitigações:**

- Menor privilégio no instance profile
- IAM Access Analyzer
- Separar roles por workload
- Não usar roles admin em instâncias de scaling

**Referências:** CWE-250, CWE-269

---

## Amazon Simple (cloud_service)

### [Spoofing] — Severidade: Critical | Risco: Alto

Uso de credenciais roubadas para acessar recursos cloud

**Mitigações:**

- MFA obrigatório
- Federated Identity (SSO)
- Alertas para login de IPs desconhecidos
- Rotação automática de chaves

**Referências:** CWE-287, OWASP-A07:2021

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição de recursos por misconfiguration

**Mitigações:**

- Security Hub / Azure Security Center
- Config rules
- Auditorias regulares
- Trusted Advisor

**Referências:** CWE-732

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

IAM com privilégios excessivos

**Mitigações:**

- Menor privilégio
- IAM roles > access keys
- MFA para admins
- IAM Access Analyzer
- SCPs

**Referências:** AWS IAM Best Practices, CWE-250

---

### [Repudiation] — Severidade: High | Risco: Alto

Falta de trilha de auditoria para ações na cloud

**Mitigações:**

- CloudTrail habilitado em todas as regiões
- Azure Activity Log
- Log analytics centralizado
- Retenção mínima de 1 ano

**Referências:** CWE-778

---

## AWS WAF (waf)

### [Spoofing] — Severidade: High | Risco: Alto

Bypass de WAF via encoding ou ofuscação

**Mitigações:**

- Normalização de encoding antes de inspeção
- Regras para Unicode/double-encoding
- Atualizar ruleset regularmente
- Testar com tools de bypass

**Referências:** OWASP-A03:2021, CWE-116

---

### [Tampering] — Severidade: Critical | Risco: Médio

Modificação de regras do WAF por ator interno

**Mitigações:**

- Versionamento de regras (IaC)
- CloudTrail para auditoria
- Require approval para mudanças
- Alertas para regras removidas

**Referências:** CWE-284

---

### [Denial of Service] — Severidade: Critical | Risco: Alto

Bypass do WAF → DDoS direto na aplicação

**Mitigações:**

- Rate limiting
- Geo-blocking
- OWASP CRS
- Challenge para bots
- Regras atualizadas

**Referências:** CWE-400

---

### [Repudiation] — Severidade: Medium | Risco: Médio

Falta de logging de requests bloqueados pelo WAF

**Mitigações:**

- Habilitar WAF logging completo
- Enviar logs para SIEM/S3
- Retenção adequada
- Alertas para picos de bloqueios

**Referências:** CWE-778

---

## AWS cloudtrail (monitoring)

### [Tampering] — Severidade: Critical | Risco: Alto

Adulteração ou deleção de logs

**Mitigações:**

- Write-once storage (S3 Object Lock)
- Separar conta de logging (cross-account)
- Checksums de integridade
- Alertas para deleções

**Referências:** CWE-117, CWE-778

---

### [Repudiation] — Severidade: High | Risco: Alto

Logs inadequados ou incompletos

**Mitigações:**

- Logs centralizados imutáveis
- Log forwarding
- CloudTrail com validação
- SIEM
- Write-once storage

**Referências:** CWE-778, CWE-117

---

### [Denial of Service] — Severidade: Medium | Risco: Médio

Sobrecarga do sistema de logging

**Mitigações:**

- Dimensionar capacidade de ingestão
- Buffer/queue para logs (Kinesis/EventBridge)
- Sampling inteligente
- Alertas de backlog

**Referências:** CWE-400

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição de dados sensíveis em logs

**Mitigações:**

- Mascaramento automático de PII em logs
- Não logar request bodies com dados sensíveis
- Filtros de redação
- Acesso restrito a logs

**Referências:** CWE-532, OWASP-A09:2021

---

## Public Subne 6866 Application Load (load_balancer)

### [Spoofing] — Severidade: High | Risco: Alto

Falsificação de origem de requisições

**Mitigações:**

- Autenticação mútua TLS
- Validar X-Forwarded-For
- AWS Shield
- Rate limiting por origem

**Referências:** OWASP-A07:2021, CWE-346

---

### [Tampering] — Severidade: Critical | Risco: Alto

Adulteração de tráfego em trânsito

**Mitigações:**

- HTTPS/TLS 1.3
- HSTS
- Certificados válidos
- Certificate pinning

**Referências:** OWASP-A02:2021, CWE-319

---

### [Information Disclosure] — Severidade: Medium | Risco: Alto

Exposição de informações via headers ou logs

**Mitigações:**

- Remover headers de versão
- Logging seguro
- Criptografar logs
- Mascarar dados sensíveis

**Referências:** OWASP-A01:2021, CWE-200

---

### [Denial of Service] — Severidade: High | Risco: Crítico

Sobrecarga do balanceador

**Mitigações:**

- Rate limiting
- Auto Scaling
- AWS Shield Advanced
- Circuit breakers
- Health checks

**Referências:** OWASP-A04:2021, CWE-400

---

## Public Subhet Application Load (load_balancer)

### [Spoofing] — Severidade: High | Risco: Alto

Falsificação de origem de requisições

**Mitigações:**

- Autenticação mútua TLS
- Validar X-Forwarded-For
- AWS Shield
- Rate limiting por origem

**Referências:** OWASP-A07:2021, CWE-346

---

### [Tampering] — Severidade: Critical | Risco: Alto

Adulteração de tráfego em trânsito

**Mitigações:**

- HTTPS/TLS 1.3
- HSTS
- Certificados válidos
- Certificate pinning

**Referências:** OWASP-A02:2021, CWE-319

---

### [Information Disclosure] — Severidade: Medium | Risco: Alto

Exposição de informações via headers ou logs

**Mitigações:**

- Remover headers de versão
- Logging seguro
- Criptografar logs
- Mascarar dados sensíveis

**Referências:** OWASP-A01:2021, CWE-200

---

### [Denial of Service] — Severidade: High | Risco: Crítico

Sobrecarga do balanceador

**Mitigações:**

- Rate limiting
- Auto Scaling
- AWS Shield Advanced
- Circuit breakers
- Health checks

**Referências:** OWASP-A04:2021, CWE-400

---

## Public Subnpr 8068 Application Load (load_balancer)

### [Spoofing] — Severidade: High | Risco: Alto

Falsificação de origem de requisições

**Mitigações:**

- Autenticação mútua TLS
- Validar X-Forwarded-For
- AWS Shield
- Rate limiting por origem

**Referências:** OWASP-A07:2021, CWE-346

---

### [Tampering] — Severidade: Critical | Risco: Alto

Adulteração de tráfego em trânsito

**Mitigações:**

- HTTPS/TLS 1.3
- HSTS
- Certificados válidos
- Certificate pinning

**Referências:** OWASP-A02:2021, CWE-319

---

### [Information Disclosure] — Severidade: Medium | Risco: Alto

Exposição de informações via headers ou logs

**Mitigações:**

- Remover headers de versão
- Logging seguro
- Criptografar logs
- Mascarar dados sensíveis

**Referências:** OWASP-A01:2021, CWE-200

---

### [Denial of Service] — Severidade: High | Risco: Crítico

Sobrecarga do balanceador

**Mitigações:**

- Rate limiting
- Auto Scaling
- AWS Shield Advanced
- Circuit breakers
- Health checks

**Referências:** OWASP-A04:2021, CWE-400

---

## AWS Backup (backup)

### [Tampering] — Severidade: Critical | Risco: Alto

Adulteração ou deleção de backups por ransomware

**Mitigações:**

- Vault Lock (AWS Backup)
- Imutabilidade de backups
- Cross-account backup vault
- Testar restores periodicamente

**Referências:** CWE-284, NIST SP 800-184

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Exposição de dados sensíveis em backups não criptografados

**Mitigações:**

- Criptografia de backups (KMS)
- Controle de acesso ao vault
- Classificação de dados antes de backup
- Não armazenar backups em contas compartilhadas

**Referências:** CWE-311

---

### [Denial of Service] — Severidade: High | Risco: Alto

Falha de backup por falta de monitoramento

**Mitigações:**

- Monitorar jobs de backup (CloudWatch/alarms)
- Testar restauração regularmente
- Alertas para falhas de backup
- RTO/RPO documentados

**Referências:** CWE-693, AWS Well-Architected

---

### [Repudiation] — Severidade: Medium | Risco: Médio

Falta de registro de quem acessou ou restaurou backups

**Mitigações:**

- CloudTrail para operações de backup/restore
- Aprovação para restore de produção
- Logs de acesso ao vault
- SoD para backup admins

**Referências:** CWE-778

---

## Amazon CloudFront (cdn)

### [Spoofing] — Severidade: High | Risco: Médio

DNS hijacking → conteúdo malicioso

**Mitigações:**

- DNSSEC
- TLS pinning
- Origin authentication
- Monitorar DNS

**Referências:** CWE-346

---

### [Tampering] — Severidade: High | Risco: Alto

CDN cache poisoning via headers manipulados

**Mitigações:**

- Normalizar headers antes de cachear
- Não incluir headers do usuário na cache key
- Invalidação rápida de cache
- WAF na origem

**Referências:** CWE-444, CWE-348

---

### [Information Disclosure] — Severidade: Medium | Risco: Médio

Cache poisoning e exposição via headers

**Mitigações:**

- Cache por headers sensíveis
- Não cachear dados do usuário
- Signed URLs
- TTLs adequados

**Referências:** CWE-524

---

## Amazon elasticache (cache)

### [Tampering] — Severidade: High | Risco: Alto

Cache poisoning

**Mitigações:**

- Validar dados antes de cachear
- TTL curtos
- Assinatura de dados
- Segregação por tenant

**Referências:** CWE-348

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Vazamento via cache compartilhado

**Mitigações:**

- Criptografia em cache
- Isolamento por usuário
- Limpar cache no logout
- Namespace por tenant

**Referências:** CWE-524, CWE-200

---

### [Denial of Service] — Severidade: Medium | Risco: Médio

Esgotamento de memória do cache

**Mitigações:**

- Limites de memória (maxmemory)
- Política de evicção (LRU)
- Monitorar uso de memória
- Cache em cluster

**Referências:** CWE-400

---

## Conclusão e Recomendações

A análise identificou **74 ameaças** em 17 componentes
. Destas, **28 são críticas** e **36 de alta severidade**.

### Recomendações Prioritárias

1. Remediar imediatamente todas as ameaças de severidade Crítica.
2. Implementar criptografia TLS 1.2+ em todas as comunicações.
3. Aplicar o princípio do menor privilégio em IAM/RBAC.
4. Habilitar logging centralizado e imutável para auditoria.
5. Realizar testes de penetração regulares nos componentes expostos.
6. Automatizar detecção de misconfiguration com ferramentas CSPM.
