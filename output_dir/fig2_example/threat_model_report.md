# Relatório de Análise STRIDE

*Gerado em: 08/02/2026 16:27*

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

![Diagrama de Arquitetura](Fig2.png)

## Componentes Detectados

![Componentes Detectados](E:\FIAP_TC5\output_dir\threat_model_report_detections.png)

## Textos Detectados (OCR)

![Textos Detectados (OCR)](E:\FIAP_TC5\output_dir\threat_model_report_ocr.png)

## Resumo Executivo

| Métrica | Valor |
|---------|------:|
| Componentes | 11 |
| Total de Ameaças | 49 |
| Críticas | 14 |
| Altas | 29 |
| Médias | 6 |
| Baixas | 0 |

## Microsoft (application)

### [Spoofing] — Severidade: High | Risco: Crítico

Falsificação de identidade na camada de aplicação

**Mitigações:**

- Autenticação robusta (OAuth2/OIDC)
- Session management seguro
- Anti-CSRF tokens
- MFA para operações sensíveis

**Referências:** OWASP-A07:2021, CWE-287

---

### [Tampering] — Severidade: Critical | Risco: Crítico

Injeção e adulteração de dados de entrada

**Mitigações:**

- Input validation e sanitização
- Prepared statements
- Content Security Policy
- Output encoding

**Referências:** OWASP-A03:2021, CWE-20, CWE-79

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Exposição de dados sensíveis pela aplicação

**Mitigações:**

- Criptografia de dados sensíveis
- HTTPS obrigatório
- Data classification
- DLP
- Sem dados sensíveis em logs

**Referências:** OWASP-A02:2021, CWE-200

---

### [Denial of Service] — Severidade: High | Risco: Alto

Indisponibilidade por falhas de código ou sobrecarga

**Mitigações:**

- Error handling robusto
- Circuit breakers
- Health checks
- Auto Scaling
- Load testing

**Referências:** CWE-400

---

### [Repudiation] — Severidade: Medium | Risco: Médio

Falta de logging de ações do usuário na aplicação

**Mitigações:**

- Structured logging
- Correlation IDs
- Audit trail para operações críticas
- Proteção de logs contra adulteração

**Referências:** OWASP-A09:2021, CWE-778

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Escalação de privilégios via falhas de autorização

**Mitigações:**

- RBAC/ABAC server-side
- Verificar autorização em cada endpoint
- Testes de autorização automatizados
- Não confiar em dados do client-side

**Referências:** OWASP-A01:2021, CWE-269, CWE-639

---

## API gateway (api)

### [Spoofing] — Severidade: Critical | Risco: Crítico

Falsificação de identidade de usuários/serviços

**Mitigações:**

- OAuth 2.0 / OIDC
- JWT (RS256)
- API Keys com rotação
- Validar tokens
- Rate limiting por usuário

**Referências:** OWASP API-A02:2023, CWE-287

---

### [Tampering] — Severidade: High | Risco: Alto

Modificação de payloads em trânsito

**Mitigações:**

- HTTPS obrigatório
- JSON Schema validation
- HMAC em payloads críticos
- CORS adequado

**Referências:** OWASP API-A08:2023, CWE-20

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição excessiva de dados em respostas

**Mitigações:**

- Field filtering
- Sem stack traces em produção
- DTOs
- Paginação
- Remover headers desnecessários

**Referências:** OWASP API-A03:2023, CWE-200

---

### [Denial of Service] — Severidade: High | Risco: Crítico

Sobrecarga por requisições excessivas

**Mitigações:**

- Rate limiting
- API Gateway throttling
- Timeouts
- Limitar payload
- Circuit breakers

**Referências:** OWASP API-A04:2023, CWE-770

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Crítico

BOLA/IDOR — acesso a recursos de outros usuários

**Mitigações:**

- Autorização por endpoint
- UUIDs
- Validar ownership
- RBAC/ABAC

**Referências:** OWASP API-A01:2023, CWE-639

---

## REST (api)

### [Spoofing] — Severidade: Critical | Risco: Crítico

Falsificação de identidade de usuários/serviços

**Mitigações:**

- OAuth 2.0 / OIDC
- JWT (RS256)
- API Keys com rotação
- Validar tokens
- Rate limiting por usuário

**Referências:** OWASP API-A02:2023, CWE-287

---

### [Tampering] — Severidade: High | Risco: Alto

Modificação de payloads em trânsito

**Mitigações:**

- HTTPS obrigatório
- JSON Schema validation
- HMAC em payloads críticos
- CORS adequado

**Referências:** OWASP API-A08:2023, CWE-20

---

### [Information Disclosure] — Severidade: High | Risco: Crítico

Exposição excessiva de dados em respostas

**Mitigações:**

- Field filtering
- Sem stack traces em produção
- DTOs
- Paginação
- Remover headers desnecessários

**Referências:** OWASP API-A03:2023, CWE-200

---

### [Denial of Service] — Severidade: High | Risco: Crítico

Sobrecarga por requisições excessivas

**Mitigações:**

- Rate limiting
- API Gateway throttling
- Timeouts
- Limitar payload
- Circuit breakers

**Referências:** OWASP API-A04:2023, CWE-770

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Crítico

BOLA/IDOR — acesso a recursos de outros usuários

**Mitigações:**

- Autorização por endpoint
- UUIDs
- Validar ownership
- RBAC/ABAC

**Referências:** OWASP API-A01:2023, CWE-639

---

## SOAP (web_service)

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

## application (user)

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

## Saas services (azure_services)

### [Spoofing] — Severidade: Critical | Risco: Alto

Uso indevido de Service Principal com credenciais vazadas

**Mitigações:**

- Managed Identities (sem credentials)
- Rotação de secrets
- Conditional Access
- Alertas para logins suspeitos

**Referências:** CWE-287

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Configurações inadequadas de acesso Azure

**Mitigações:**

- Private Endpoints
- Firewalls Azure
- Criptografia
- Azure Policy
- Security Center

**Referências:** Azure Security Best Practices, CWE-732

---

### [Elevation of Privilege] — Severidade: High | Risco: Alto

Privilégios excessivos em identidades gerenciadas

**Mitigações:**

- RBAC granular
- Managed Identities
- Azure AD PIM
- Conditional Access

**Referências:** CWE-250

---

### [Tampering] — Severidade: High | Risco: Alto

Modificação não autorizada de configurações de serviço

**Mitigações:**

- Azure Policy (deny rules)
- Resource locks
- Activity Log com alertas
- IaC (Bicep/Terraform)

**Referências:** CWE-284

---

## Logic Apps (logic_apps)

### [Spoofing] — Severidade: High | Risco: Alto

Trigger não autenticado permite execução por terceiros

**Mitigações:**

- Autenticação no trigger (SAS key, OAuth, IP restriction)
- Validar payload do trigger
- Não usar HTTP trigger sem auth
- Monitorar execuções anômalas

**Referências:** CWE-306

---

### [Tampering] — Severidade: Critical | Risco: Médio

Modificação do workflow para exfiltrar dados

**Mitigações:**

- RBAC para edição de Logic Apps
- Versionamento e revisão de changes
- Azure Policy para restringir conectores
- Alertas para mudanças em workflows

**Referências:** CWE-284

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Exposição de credenciais em run history

**Mitigações:**

- Secure inputs/outputs nos actions
- Key Vault para segredos (não inline)
- Restringir acesso ao run history
- Obfuscate sensitive data

**Referências:** CWE-312, CWE-532

---

### [Elevation of Privilege] — Severidade: High | Risco: Alto

Conector com permissões excessivas acessa recursos indevidos

**Mitigações:**

- Managed Identity com menor privilégio
- Revisar permissões de conectores
- Separar Logic Apps por domínio de dados
- Audit log de operações dos conectores

**Referências:** CWE-250

---

## Azure services (azure_services)

### [Spoofing] — Severidade: Critical | Risco: Alto

Uso indevido de Service Principal com credenciais vazadas

**Mitigações:**

- Managed Identities (sem credentials)
- Rotação de secrets
- Conditional Access
- Alertas para logins suspeitos

**Referências:** CWE-287

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Configurações inadequadas de acesso Azure

**Mitigações:**

- Private Endpoints
- Firewalls Azure
- Criptografia
- Azure Policy
- Security Center

**Referências:** Azure Security Best Practices, CWE-732

---

### [Elevation of Privilege] — Severidade: High | Risco: Alto

Privilégios excessivos em identidades gerenciadas

**Mitigações:**

- RBAC granular
- Managed Identities
- Azure AD PIM
- Conditional Access

**Referências:** CWE-250

---

### [Tampering] — Severidade: High | Risco: Alto

Modificação não autorizada de configurações de serviço

**Mitigações:**

- Azure Policy (deny rules)
- Resource locks
- Activity Log com alertas
- IaC (Bicep/Terraform)

**Referências:** CWE-284

---

## Vpc (vpc)

### [Spoofing] — Severidade: High | Risco: Médio

Falsificação de tráfego entre redes via peering mal configurado

**Mitigações:**

- Revisar regras de peering
- Não aceitar peering sem validação
- Network ACLs entre VPCs
- Logging de tráfego (VPC Flow Logs)

**Referências:** AWS Well-Architected, CWE-284

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Vazamento de tráfego por falta de segmentação de rede

**Mitigações:**

- VPC Flow Logs habilitados
- Segmentação em subnets privadas
- Não usar IPs públicos desnecessariamente
- PrivateLink para serviços AWS

**Referências:** CWE-319, AWS Well-Architected

---

### [Elevation of Privilege] — Severidade: Critical | Risco: Alto

Acesso lateral entre recursos por segmentação inadequada

**Mitigações:**

- Microsegmentação
- Security Groups com menor privilégio
- Separar ambientes (dev/staging/prod) em VPCs distintas
- Network Firewall

**Referências:** CWE-284, MITRE ATT&CK T1021

---

### [Denial of Service] — Severidade: Medium | Risco: Baixo

Esgotamento de IPs ou limites de VPC

**Mitigações:**

- Planejamento de CIDR adequado
- Monitorar uso de IPs
- Solicitar aumento de limites preventivamente

**Referências:** AWS Well-Architected

---

## Developer portal (developer_portal)

### [Spoofing] — Severidade: Medium | Risco: Alto

Criação de contas falsas de desenvolvedores

**Mitigações:**

- Aprovação manual de contas
- Verificação de e-mail corporativo
- CAPTCHA no registro
- Rate limiting de sign-ups

**Referências:** CWE-287

---

### [Information Disclosure] — Severidade: High | Risco: Alto

Exposição de APIs internas ou endpoints não publicados

**Mitigações:**

- Separar portal externo/interno
- Revisar quais APIs são publicadas
- Autenticação para documentação sensível
- API inventory management

**Referências:** CWE-200, OWASP API-A09:2023

---

### [Tampering] — Severidade: High | Risco: Alto

Injeção de conteúdo malicioso no portal (XSS)

**Mitigações:**

- Content Security Policy
- Output encoding
- Input validation
- WAF

**Referências:** CWE-79, OWASP-A03:2021

---

### [Elevation of Privilege] — Severidade: High | Risco: Alto

Desenvolvedor escala privilégios para acessar APIs restritas

**Mitigações:**

- Subscription-based access control
- Separar tiers de acesso (sandbox/prod)
- Aprovação para APIs sensíveis
- Monitorar uso anômalo de API keys

**Referências:** CWE-269

---

## Resource group (resource_group)

### [Elevation of Privilege] — Severidade: High | Risco: Alto

Permissões excessivas no scope do resource group

**Mitigações:**

- RBAC no nível de recurso (não só RG)
- Separar RGs por ambiente e equipe
- Azure Policy para limitar tipos de recurso
- Revisar role assignments periodicamente

**Referências:** CWE-250

---

### [Tampering] — Severidade: Critical | Risco: Médio

Deleção acidental ou maliciosa de recursos

**Mitigações:**

- Resource locks (CanNotDelete/ReadOnly)
- Azure Policy deny delete
- Soft delete habilitado onde possível
- Backups e replicação

**Referências:** CWE-284

---

### [Repudiation] — Severidade: Medium | Risco: Médio

Mudanças de infraestrutura sem trilha de auditoria

**Mitigações:**

- Activity Log habilitado
- Diagnostic settings para Log Analytics
- Change tracking
- IaC com revisão de PR

**Referências:** CWE-778

---

## Conclusão e Recomendações

A análise identificou **49 ameaças** em 11 componentes
. Destas, **14 são críticas** e **29 de alta severidade**.

### Recomendações Prioritárias

1. Remediar imediatamente todas as ameaças de severidade Crítica.
2. Implementar criptografia TLS 1.2+ em todas as comunicações.
3. Aplicar o princípio do menor privilégio em IAM/RBAC.
4. Habilitar logging centralizado e imutável para auditoria.
5. Realizar testes de penetração regulares nos componentes expostos.
6. Automatizar detecção de misconfiguration com ferramentas CSPM.
