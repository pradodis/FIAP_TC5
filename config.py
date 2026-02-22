"""
Configuração Centralizada — Modelagem de Ameaças com IA
=======================================================

Parâmetros, constantes e helpers compartilhados por todos os módulos.
"""

import logging
import os
from dataclasses import dataclass, field
from typing import Dict, List

# ---------------------------------------------------------------------------
# Diretórios
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output_dir")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
IGNORE_DIR = os.path.join(BASE_DIR, "ignore_img")
MODELS_DIR = os.path.join(BASE_DIR, "models")
DATASET_DIR = os.path.join(BASE_DIR, "dataset")
ICONS_DIR = os.path.join(BASE_DIR, "icons_classified")

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_LEVEL = logging.INFO


def setup_logging(level: int = LOG_LEVEL) -> None:
    """Configura logging global do sistema."""
    logging.basicConfig(level=level, format=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
    for noisy in ("easyocr", "PIL", "matplotlib", "urllib3", "ultralytics"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


# ---------------------------------------------------------------------------
# Classes de componentes (compartilhadas: YOLO, anotador, detector)
# ---------------------------------------------------------------------------
COMPONENT_CLASSES: List[str] = [
    "load_balancer",
    "database",
    "cache",
    "compute",
    "storage",
    "api",
    "user",
    "cdn",
    "waf",
    "monitoring",
    "security",
    "backup",
    "auto_scaling",
    "vpc",
    "subnet",
    "availability_zone",
    "message_queue",
    "container",
    "cloud_service",
    "server",
    "email",
    "logic_apps",
    "azure_services",
    "developer_portal",
    "resource_group",
    "web_service",
    "application",
    "unknown",
]


# ---------------------------------------------------------------------------
# Tipos de container (usados no pass hierárquico)
# ---------------------------------------------------------------------------
CONTAINER_TYPES: set = {
    "vpc", "subnet", "availability_zone", "resource_group", "cloud_service",
}

# ---------------------------------------------------------------------------
# YOLO
# ---------------------------------------------------------------------------
@dataclass
class YOLOConfig:
    """Configuração do YOLOv8 para detecção de componentes."""
    model_path: str = ""                       # best.pt (vazio = heurístico)
    base_model: str = "yolov8n.pt"             # Transfer-learning base
    confidence: float = 0.25
    iou_threshold: float = 0.45
    img_size: int = 1280                       # v3: treinou com 1280
    device: str = ""                           # auto

    # Treinamento
    epochs: int = 100
    batch_size: int = 32                       # RTX 5090: 32GB VRAM, balanço potência/estabilidade
    patience: int = 20
    project_dir: str = "models"
    run_name: str = "component_detector"


# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------
@dataclass
class OCRConfig:
    """Parâmetros do EasyOCR."""
    languages: List[str] = field(default_factory=lambda: ["en", "pt"])
    text_threshold: float = 0.5
    low_text: float = 0.2
    link_threshold: float = 0.3
    width_ths: float = 0.7
    mag_ratios: List[float] = field(default_factory=lambda: [1.0, 1.5])
    min_confidence: float = 0.3
    min_text_length: int = 2
    dedup_distance_px: int = 20


# ---------------------------------------------------------------------------
# Detecção heurística (fallback)
# ---------------------------------------------------------------------------
@dataclass
class HeuristicConfig:
    """Parâmetros de detecção heurística por cor / forma."""
    min_box_area: int = 1800
    min_box_width: int = 40
    min_box_height: int = 30
    max_box_width_ratio: float = 0.40
    max_box_height_ratio: float = 0.30
    min_rectangularity: float = 0.30
    bbox_margin: int = 3

    min_shape_area: int = 1200
    min_shape_dimension: int = 35
    max_aspect_ratio: float = 4.0
    min_aspect_ratio: float = 0.25

    text_below_max_dist: int = 120
    text_above_max_dist: int = 80
    text_lateral_max_dist: int = 150

    overlap_iou: float = 0.30
    overlap_containment: float = 0.85

    color_ranges: List[Dict] = field(default_factory=lambda: [
        {"name": "green",  "lower": [35, 40, 40],   "upper": [85, 255, 255]},
        {"name": "red",    "lower1": [0, 50, 50],    "upper1": [10, 255, 255],
                           "lower2": [170, 50, 50],  "upper2": [180, 255, 255]},
        {"name": "blue",   "lower": [90, 40, 40],   "upper": [130, 255, 255]},
        {"name": "orange", "lower": [8, 35, 50],    "upper": [28, 255, 255]},
    ])


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------
@dataclass
class LLMConfig:
    """Configuração do LLM Reviewer (Ollama)."""
    model: str = "qwen2.5:14b"
    base_url: str = "http://localhost:11434"
    timeout: int = 30
    max_retries: int = 3
    cache_file: str = "llm_review_cache.json"
    temperature: float = 0.1


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
@dataclass
class ReportConfig:
    """Geração de relatórios."""
    company_name: str = "FIAP Software Security"
    report_title: str = "Relatório de Modelagem de Ameaças"
    methodology: str = "STRIDE"
    page_size: str = "A4"


# ---------------------------------------------------------------------------
# Base de dados de componentes (keyword → tipo)
# ---------------------------------------------------------------------------
COMPONENT_DATABASE: Dict[str, List[str]] = {
    "vpc": ["vpc", "virtual private cloud", "vp c"],
    "subnet": ["subnet", "public subnet", "private subnet"],
    "availability_zone": [
        "availability zone", "availabil it zone", "availability zonc",
        "zone a", "zone b", "zone c", "az a", "az b", "az c", "az",
    ],
    "cdn": ["cloudfront", "cdn", "content delivery", "amazon cloudfront",
            "cloud front", "cf distribution"],
    "cache": ["elasticache", "redis", "memcached", "cache", "elasti cache",
              "amazon elasticache", "cache node", "dax",
              "elasticache memcached", "elasticache redis"],
    "compute": ["ec2", "ecs", "fargate", "lambda", "compute",
                "sei / sip", "sei/sip", "server", "instance"],
    "auto_scaling": ["auto scaling", "autoscaling", "scaling group",
                     "auto scaling group", "scaling"],
    "load_balancer": [
        "load balancer", "alb", "elb", "application load",
        "balancer", "applicationloadbalancer", "application load balancer",
        "network load balancer", "gateway load balancer",
        "classic load balancer", "application load balancer private subnet",
    ],
    "waf": ["waf", "firewall", "shield", "aws waf", "aws shield",
            "network firewall", "firewall manager"],
    "database": [
        "rds", "database", "db", "mysql", "postgresql", "aurora",
        "dynamodb", "amazon rds",
        "neptune", "documentdb", "timestream", "solr",
        "amazon rds primary", "amazon rds secondary",
    ],
    "storage": ["s3", "storage", "bucket", "efs", "elastic file",
                "ebs", "fsx", "s3 bucket", "storage gateway",
                "amazon simple storage", "file system",
                "elastic file system", "nfs"],
    "monitoring": [
        "cloudwatch", "cloudtrail", "monitoring", "logs",
        "amazon cloudwatch", "aws cloudtrail", "x-ray",
        "systems manager", "config", "cloud trail",
    ],
    "security": ["kms", "key management", "secrets", "iam",
                 "cognito", "certificate", "guardduty", "inspector",
                 "security hub", "macie", "private ca",
                 "microsoft entra", "entra id", "azure ad",
                 "aws key management", "key management service",
                 "aws kms"],
    "backup": ["backup", "snapshot", "recovery", "aws backup",
               "disaster recovery"],
    "cloud_service": ["aws cloud"],
    "api": [
        "api gateway", "apim", "gateway", "rest api", "soap api",
        "api", "rest", "graphql", "appsync",
    ],
    "user": ["user", "client", "usuario", "usuário", "users", "usuários"],
    "web_service": ["web service", "web services", "service",
                    "route 53", "route53", "global accelerator"],
    "server": ["internet", "http", "https"],
    "email": ["email", "ses", "simple email", "email service",
              "workmail", "pinpoint", "amazon simple email",
              "simple email service", "amazon ses",
              "amazon simple email service"],
    "logic_apps": ["logic apps", "logic app"],
    "azure_services": ["azure services", "azure", "saas services", "saas"],
    "developer_portal": ["developer portal", "dev portal", "portal", "developer"],
    "resource_group": ["resource group", "resource"],
    "message_queue": ["sqs", "sns", "queue", "message", "event",
                      "kinesis", "eventbridge", "msk", "kafka"],
    "container": ["docker", "container", "kubernetes", "k8s",
                  "eks", "ecr", "app mesh", "elastic kubernetes"],
    "application": ["application", "app"],
}

# ---------------------------------------------------------------------------
# OCR corrections
# ---------------------------------------------------------------------------
OCR_CORRECTIONS: Dict[str, str] = {
    "availabil it": "availability",
    "availabilit": "availability",
    "zonc": "zone",
    "pr vote": "private",
    "vp c": "vpc",
    "balancet": "balancer",
    "applicat on": "application",
    "subpet": "subnet",
    "subnct": "subnet",
    "gatcway": "gateway",
    "databasc": "database",
    # AWS service names — common OCR errors
    "cloudfr0nt": "cloudfront",
    "cloudfrant": "cloudfront",
    "cloudfrort": "cloudfront",
    "cloudtront": "cloudfront",
    "cl0udfront": "cloudfront",
    "cl0udwatch": "cloudwatch",
    "cloudwalch": "cloudwatch",
    "cloudwateh": "cloudwatch",
    "cloudwetch": "cloudwatch",
    "cioudwatch": "cloudwatch",
    "cloudtrail": "cloudtrail",
    "cloudtrai1": "cloudtrail",
    "elasticache": "elasticache",
    "elastic ache": "elasticache",
    "elasticaehe": "elasticache",
    "elasti cache": "elasticache",
    "elastlcache": "elasticache",
    "dynamo db": "dynamodb",
    "dynamodb": "dynamodb",
    "dynamcdb": "dynamodb",
    "dynamedb": "dynamodb",
    "auto scal": "auto scal",
    "autoscal": "auto scal",
    "aut0 scaling": "auto scaling",
    "lambcla": "lambda",
    "lanbda": "lambda",
    "lamlbda": "lambda",
    "internct": "internet",
    "intcrnet": "internet",
    "s3 bucket": "s3 bucket",
    "ec 2": "ec2",
    "load balanccr": "load balancer",
    "load balancet": "load balancer",
    "load baiancer": "load balancer",
    "api galeway": "api gateway",
    "api gatcway": "api gateway",
    "firewal1": "firewall",
    "firew4ll": "firewall",
    "sccurity": "security",
    "securlty": "security",
    "amaz0n": "amazon",
    "amaron": "amazon",
    "amazcn": "amazon",
    "am azon": "amazon",
    "monit0ring": "monitoring",
    "monitcring": "monitoring",
    "backllp": "backup",
    "backap": "backup",
    "datab ase": "database",
    "storagc": "storage",
    "st0rage": "storage",
}

# ---------------------------------------------------------------------------
# Noise
# ---------------------------------------------------------------------------
REGION_PATTERNS: List[str] = [
    "sa-east", "us-east", "us-west", "eu-west", "eu-central",
    "ap-", "ca-", "são paulo", "virginia", "oregon", "ireland",
    "mumbai", "singapore", "tokyo", "seoul", "sydney",
]

CONTAINER_TITLES: List[str] = [
    "aws cloud", "azure cloud", "region",
    "backend systems", "api management",
    "workflow and orchestration",
]

NOISE_PHRASES: List[str] = [
    "publish interfaces", "publish",
    "consume api documentation", "consume api",
    "create application", "create",
    "authentication",
    # Títulos de seção / agrupamento visual
    "backend systems", "backend",
    "api management", "workflow and orchestration",
    "workflow and", "orchestration",
    "multi-az", "multi az",
]

# ---------------------------------------------------------------------------
# Canonical component names (OCR → nome limpo para relatórios)
# ---------------------------------------------------------------------------
CANONICAL_NAMES: Dict[str, str] = {
    # AWS
    "cloudfront": "Amazon CloudFront",
    "amazon cloudfront": "Amazon CloudFront",
    "cloud front": "Amazon CloudFront",
    "elasticache": "Amazon ElastiCache",
    "amazon elasticache": "Amazon ElastiCache",
    "elasti cache": "Amazon ElastiCache",
    "elastic cache": "Amazon ElastiCache",
    "rds": "Amazon RDS",
    "amazon rds": "Amazon RDS",
    "dynamodb": "Amazon DynamoDB",
    "dynamo db": "Amazon DynamoDB",
    "s3": "Amazon S3",
    "s3 bucket": "Amazon S3",
    "ec2": "Amazon EC2",
    "lambda": "AWS Lambda",
    "ecs": "Amazon ECS",
    "eks": "Amazon EKS",
    "fargate": "AWS Fargate",
    "sqs": "Amazon SQS",
    "sns": "Amazon SNS",
    "api gateway": "API Gateway",
    "api gatcway": "API Gateway",
    "api galeway": "API Gateway",
    "cloudwatch": "Amazon CloudWatch",
    "amazon cloudwatch": "Amazon CloudWatch",
    "cloudtrail": "AWS CloudTrail",
    "aws cloudtrail": "AWS CloudTrail",
    "cloud trail": "AWS CloudTrail",
    "waf": "AWS WAF",
    "aws waf": "AWS WAF",
    "shield": "AWS Shield",
    "aws shield": "AWS Shield",
    "kms": "AWS KMS",
    "aws kms": "AWS KMS",
    "key management": "AWS KMS",
    "key management service": "AWS KMS",
    "aws key management service": "AWS KMS",
    "cognito": "Amazon Cognito",
    "iam": "AWS IAM",
    "route 53": "Amazon Route 53",
    "route53": "Amazon Route 53",
    "ses": "Amazon SES",
    "simple email service": "Amazon SES",
    "amazon ses": "Amazon SES",
    "amazon simple email service": "Amazon SES",
    "amazon simple email": "Amazon SES",
    "auto scaling": "Auto Scaling Group",
    "autoscaling": "Auto Scaling Group",
    "load balancer": "Load Balancer",
    "application load balancer": "Application Load Balancer",
    "application load balancer private subnet": "Application Load Balancer",
    "applicationloadbalancer": "Application Load Balancer",
    "network load balancer": "Network Load Balancer",
    "alb": "Application Load Balancer",
    "elb": "Elastic Load Balancer",
    "nlb": "Network Load Balancer",
    "vpc": "VPC",
    "virtual private cloud": "VPC",
    "backup": "AWS Backup",
    "aws backup": "AWS Backup",
    "elastic file system": "Amazon EFS",
    "efs": "Amazon EFS",
    "amazon elastic file system": "Amazon EFS",
    "nfs": "Amazon EFS",
    # Azure
    "microsoft entra": "Microsoft Entra ID",
    "entra id": "Microsoft Entra ID",
    "azure ad": "Microsoft Entra ID",
    "logic apps": "Azure Logic Apps",
    "logic app": "Azure Logic Apps",
    "apim": "Azure API Management",
    "developer portal": "Developer Portal",
    "dev portal": "Developer Portal",
    "resource group": "Resource Group",
}
