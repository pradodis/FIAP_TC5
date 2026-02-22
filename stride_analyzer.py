"""
Analisador de Ameaças — Metodologia STRIDE
============================================

Identifica vulnerabilidades e propõe contramedidas para cada
componente de arquitetura detectado, gerando um modelo de
ameaças completo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List

from config import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Severity / Likelihood → Risk Score
# ---------------------------------------------------------------------------
_SEVERITY_WEIGHT = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
_LIKELIHOOD_WEIGHT = {"High": 3, "Medium": 2, "Low": 1}


def compute_risk_score(severity: str, likelihood: str) -> float:
    return _SEVERITY_WEIGHT.get(severity, 2) * _LIKELIHOOD_WEIGHT.get(likelihood, 2)


def risk_level(score: float) -> str:
    if score >= 9:
        return "Crítico"
    if score >= 6:
        return "Alto"
    if score >= 3:
        return "Médio"
    return "Baixo"


# ---------------------------------------------------------------------------
# Modelos de dados
# ---------------------------------------------------------------------------

class ThreatCategory(Enum):
    SPOOFING = "Spoofing"
    TAMPERING = "Tampering"
    REPUDIATION = "Repudiation"
    INFORMATION_DISCLOSURE = "Information Disclosure"
    DENIAL_OF_SERVICE = "Denial of Service"
    ELEVATION_OF_PRIVILEGE = "Elevation of Privilege"


@dataclass
class Threat:
    category: ThreatCategory
    description: str
    severity: str
    likelihood: str
    impact: str
    mitigation: List[str]
    references: List[str] = field(default_factory=list)

    @property
    def risk_score(self) -> float:
        return compute_risk_score(self.severity, self.likelihood)

    @property
    def risk_level(self) -> str:
        return risk_level(self.risk_score)


# ---------------------------------------------------------------------------
# Analisador STRIDE
# ---------------------------------------------------------------------------

class STRIDEAnalyzer:
    """Gera modelo de ameaças STRIDE para componentes de arquitetura."""

    def __init__(self) -> None:
        self.knowledge_base = self._build_knowledge_base()

    # ── API pública ────────────────────────────────────────────────

    def analyze_component(self, component_type: str) -> List[Threat]:
        if component_type in self.knowledge_base:
            threats: List[Threat] = []
            for cat_threats in self.knowledge_base[component_type].values():
                threats.extend(cat_threats)
            return threats
        return self._generic_threats(component_type)

    def generate_threat_model(self, components: list) -> Dict:
        model: Dict = {
            "summary": {
                "total_components": len(components),
                "total_threats": 0,
                "critical_threats": 0,
                "high_threats": 0,
                "medium_threats": 0,
                "low_threats": 0,
                "connection_threats": 0,
            },
            "components": [],
            "data_flows": [],
        }

        def _add_threat(threat: 'Threat', target_list: list) -> None:
            td = {
                "category": threat.category.value,
                "description": threat.description,
                "severity": threat.severity,
                "likelihood": threat.likelihood,
                "impact": threat.impact,
                "mitigation": threat.mitigation,
                "references": threat.references or [],
                "risk_score": threat.risk_score,
                "risk_level": threat.risk_level,
            }
            target_list.append(td)
            model["summary"]["total_threats"] += 1
            key = {"Critical": "critical_threats", "High": "high_threats",
                   "Medium": "medium_threats"}.get(threat.severity, "low_threats")
            model["summary"][key] += 1

        # ── Ameaças por componente ─────────────────────────────────
        for comp in components:
            threats = self.analyze_component(comp.component_type)
            comp_entry = {"name": comp.name, "type": comp.component_type, "threats": []}
            for t in threats:
                _add_threat(t, comp_entry["threats"])
            model["components"].append(comp_entry)

        # ── Ameaças de fluxo de dados (conexões) ──────────────────
        seen_pairs: set = set()
        for comp in components:
            for target in getattr(comp, "connections", []):
                pair_key = tuple(sorted([comp.name, target.name]))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                conn_threats = self._connection_threats(
                    comp.component_type, target.component_type,
                    comp.name, target.name,
                )
                flow_entry = {
                    "source": comp.name,
                    "source_type": comp.component_type,
                    "target": target.name,
                    "target_type": target.component_type,
                    "threats": [],
                }
                for t in conn_threats:
                    _add_threat(t, flow_entry["threats"])
                    model["summary"]["connection_threats"] += 1
                model["data_flows"].append(flow_entry)

        # Ordenar por severidade acumulada
        model["components"].sort(
            key=lambda c: sum(_SEVERITY_WEIGHT.get(t["severity"], 1) for t in c["threats"]),
            reverse=True,
        )

        s = model["summary"]
        logger.info(
            "STRIDE: %d componentes, %d ameaças (C=%d H=%d M=%d L=%d), %d fluxos",
            s["total_components"], s["total_threats"],
            s["critical_threats"], s["high_threats"],
            s["medium_threats"], s["low_threats"],
            len(model["data_flows"]),
        )
        return model

    # ── Ameaças genéricas ──────────────────────────────────────────

    @staticmethod
    def _generic_threats(component_type: str) -> List[Threat]:
        return [
            Threat(ThreatCategory.SPOOFING,
                   f"Falsificação de identidade no componente {component_type}",
                   "Medium", "Medium", "Acesso não autorizado",
                   ["Implementar autenticação forte", "Usar certificados digitais",
                    "Validar origem das requisições"],
                   ["OWASP-A07:2021", "CWE-287"]),
            Threat(ThreatCategory.TAMPERING,
                   f"Adulteração de dados no componente {component_type}",
                   "Medium", "Medium", "Comprometimento de integridade",
                   ["Controle de integridade", "Checksums/hashes",
                    "Criptografia em trânsito e repouso"],
                   ["OWASP-A02:2021", "CWE-345"]),
            Threat(ThreatCategory.REPUDIATION,
                   f"Falta de rastreabilidade de ações no componente {component_type}",
                   "Medium", "Medium", "Impossibilidade de auditoria",
                   ["Logging centralizado", "Timestamps confiáveis (NTP)",
                    "Logs imutáveis", "Correlação de eventos"],
                   ["OWASP-A09:2021", "CWE-778"]),
            Threat(ThreatCategory.INFORMATION_DISCLOSURE,
                   f"Vazamento de informações do componente {component_type}",
                   "Medium", "Medium", "Exposição de dados sensíveis",
                   ["Criptografar dados", "Controles de acesso",
                    "Minimizar exposição de dados"],
                   ["OWASP-A01:2021", "CWE-200"]),
            Threat(ThreatCategory.DENIAL_OF_SERVICE,
                   f"Indisponibilidade do componente {component_type}",
                   "Medium", "Medium", "Interrupção de serviço",
                   ["Rate limiting", "Redundância e failover",
                    "Monitoramento de disponibilidade", "Auto Scaling"],
                   ["CWE-400"]),
            Threat(ThreatCategory.ELEVATION_OF_PRIVILEGE,
                   f"Escalação de privilégios no componente {component_type}",
                   "Medium", "Medium", "Acesso indevido a recursos protegidos",
                   ["Princípio do menor privilégio", "RBAC/ABAC",
                    "Revisão periódica de permissões"],
                   ["OWASP-A01:2021", "CWE-269"]),
        ]

    # ── Ameaças de fluxo de dados (conexões) ───────────────────────

    @staticmethod
    def _connection_threats(source_type: str, target_type: str,
                           source_name: str, target_name: str) -> List[Threat]:
        """Gera ameaças específicas para fluxos de dados entre componentes."""
        threats: List[Threat] = []
        pair_label = f"{source_name} → {target_name}"

        # Toda conexão tem risco de intercepção
        threats.append(Threat(
            ThreatCategory.INFORMATION_DISCLOSURE,
            f"Dados em trânsito entre {pair_label} podem ser interceptados",
            "High", "Medium",
            "Vazamento de dados sensíveis em trânsito",
            ["TLS 1.2+ obrigatório em todas as conexões",
             "mTLS para comunicação entre serviços",
             "Não transmitir dados sensíveis sem criptografia",
             "VPC endpoints / Private Link para serviços cloud"],
            ["OWASP-A02:2021", "CWE-319"]))

        # Toda conexão tem risco de tampering
        threats.append(Threat(
            ThreatCategory.TAMPERING,
            f"Dados trafegando entre {pair_label} podem ser adulterados (MITM)",
            "High", "Medium",
            "Comprometimento da integridade dos dados em trânsito",
            ["HTTPS/TLS com certificados válidos",
             "HMAC ou assinatura digital em payloads críticos",
             "Certificate pinning onde aplicável",
             "Validação de integridade no destino"],
            ["CWE-300", "CWE-319"]))

        # Conexões específicas por tipo
        db_types = {"database", "cache", "storage"}
        auth_types = {"user", "security"}
        public_types = {"cdn", "load_balancer", "waf", "server"}

        # Autenticação inadequada entre componentes
        if source_type in auth_types or target_type in auth_types:
            threats.append(Threat(
                ThreatCategory.SPOOFING,
                f"Autenticação fraca no fluxo {pair_label} pode permitir impersonação",
                "Critical", "Medium",
                "Acesso não autorizado via credenciais fracas ou inexistentes",
                ["OAuth 2.0 / OIDC para autenticação de usuários",
                 "Tokens JWT com expiração curta",
                 "MFA para operações sensíveis",
                 "Não trafegar credenciais em URLs"],
                ["OWASP-A07:2021", "CWE-287"]))

        # Acesso a dados sensíveis
        if target_type in db_types or source_type in db_types:
            threats.append(Threat(
                ThreatCategory.INFORMATION_DISCLOSURE,
                f"Fluxo {pair_label} pode expor dados sensíveis do banco/storage",
                "Critical", "High",
                "Vazamento de dados armazenados via canal não protegido",
                ["Criptografia em trânsito obrigatória (TLS)",
                 "Queries parametrizadas (anti-SQLi)",
                 "Conexões via VPC / Private subnet",
                 "Minimizar dados retornados (field filtering)"],
                ["OWASP-A03:2021", "CWE-89", "CWE-311"]))

        # Componente público exposto
        if source_type in public_types and target_type not in public_types:
            threats.append(Threat(
                ThreatCategory.ELEVATION_OF_PRIVILEGE,
                f"Componente público ({source_name}) conectado a recurso interno ({target_name})",
                "High", "Medium",
                "Atacante pode usar o componente público como pivot para acessar recursos internos",
                ["Segmentação de rede (DMZ → subnets privadas)",
                 "Firewall / Security Groups restritivos",
                 "Validação de input no componente público",
                 "WAF na borda"],
                ["CWE-284", "MITRE ATT&CK T1190"]))

        return threats

    # ── Knowledge base ─────────────────────────────────────────────

    @staticmethod
    def _build_knowledge_base() -> Dict:
        S = ThreatCategory.SPOOFING
        T = ThreatCategory.TAMPERING
        R = ThreatCategory.REPUDIATION
        I = ThreatCategory.INFORMATION_DISCLOSURE
        D = ThreatCategory.DENIAL_OF_SERVICE
        E = ThreatCategory.ELEVATION_OF_PRIVILEGE

        return {
            # ── Load Balancer ──────────────────────────────────────
            "load_balancer": {
                S: [Threat(S, "Falsificação de origem de requisições", "High", "Medium",
                           "Bypass de controles de segurança baseados em origem",
                           ["Autenticação mútua TLS", "Validar X-Forwarded-For",
                            "AWS Shield", "Rate limiting por origem"],
                           ["OWASP-A07:2021", "CWE-346"])],
                T: [Threat(T, "Adulteração de tráfego em trânsito", "Critical", "Medium",
                           "Comprometimento de dados, injeção de código malicioso",
                           ["HTTPS/TLS 1.3", "HSTS", "Certificados válidos",
                            "Certificate pinning"],
                           ["OWASP-A02:2021", "CWE-319"])],
                I: [Threat(I, "Exposição de informações via headers ou logs", "Medium", "High",
                           "Vazamento de informações de infraestrutura",
                           ["Remover headers de versão", "Logging seguro",
                            "Criptografar logs", "Mascarar dados sensíveis"],
                           ["OWASP-A01:2021", "CWE-200"])],
                D: [Threat(D, "Sobrecarga do balanceador", "High", "High",
                           "Indisponibilidade do serviço",
                           ["Rate limiting", "Auto Scaling", "AWS Shield Advanced",
                            "Circuit breakers", "Health checks"],
                           ["OWASP-A04:2021", "CWE-400"])],
            },

            # ── Database ───────────────────────────────────────────
            "database": {
                S: [Threat(S, "Autenticação inadequada ao banco", "Critical", "Medium",
                           "Acesso completo aos dados",
                           ["IAM roles", "MFA", "Rotação de credenciais",
                            "AWS Secrets Manager"],
                           ["OWASP-A07:2021", "CWE-287"])],
                T: [Threat(T, "Modificação não autorizada de dados", "Critical", "Medium",
                           "Comprometimento da integridade",
                           ["RBAC granular", "Auditoria", "Prepared statements",
                            "Backup contínuo"],
                           ["OWASP-A03:2021", "CWE-89"])],
                R: [Threat(R, "Falta de auditoria de operações", "High", "High",
                           "Impossibilidade de rastrear ações maliciosas",
                           ["CloudTrail / Azure Monitor", "Query logging",
                            "Enhanced Monitoring", "Alertas"],
                           ["OWASP-A09:2021", "CWE-778"])],
                I: [Threat(I, "Exposição de dados em backups/logs/snapshots", "Critical", "Medium",
                           "Vazamento massivo de dados",
                           ["Criptografia em repouso (AES-256)", "Criptografar backups",
                            "Data masking", "KMS", "DLP"],
                           ["OWASP-A02:2021", "CWE-311"])],
                D: [Threat(D, "Sobrecarga do banco de dados", "High", "Medium",
                           "Indisponibilidade da aplicação",
                           ["Connection pooling", "Query timeout",
                            "Read replicas", "Cache (Redis)", "Otimizar queries"],
                           ["CWE-400", "CWE-1050"])],
                E: [Threat(E, "Escalação via SQL Injection ou credenciais expostas", "Critical", "Medium",
                           "Acesso administrativo não autorizado",
                           ["Prepared statements", "Menor privilégio",
                            "Separar roles", "Auditar permissões", "WAF anti-SQLi"],
                           ["OWASP-A03:2021", "CWE-89", "CWE-269"])],
            },

            # ── API ────────────────────────────────────────────────
            "api": {
                S: [Threat(S, "Falsificação de identidade de usuários/serviços", "Critical", "High",
                           "Acesso não autorizado a recursos",
                           ["OAuth 2.0 / OIDC", "JWT (RS256)", "API Keys com rotação",
                            "Validar tokens", "Rate limiting por usuário"],
                           ["OWASP API-A02:2023", "CWE-287"])],
                T: [Threat(T, "Modificação de payloads em trânsito", "High", "Medium",
                           "Manipulação de dados de negócio",
                           ["HTTPS obrigatório", "JSON Schema validation",
                            "HMAC em payloads críticos", "CORS adequado"],
                           ["OWASP API-A08:2023", "CWE-20"])],
                I: [Threat(I, "Exposição excessiva de dados em respostas", "High", "High",
                           "Vazamento de informações sensíveis",
                           ["Field filtering", "Sem stack traces em produção",
                            "DTOs", "Paginação", "Remover headers desnecessários"],
                           ["OWASP API-A03:2023", "CWE-200"])],
                D: [Threat(D, "Sobrecarga por requisições excessivas", "High", "High",
                           "Indisponibilidade do serviço",
                           ["Rate limiting", "API Gateway throttling",
                            "Timeouts", "Limitar payload", "Circuit breakers"],
                           ["OWASP API-A04:2023", "CWE-770"])],
                E: [Threat(E, "BOLA/IDOR — acesso a recursos de outros usuários", "Critical", "High",
                           "Acesso não autorizado a dados alheios",
                           ["Autorização por endpoint", "UUIDs",
                            "Validar ownership", "RBAC/ABAC"],
                           ["OWASP API-A01:2023", "CWE-639"])],
            },

            # ── User ───────────────────────────────────────────────
            "user": {
                S: [Threat(S, "Phishing e roubo de credenciais", "High", "High",
                           "Comprometimento de contas de usuário",
                           ["MFA", "Educação anti-phishing", "CAPTCHA",
                            "Detecção de login suspeito", "Biometria"],
                           ["OWASP-A07:2021", "CWE-287"])],
                T: [Threat(T, "Manipulação de sessão do lado do cliente", "High", "Medium",
                           "Sequestro de sessão e adulteração de dados locais",
                           ["Cookies HttpOnly/Secure/SameSite", "Token binding",
                            "CSRF tokens", "Expiração de sessão curta"],
                           ["OWASP-A01:2021", "CWE-384"])],
                R: [Threat(R, "Negação de ações realizadas pelo usuário", "Medium", "Medium",
                           "Impossibilidade de responsabilizar ações do usuário",
                           ["Auditoria de ações do usuário com timestamp",
                            "Assinatura digital de transações críticas",
                            "Termos de aceite com registro", "Logs imutáveis"],
                           ["CWE-778"])],
                I: [Threat(I, "Exposição de dados pessoais (PII/LGPD)", "High", "High",
                           "Violação de privacidade e sanções regulatórias",
                           ["Minimização de dados coletados", "Anonimização",
                            "Criptografia de PII", "LGPD/GDPR compliance",
                            "Consentimento explícito"],
                           ["OWASP-A01:2021", "CWE-359", "LGPD Art. 46"])],
                E: [Threat(E, "Escalação de privilégios via conta de usuário", "Critical", "Medium",
                           "Acesso administrativo indevido",
                           ["RBAC rígido", "Separação de perfis admin/user",
                            "Re-autenticação para operações sensíveis",
                            "Bloqueio após tentativas falhas"],
                           ["OWASP-A01:2021", "CWE-269"])],
            },

            # ── Cache ──────────────────────────────────────────────
            "cache": {
                T: [Threat(T, "Cache poisoning", "High", "Medium",
                           "Distribuição de conteúdo malicioso",
                           ["Validar dados antes de cachear", "TTL curtos",
                            "Assinatura de dados", "Segregação por tenant"],
                           ["CWE-348"])],
                I: [Threat(I, "Vazamento via cache compartilhado", "High", "Medium",
                           "Acesso a dados de outros usuários",
                           ["Criptografia em cache", "Isolamento por usuário",
                            "Limpar cache no logout", "Namespace por tenant"],
                           ["CWE-524", "CWE-200"])],
                D: [Threat(D, "Esgotamento de memória do cache", "Medium", "Medium",
                           "Degradação de performance ou indisponibilidade",
                           ["Limites de memória (maxmemory)", "Política de evicção (LRU)",
                            "Monitorar uso de memória", "Cache em cluster"],
                           ["CWE-400"])],
            },

            # ── CDN ────────────────────────────────────────────────
            "cdn": {
                S: [Threat(S, "DNS hijacking → conteúdo malicioso", "High", "Low",
                           "Distribuição de conteúdo malicioso",
                           ["DNSSEC", "TLS pinning", "Origin authentication",
                            "Monitorar DNS"],
                           ["CWE-346"])],
                T: [Threat(T, "CDN cache poisoning via headers manipulados", "High", "Medium",
                           "Conteúdo malicioso entregue a todos os usuários",
                           ["Normalizar headers antes de cachear",
                            "Não incluir headers do usuário na cache key",
                            "Invalidação rápida de cache", "WAF na origem"],
                           ["CWE-444", "CWE-348"])],
                I: [Threat(I, "Cache poisoning e exposição via headers", "Medium", "Medium",
                           "Vazamento de dados em cache compartilhado",
                           ["Cache por headers sensíveis", "Não cachear dados do usuário",
                            "Signed URLs", "TTLs adequados"],
                           ["CWE-524"])],
            },

            # ── VPC ────────────────────────────────────────────────
            "vpc": {
                S: [Threat(S, "Falsificação de tráfego entre redes via peering mal configurado", "High", "Low",
                           "Tráfego não autorizado entre ambientes",
                           ["Revisar regras de peering", "Não aceitar peering sem validação",
                            "Network ACLs entre VPCs", "Logging de tráfego (VPC Flow Logs)"],
                           ["AWS Well-Architected", "CWE-284"])],
                I: [Threat(I, "Vazamento de tráfego por falta de segmentação de rede", "High", "Medium",
                           "Exposição de comunicações internas entre serviços",
                           ["VPC Flow Logs habilitados", "Segmentação em subnets privadas",
                            "Não usar IPs públicos desnecessariamente",
                            "PrivateLink para serviços AWS"],
                           ["CWE-319", "AWS Well-Architected"])],
                E: [Threat(E, "Acesso lateral entre recursos por segmentação inadequada", "Critical", "Medium",
                           "Movimentação lateral após comprometimento de um recurso",
                           ["Microsegmentação", "Security Groups com menor privilégio",
                            "Separar ambientes (dev/staging/prod) em VPCs distintas",
                            "Network Firewall"],
                           ["CWE-284", "MITRE ATT&CK T1021"])],
                D: [Threat(D, "Esgotamento de IPs ou limites de VPC", "Medium", "Low",
                           "Incapacidade de lançar novos recursos",
                           ["Planejamento de CIDR adequado", "Monitorar uso de IPs",
                            "Solicitar aumento de limites preventivamente"],
                           ["AWS Well-Architected"])],
            },

            # ── Subnet ────────────────────────────────────────────
            "subnet": {
                I: [Threat(I, "Exposição de recursos em subnets públicas", "Critical", "High",
                           "Serviços internos acessíveis da Internet",
                           ["Colocar bancos e back-ends em subnets privadas",
                            "NAT Gateway para saída", "Bastion hosts para acesso SSH",
                            "Revisar route tables"],
                           ["CWE-284", "AWS Well-Architected"])],
                E: [Threat(E, "Misconfiguration de route tables → acesso indevido", "High", "Medium",
                           "Tráfego roteado para destino incorreto",
                           ["Revisar rotas periodicamente", "Automação de IaC (Terraform/CF)",
                            "Alertas para mudanças em route tables",
                            "Separar subnets por tier (web/app/data)"],
                           ["CWE-1188"])],
                D: [Threat(D, "Esgotamento de IPs disponíveis na subnet", "Medium", "Low",
                           "Falha ao escalar ou lançar novos recursos",
                           ["Dimensionar CIDR adequadamente (/22 ou maior)",
                            "Monitorar uso de IPs", "Usar múltiplas AZs"],
                           ["AWS Well-Architected"])],
            },

            # ── Availability Zone ──────────────────────────────────
            "availability_zone": {
                D: [Threat(D, "Falha de AZ comprometendo disponibilidade", "High", "Low",
                           "Indisponibilidade parcial ou total",
                           ["Multi-AZ", "Auto Scaling multi-AZ",
                            "Health checks e failover", "Testes de falha"],
                           ["AWS Well-Architected"])],
                R: [Threat(R, "Perda de dados por falta de replicação entre AZs", "High", "Low",
                           "Dados não recuperáveis após falha de AZ",
                           ["Replicação síncrona entre AZs (RDS Multi-AZ)",
                            "S3 cross-region replication", "Backups automáticos",
                            "Testar procedimentos de DR"],
                           ["CWE-693"])],
            },

            # ── Auto Scaling ───────────────────────────────────────
            "auto_scaling": {
                S: [Threat(S, "Injeção de instâncias maliciosas no grupo de scaling", "High", "Low",
                           "Instância comprometida atendendo tráfego legítimo",
                           ["AMIs assinadas e validadas", "Launch templates auditados",
                            "Monitorar instâncias novas", "Image scanning (ECR/Inspector)"],
                           ["CWE-494"])],
                T: [Threat(T, "Modificação do launch template para injetar código malicioso", "Critical", "Low",
                           "Todas as novas instâncias comprometidas",
                           ["Versionamento de launch templates", "IaC com revisão de PR",
                            "CloudTrail para auditoria de mudanças",
                            "Restringir IAM para modificar templates"],
                           ["CWE-494", "CWE-250"])],
                D: [Threat(D, "Scaling insuficiente ou bloqueado por limites de conta", "High", "Medium",
                           "Incapacidade de atender aumento de tráfego",
                           ["Testar limites de scaling periodicamente",
                            "Monitorar Service Quotas", "Warm pools",
                            "Alarmes de CloudWatch para métricas de scaling"],
                           ["CWE-400", "AWS Well-Architected"])],
                E: [Threat(E, "Permissões excessivas no IAM role das instâncias escaladas", "Critical", "Medium",
                           "Instâncias com acesso desnecessário a recursos sensíveis",
                           ["Menor privilégio no instance profile",
                            "IAM Access Analyzer", "Separar roles por workload",
                            "Não usar roles admin em instâncias de scaling"],
                           ["CWE-250", "CWE-269"])],
            },

            # ── Cloud Service ──────────────────────────────────────
            "cloud_service": {
                S: [Threat(S, "Uso de credenciais roubadas para acessar recursos cloud", "Critical", "Medium",
                           "Acesso fraudulento a toda a infraestrutura",
                           ["MFA obrigatório", "Federated Identity (SSO)",
                            "Alertas para login de IPs desconhecidos",
                            "Rotação automática de chaves"],
                           ["CWE-287", "OWASP-A07:2021"])],
                I: [Threat(I, "Exposição de recursos por misconfiguration", "High", "High",
                           "Dados e serviços acessíveis publicamente",
                           ["Security Hub / Azure Security Center", "Config rules",
                            "Auditorias regulares", "Trusted Advisor"],
                           ["CWE-732"])],
                E: [Threat(E, "IAM com privilégios excessivos", "Critical", "Medium",
                           "Acesso não autorizado a recursos",
                           ["Menor privilégio", "IAM roles > access keys",
                            "MFA para admins", "IAM Access Analyzer", "SCPs"],
                           ["AWS IAM Best Practices", "CWE-250"])],
                R: [Threat(R, "Falta de trilha de auditoria para ações na cloud", "High", "Medium",
                           "Impossibilidade de investigar incidentes",
                           ["CloudTrail habilitado em todas as regiões",
                            "Azure Activity Log", "Log analytics centralizado",
                            "Retenção mínima de 1 ano"],
                           ["CWE-778"])],
            },

            # ── Email ──────────────────────────────────────────────
            "email": {
                S: [Threat(S, "Email spoofing e phishing", "High", "High",
                           "Campanhas de phishing usando o domínio da organização",
                           ["SPF, DKIM, DMARC", "Reputação de remetente",
                            "Monitorar bounces", "Validar destinatários"],
                           ["CWE-290"])],
                T: [Threat(T, "Interceptação e modificação de emails em trânsito", "High", "Medium",
                           "Alteração de conteúdo de comunicações",
                           ["TLS obrigatório (STARTTLS enforce)",
                            "S/MIME ou PGP para emails sensíveis",
                            "DANE (DNS-based Authentication)", "MTA-STS"],
                           ["CWE-319"])],
                I: [Threat(I, "Vazamento de informações em emails", "Medium", "Medium",
                           "Exposição de dados confidenciais via email",
                           ["Criptografar conteúdo sensível", "DLP policies",
                            "TLS obrigatório", "Classificação de dados"],
                           ["CWE-200"])],
                D: [Threat(D, "Email bombing e abuso do serviço de envio", "Medium", "Medium",
                           "Serviço de email bloqueado ou blacklisted",
                           ["Rate limiting de envio", "Monitorar filas de envio",
                            "Sending quotas", "Bounce handling automático"],
                           ["CWE-400"])],
            },

            # ── WAF ────────────────────────────────────────────────
            "waf": {
                S: [Threat(S, "Bypass de WAF via encoding ou ofuscação", "High", "Medium",
                           "Ataques chegam à aplicação sem filtragem",
                           ["Normalização de encoding antes de inspeção",
                            "Regras para Unicode/double-encoding",
                            "Atualizar ruleset regularmente", "Testar com tools de bypass"],
                           ["OWASP-A03:2021", "CWE-116"])],
                T: [Threat(T, "Modificação de regras do WAF por ator interno", "Critical", "Low",
                           "Desativação silenciosa de proteções",
                           ["Versionamento de regras (IaC)", "CloudTrail para auditoria",
                            "Require approval para mudanças", "Alertas para regras removidas"],
                           ["CWE-284"])],
                D: [Threat(D, "Bypass do WAF → DDoS direto na aplicação", "Critical", "Medium",
                           "Indisponibilidade total",
                           ["Rate limiting", "Geo-blocking", "OWASP CRS",
                            "Challenge para bots", "Regras atualizadas"],
                           ["CWE-400"])],
                R: [Threat(R, "Falta de logging de requests bloqueados pelo WAF", "Medium", "Medium",
                           "Impossibilidade de investigar tentativas de ataque",
                           ["Habilitar WAF logging completo",
                            "Enviar logs para SIEM/S3", "Retenção adequada",
                            "Alertas para picos de bloqueios"],
                           ["CWE-778"])],
            },

            # ── Compute ───────────────────────────────────────────
            "compute": {
                S: [Threat(S, "Uso de credenciais comprometidas para acessar instâncias", "High", "Medium",
                           "Acesso não autorizado ao servidor",
                           ["Chaves SSH rotacionadas", "SSM Session Manager (sem SSH exposto)",
                            "MFA para console", "Bastion hosts"],
                           ["CWE-287"])],
                T: [Threat(T, "Modificação de aplicação/sistema em runtime", "Critical", "Medium",
                           "Comprometimento de integridade do servidor",
                           ["File integrity monitoring", "Imagens imutáveis",
                            "Code signing", "Restringir SSH", "Bastion hosts"],
                           ["CWE-494"])],
                I: [Threat(I, "Exposição de metadados de instância (IMDS)", "High", "High",
                           "Roubo de IAM credentials via SSRF",
                           ["IMDSv2 obrigatório", "Bloquear IMDS para containers",
                            "Menor privilégio no instance role",
                            "Monitorar acesso a 169.254.169.254"],
                           ["CWE-918", "OWASP-A10:2021"])],
                E: [Threat(E, "Escalação de privilégios no servidor", "Critical", "Medium",
                           "Comprometimento completo do servidor",
                           ["OS atualizado", "Menor privilégio",
                            "SELinux/AppArmor", "Containers non-root"],
                           ["CWE-269", "CWE-250"])],
                D: [Threat(D, "Resource exhaustion por carga excessiva", "High", "Medium",
                           "Indisponibilidade do serviço",
                           ["Auto Scaling", "Health checks",
                            "Limites de CPU/memória", "Circuit breakers"],
                           ["CWE-400"])],
            },

            # ── Azure Services ─────────────────────────────────────
            "azure_services": {
                S: [Threat(S, "Uso indevido de Service Principal com credenciais vazadas", "Critical", "Medium",
                           "Acesso fraudulento a recursos Azure",
                           ["Managed Identities (sem credentials)",
                            "Rotação de secrets", "Conditional Access",
                            "Alertas para logins suspeitos"],
                           ["CWE-287"])],
                I: [Threat(I, "Configurações inadequadas de acesso Azure", "High", "Medium",
                           "Exposição pública de dados",
                           ["Private Endpoints", "Firewalls Azure",
                            "Criptografia", "Azure Policy", "Security Center"],
                           ["Azure Security Best Practices", "CWE-732"])],
                E: [Threat(E, "Privilégios excessivos em identidades gerenciadas", "High", "Medium",
                           "Acesso a recursos críticos",
                           ["RBAC granular", "Managed Identities",
                            "Azure AD PIM", "Conditional Access"],
                           ["CWE-250"])],
                T: [Threat(T, "Modificação não autorizada de configurações de serviço", "High", "Medium",
                           "Degradação de segurança ou funcionalidade",
                           ["Azure Policy (deny rules)", "Resource locks",
                            "Activity Log com alertas", "IaC (Bicep/Terraform)"],
                           ["CWE-284"])],
            },

            # ── Server / Internet ──────────────────────────────────
            "server": {
                S: [Threat(S, "Spoofing de origem em endpoints públicos", "High", "Medium",
                           "Bypass de controles e abuso",
                           ["Não confiar em headers de origem",
                            "OAuth2/OIDC", "Rate limiting", "Validar nonce"],
                           ["CWE-290"])],
                T: [Threat(T, "MITM / downgrade TLS", "Critical", "Medium",
                           "Comprometimento de integridade",
                           ["TLS 1.2+ (preferir 1.3)", "HSTS",
                            "Certificados válidos", "Tokens curta duração"],
                           ["CWE-319"])],
                I: [Threat(I, "Exposição de informações por banners/headers", "High", "Medium",
                           "Vazamento e aumento de superfície de ataque",
                           ["HTTPS", "Remover banners", "Security headers",
                            "Não expor admin publicamente"],
                           ["OWASP-A01:2021", "CWE-200"])],
                D: [Threat(D, "DDoS contra endpoints públicos", "High", "High",
                           "Indisponibilidade e degradação",
                           ["Limites de conexão/timeouts", "Rate limiting",
                            "WAF/CDN anti-DDoS", "Circuit breakers"],
                           ["CWE-400"])],
                R: [Threat(R, "Ausência de auditoria em tráfego externo", "Medium", "Medium",
                           "Dificuldade de investigação",
                           ["Logs com correlation-id", "NTP",
                            "Proteção de logs contra alteração"],
                           ["CWE-778"])],
            },

            # ── Storage ───────────────────────────────────────────
            "storage": {
                S: [Threat(S, "Acesso não autenticado a buckets/blobs", "Critical", "High",
                           "Qualquer pessoa pode ler ou escrever dados",
                           ["Desabilitar acesso anônimo", "Block Public Access",
                            "Bucket policies com condições", "IAM roles"],
                           ["CWE-306", "OWASP-A07:2021"])],
                T: [Threat(T, "Modificação ou deleção não autorizada de objetos", "Critical", "Medium",
                           "Perda de integridade dos dados armazenados",
                           ["Versionamento de objetos", "MFA Delete",
                            "Object Lock (WORM)", "Replicação cross-region"],
                           ["CWE-284"])],
                I: [Threat(I, "Exposição pública de buckets/blobs", "Critical", "High",
                           "Vazamento massivo de dados",
                           ["Bloquear acesso público", "Bucket policies restritivas",
                            "S3 Block Public Access", "Auditar permissões",
                            "Criptografia em repouso"],
                           ["CWE-732"])],
                R: [Threat(R, "Falta de logging de acessos ao storage", "Medium", "Medium",
                           "Impossibilidade de rastrear quem acessou dados",
                           ["S3 Server Access Logging", "CloudTrail data events",
                            "Azure Storage Analytics", "Retenção de logs"],
                           ["CWE-778"])],
                E: [Threat(E, "Bucket policy permissiva permite acesso cross-account", "High", "Medium",
                           "Conta externa acessa dados sensíveis",
                           ["Revisar bucket policies", "Usar VPC endpoints",
                            "IAM Access Analyzer", "SCPs para restringir compartilhamento"],
                           ["CWE-250", "CWE-732"])],
            },

            # ── Monitoring ─────────────────────────────────────────
            "monitoring": {
                T: [Threat(T, "Adulteração ou deleção de logs", "Critical", "Medium",
                           "Evidências de ataque apagadas",
                           ["Write-once storage (S3 Object Lock)",
                            "Separar conta de logging (cross-account)",
                            "Checksums de integridade", "Alertas para deleções"],
                           ["CWE-117", "CWE-778"])],
                R: [Threat(R, "Logs inadequados ou incompletos", "High", "Medium",
                           "Impossibilidade de investigação forense",
                           ["Logs centralizados imutáveis", "Log forwarding",
                            "CloudTrail com validação", "SIEM",
                            "Write-once storage"],
                           ["CWE-778", "CWE-117"])],
                D: [Threat(D, "Sobrecarga do sistema de logging", "Medium", "Medium",
                           "Perda de eventos durante picos de tráfego",
                           ["Dimensionar capacidade de ingestão",
                            "Buffer/queue para logs (Kinesis/EventBridge)",
                            "Sampling inteligente", "Alertas de backlog"],
                           ["CWE-400"])],
                I: [Threat(I, "Exposição de dados sensíveis em logs", "High", "High",
                           "PII, tokens ou credenciais visíveis em logs",
                           ["Mascaramento automático de PII em logs",
                            "Não logar request bodies com dados sensíveis",
                            "Filtros de redação", "Acesso restrito a logs"],
                           ["CWE-532", "OWASP-A09:2021"])],
            },

            # ── Container ─────────────────────────────────────────
            "container": {
                S: [Threat(S, "Uso de imagens base comprometidas ou não verificadas", "Critical", "Medium",
                           "Código malicioso executado dentro do container",
                           ["Imagens de registries confiáveis", "Image signing (Cosign/Notary)",
                            "Vulnerability scanning (Trivy/ECR scan)",
                            "Pinning de versão (não usar :latest)"],
                           ["CWE-494", "CWE-829"])],
                T: [Threat(T, "Modificação de containers em runtime", "Critical", "Medium",
                           "Comprometimento de integridade do workload",
                           ["Read-only filesystem", "Não permitir exec em produção",
                            "Immutable infrastructure", "Runtime security (Falco)"],
                           ["CWE-494"])],
                I: [Threat(I, "Vazamento de segredos via variáveis de ambiente", "High", "High",
                           "Credenciais expostas em logs, dumps ou inspect",
                           ["AWS Secrets Manager / IRSA", "Kubernetes Secrets com encryption",
                            "Evitar ENV para segredos", "External Secrets Operator"],
                           ["CWE-312", "CWE-532"])],
                E: [Threat(E, "Container escape e acesso ao host", "Critical", "Low",
                           "Comprometimento do nó host inteiro",
                           ["Non-root containers", "Seccomp/AppArmor profiles",
                            "Não montar Docker socket", "Pod Security Standards (restricted)",
                            "Kernel atualizado"],
                           ["CWE-250", "CWE-269"])],
                D: [Threat(D, "Resource exhaustion por falta de limits", "High", "Medium",
                           "Container monopoliza CPU/memória do nó",
                           ["Definir requests e limits (CPU/memory)",
                            "LimitRanges e ResourceQuotas",
                            "Horizontal Pod Autoscaler", "Pod Disruption Budgets"],
                           ["CWE-400", "CWE-770"])],
            },

            # ── Message Queue ──────────────────────────────────────
            "message_queue": {
                S: [Threat(S, "Publicação de mensagens falsas na fila", "High", "Medium",
                           "Processamento de dados maliciosos por consumidores",
                           ["Autenticação de produtores (IAM/SAS)",
                            "Assinatura de mensagens (HMAC)",
                            "Validação de schema no consumidor",
                            "Menor privilégio para publish"],
                           ["CWE-345", "CWE-287"])],
                T: [Threat(T, "Modificação de mensagens em trânsito", "High", "Medium",
                           "Dados adulterados processados por consumidores",
                           ["Criptografia em trânsito (TLS)", "Assinatura digital",
                            "Criptografia de mensagens (SSE-SQS/SSE-KMS)",
                            "Dead-letter queue para mensagens inválidas"],
                           ["CWE-319"])],
                I: [Threat(I, "Exposição de dados sensíveis em mensagens", "High", "Medium",
                           "PII ou segredos trafegados em claro na fila",
                           ["Criptografia de mensagens (SSE-KMS)",
                            "Não incluir dados sensíveis no corpo quando possível",
                            "Claim-check pattern para payloads grandes",
                            "Acesso restrito à fila"],
                           ["CWE-312", "CWE-319"])],
                D: [Threat(D, "Flooding da fila por produtores abusivos", "High", "Medium",
                           "Backlog crescente, consumidores sobrecarregados",
                           ["Rate limiting de produtores", "Monitorar depth da fila",
                            "Alarmes para backlogs", "Auto Scaling de consumidores"],
                           ["CWE-400"])],
                R: [Threat(R, "Perda silenciosa de mensagens sem rastreamento", "High", "Medium",
                           "Impossibilidade de identificar mensagens perdidas",
                           ["Dead-letter queues com alertas", "Message tracing (X-Ray)",
                            "Idempotência nos consumidores", "Logging de processamento"],
                           ["CWE-778"])],
            },

            # ── Security ───────────────────────────────────────────
            "security": {
                S: [Threat(S, "Comprometimento do provedor de identidade (IdP)", "Critical", "Low",
                           "Todos os usuários e serviços comprometidos",
                           ["MFA obrigatório para admins", "Monitorar sign-ins anômalos",
                            "Conditional Access policies", "Break-glass accounts seguras"],
                           ["CWE-287"])],
                T: [Threat(T, "Modificação de políticas de segurança (IAM/RBAC)", "Critical", "Medium",
                           "Remoção silenciosa de controles de segurança",
                           ["Change management com approval",
                            "CloudTrail/Activity Log para IAM changes",
                            "SCPs/Azure Policy como guardrails",
                            "Alertas para mudanças em roles críticas"],
                           ["CWE-284"])],
                I: [Threat(I, "Exposição de chaves e segredos", "Critical", "Medium",
                           "Acesso total aos recursos protegidos pela chave",
                           ["Secrets Manager / Key Vault", "Rotação automática",
                            "Nunca commitar segredos em código",
                            "Scanning de repositórios (git-secrets/truffleHog)"],
                           ["CWE-312", "CWE-798"])],
                E: [Threat(E, "Escalação via assunção de roles privilegiadas", "Critical", "Medium",
                           "Acesso administrativo por role assumption chain",
                           ["Condicionar AssumeRole com MFA e source IP",
                            "Limite de session duration", "Monitorar cross-account assume",
                            "SCPs para limitar roles assumíveis"],
                           ["CWE-250", "CWE-269"])],
            },

            # ── Backup ─────────────────────────────────────────────
            "backup": {
                T: [Threat(T, "Adulteração ou deleção de backups por ransomware", "Critical", "Medium",
                           "Impossibilidade de recuperação após ataque",
                           ["Vault Lock (AWS Backup)", "Imutabilidade de backups",
                            "Cross-account backup vault", "Testar restores periodicamente"],
                           ["CWE-284", "NIST SP 800-184"])],
                I: [Threat(I, "Exposição de dados sensíveis em backups não criptografados", "High", "Medium",
                           "Vazamento de dados via acesso a backups",
                           ["Criptografia de backups (KMS)", "Controle de acesso ao vault",
                            "Classificação de dados antes de backup",
                            "Não armazenar backups em contas compartilhadas"],
                           ["CWE-311"])],
                D: [Threat(D, "Falha de backup por falta de monitoramento", "High", "Medium",
                           "Impossibilidade de recuperar dados após desastre",
                           ["Monitorar jobs de backup (CloudWatch/alarms)",
                            "Testar restauração regularmente",
                            "Alertas para falhas de backup", "RTO/RPO documentados"],
                           ["CWE-693", "AWS Well-Architected"])],
                R: [Threat(R, "Falta de registro de quem acessou ou restaurou backups", "Medium", "Medium",
                           "Impossibilidade de auditar acessos a dados via restore",
                           ["CloudTrail para operações de backup/restore",
                            "Aprovação para restore de produção",
                            "Logs de acesso ao vault", "SoD para backup admins"],
                           ["CWE-778"])],
            },

            # ── Web Service ────────────────────────────────────────
            "web_service": {
                S: [Threat(S, "Spoofing de serviço via DNS ou redirecionamento", "High", "Medium",
                           "Usuários direcionados a serviço falso",
                           ["DNSSEC", "HTTPS com HSTS", "Certificate Transparency logs",
                            "Monitorar registros DNS"],
                           ["CWE-346"])],
                T: [Threat(T, "Injeção de código ou manipulação de requisições", "Critical", "High",
                           "Execução de código arbitrário no servidor",
                           ["Input validation", "Output encoding",
                            "Content Security Policy", "WAF"],
                           ["OWASP-A03:2021", "CWE-79", "CWE-94"])],
                I: [Threat(I, "Exposição de stack traces e informações internas", "Medium", "High",
                           "Informações de debug visíveis em produção",
                           ["Custom error pages", "Não expor stack traces",
                            "Logging server-side only", "Security headers"],
                           ["OWASP-A05:2021", "CWE-209"])],
                D: [Threat(D, "DDoS ou slow HTTP attacks", "High", "High",
                           "Indisponibilidade do web service",
                           ["Rate limiting", "Timeout de conexões lentas",
                            "CDN/WAF na frente", "Auto Scaling"],
                           ["CWE-400"])],
                E: [Threat(E, "Escalação de privilégios via vulnerabilidades web", "Critical", "Medium",
                           "Acesso administrativo via exploração de falhas",
                           ["Atualizações de segurança", "Dependency scanning",
                            "RBAC", "Testes de penetração regulares"],
                           ["OWASP-A06:2021", "CWE-269"])],
            },

            # ── Logic Apps ─────────────────────────────────────────
            "logic_apps": {
                S: [Threat(S, "Trigger não autenticado permite execução por terceiros", "High", "Medium",
                           "Workflow executado por atacante externo",
                           ["Autenticação no trigger (SAS key, OAuth, IP restriction)",
                            "Validar payload do trigger",
                            "Não usar HTTP trigger sem auth",
                            "Monitorar execuções anômalas"],
                           ["CWE-306"])],
                T: [Threat(T, "Modificação do workflow para exfiltrar dados", "Critical", "Low",
                           "Dados de produção enviados para destino malicioso",
                           ["RBAC para edição de Logic Apps",
                            "Versionamento e revisão de changes",
                            "Azure Policy para restringir conectores",
                            "Alertas para mudanças em workflows"],
                           ["CWE-284"])],
                I: [Threat(I, "Exposição de credenciais em run history", "High", "Medium",
                           "Segredos visíveis no histórico de execução",
                           ["Secure inputs/outputs nos actions",
                            "Key Vault para segredos (não inline)",
                            "Restringir acesso ao run history",
                            "Obfuscate sensitive data"],
                           ["CWE-312", "CWE-532"])],
                E: [Threat(E, "Conector com permissões excessivas acessa recursos indevidos", "High", "Medium",
                           "Logic App acessa dados além do necessário",
                           ["Managed Identity com menor privilégio",
                            "Revisar permissões de conectores",
                            "Separar Logic Apps por domínio de dados",
                            "Audit log de operações dos conectores"],
                           ["CWE-250"])],
            },

            # ── Developer Portal ───────────────────────────────────
            "developer_portal": {
                S: [Threat(S, "Criação de contas falsas de desenvolvedores", "Medium", "High",
                           "Acesso indevido a APIs e documentação interna",
                           ["Aprovação manual de contas", "Verificação de e-mail corporativo",
                            "CAPTCHA no registro", "Rate limiting de sign-ups"],
                           ["CWE-287"])],
                I: [Threat(I, "Exposição de APIs internas ou endpoints não publicados", "High", "Medium",
                           "Atacante descobre APIs ocultas via portal",
                           ["Separar portal externo/interno",
                            "Revisar quais APIs são publicadas",
                            "Autenticação para documentação sensível",
                            "API inventory management"],
                           ["CWE-200", "OWASP API-A09:2023"])],
                T: [Threat(T, "Injeção de conteúdo malicioso no portal (XSS)", "High", "Medium",
                           "Roubo de sessão de desenvolvedor ou admin",
                           ["Content Security Policy", "Output encoding",
                            "Input validation", "WAF"],
                           ["CWE-79", "OWASP-A03:2021"])],
                E: [Threat(E, "Desenvolvedor escala privilégios para acessar APIs restritas", "High", "Medium",
                           "Acesso a endpoints de produção ou admin",
                           ["Subscription-based access control",
                            "Separar tiers de acesso (sandbox/prod)",
                            "Aprovação para APIs sensíveis",
                            "Monitorar uso anômalo de API keys"],
                           ["CWE-269"])],
            },

            # ── Resource Group ─────────────────────────────────────
            "resource_group": {
                E: [Threat(E, "Permissões excessivas no scope do resource group", "High", "Medium",
                           "Usuário acessa todos os recursos do grupo",
                           ["RBAC no nível de recurso (não só RG)",
                            "Separar RGs por ambiente e equipe",
                            "Azure Policy para limitar tipos de recurso",
                            "Revisar role assignments periodicamente"],
                           ["CWE-250"])],
                T: [Threat(T, "Deleção acidental ou maliciosa de recursos", "Critical", "Low",
                           "Perda de infraestrutura e dados",
                           ["Resource locks (CanNotDelete/ReadOnly)",
                            "Azure Policy deny delete",
                            "Soft delete habilitado onde possível",
                            "Backups e replicação"],
                           ["CWE-284"])],
                R: [Threat(R, "Mudanças de infraestrutura sem trilha de auditoria", "Medium", "Medium",
                           "Impossibilidade de rastrear quem alterou recursos",
                           ["Activity Log habilitado", "Diagnostic settings para Log Analytics",
                            "Change tracking", "IaC com revisão de PR"],
                           ["CWE-778"])],
            },

            # ── Application ────────────────────────────────────────
            "application": {
                S: [Threat(S, "Falsificação de identidade na camada de aplicação", "High", "High",
                           "Acesso não autorizado a funcionalidades",
                           ["Autenticação robusta (OAuth2/OIDC)", "Session management seguro",
                            "Anti-CSRF tokens", "MFA para operações sensíveis"],
                           ["OWASP-A07:2021", "CWE-287"])],
                T: [Threat(T, "Injeção e adulteração de dados de entrada", "Critical", "High",
                           "Execução de código, corrupção de dados",
                           ["Input validation e sanitização", "Prepared statements",
                            "Content Security Policy", "Output encoding"],
                           ["OWASP-A03:2021", "CWE-20", "CWE-79"])],
                I: [Threat(I, "Exposição de dados sensíveis pela aplicação", "High", "Medium",
                           "Vazamento de PII, credenciais ou dados de negócio",
                           ["Criptografia de dados sensíveis", "HTTPS obrigatório",
                            "Data classification", "DLP", "Sem dados sensíveis em logs"],
                           ["OWASP-A02:2021", "CWE-200"])],
                D: [Threat(D, "Indisponibilidade por falhas de código ou sobrecarga", "High", "Medium",
                           "Aplicação fica fora do ar",
                           ["Error handling robusto", "Circuit breakers",
                            "Health checks", "Auto Scaling", "Load testing"],
                           ["CWE-400"])],
                R: [Threat(R, "Falta de logging de ações do usuário na aplicação", "Medium", "Medium",
                           "Impossibilidade de investigar incidentes",
                           ["Structured logging", "Correlation IDs",
                            "Audit trail para operações críticas",
                            "Proteção de logs contra adulteração"],
                           ["OWASP-A09:2021", "CWE-778"])],
                E: [Threat(E, "Escalação de privilégios via falhas de autorização", "Critical", "Medium",
                           "Usuário comum acessa funcionalidades de admin",
                           ["RBAC/ABAC server-side", "Verificar autorização em cada endpoint",
                            "Testes de autorização automatizados",
                            "Não confiar em dados do client-side"],
                           ["OWASP-A01:2021", "CWE-269", "CWE-639"])],
            },
        }


if __name__ == "__main__":
    analyzer = STRIDEAnalyzer()
    print("STRIDE Analyzer inicializado")

    # Contagem total
    kb = analyzer.knowledge_base
    total_types = len(kb)
    total_threats = sum(
        len(threats) for cats in kb.values() for threats in cats.values()
    )
    print(f"Knowledge base: {total_types} tipos, {total_threats} ameaças específicas")
    print("Categorias:", [c.value for c in ThreatCategory])

    # Cobertura por tipo
    for comp_type in sorted(kb.keys()):
        cats = list(kb[comp_type].keys())
        n = sum(len(v) for v in kb[comp_type].values())
        print(f"  {comp_type:25s}: {n} ameaças ({', '.join(c.value[0] for c in cats)})")

