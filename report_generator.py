"""
Gerador de Relatórios de Ameaças
=================================

Gera relatórios em PDF (ReportLab), Markdown e LaTeX a partir
do modelo de ameaças produzido pelo STRIDEAnalyzer.
"""

from __future__ import annotations

import os
import re
from datetime import datetime
from typing import Dict, List

from config import ReportConfig, get_logger

logger = get_logger(__name__)


class ThreatReportGenerator:
    """Gera relatórios em múltiplos formatos."""

    def __init__(self, config: ReportConfig | None = None) -> None:
        self.config = config or ReportConfig()

    # ──────────────────────────────────────────────────────────────
    # PDF (ReportLab)
    # ──────────────────────────────────────────────────────────────

    def generate_pdf_report(
        self,
        threat_model: Dict,
        output_path: str,
        diagram_path: str | None = None,
        architecture_image: str | None = None,
        detections_image: str | None = None,
        ocr_image: str | None = None,
    ) -> str:
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
            from reportlab.lib.units import mm
            from reportlab.platypus import (
                Image,
                PageBreak,
                Paragraph,
                SimpleDocTemplate,
                Spacer,
                Table,
                TableStyle,
            )
        except ImportError:
            logger.warning("reportlab não instalado — pulando PDF.")
            return ""

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        doc = SimpleDocTemplate(output_path, pagesize=A4,
                                topMargin=25 * mm, bottomMargin=25 * mm,
                                leftMargin=20 * mm, rightMargin=20 * mm)
        styles = getSampleStyleSheet()
        elements: list = []

        # Estilos customizados
        title_style = ParagraphStyle("CustomTitle", parent=styles["Title"],
                                     fontSize=24, spaceAfter=20, textColor=colors.HexColor("#1a1a2e"))
        h2 = ParagraphStyle("H2", parent=styles["Heading2"],
                            fontSize=16, spaceAfter=10, textColor=colors.HexColor("#16213e"))
        h3 = ParagraphStyle("H3", parent=styles["Heading3"],
                            fontSize=13, spaceAfter=6, textColor=colors.HexColor("#0f3460"))
        body = styles["BodyText"]

        # ── Capa ──
        elements.append(Spacer(1, 60 * mm))
        elements.append(Paragraph("Relatório de Análise STRIDE", title_style))
        elements.append(Spacer(1, 10 * mm))
        elements.append(Paragraph(f"Gerado em: {datetime.now():%d/%m/%Y %H:%M}", body))
        elements.append(PageBreak())

        # ── Diagrama ──
        arch_img = diagram_path or architecture_image
        for img_path, caption in [
            (arch_img, "Diagrama de Arquitetura"),
            (detections_image, "Componentes Detectados"),
            (ocr_image, "Textos Detectados (OCR)"),
        ]:
            if img_path and os.path.isfile(img_path):
                elements.append(Paragraph(caption, h2))
                try:
                    img = Image(img_path, width=170 * mm, height=120 * mm)
                    img.hAlign = "CENTER"
                    elements.append(img)
                except Exception:
                    elements.append(Paragraph("(imagem não pôde ser carregada)", body))
                elements.append(Spacer(1, 6 * mm))
        elements.append(PageBreak())

        # ── Resumo executivo ──
        summary = threat_model.get("summary", {})
        elements.append(Paragraph("Metodologia STRIDE", h2))
        elements.append(Paragraph(
            "STRIDE é uma metodologia de modelagem de ameaças desenvolvida pela Microsoft "
            "que classifica riscos de segurança em seis categorias: "
            "<b>S</b>poofing (falsificação de identidade), "
            "<b>T</b>ampering (adulteração de dados), "
            "<b>R</b>epudiation (repúdio de ações), "
            "<b>I</b>nformation Disclosure (vazamento de informações), "
            "<b>D</b>enial of Service (negação de serviço) e "
            "<b>E</b>levation of Privilege (escalação de privilégios). "
            "Cada componente detectado no diagrama de arquitetura é analisado "
            "contra estas categorias, gerando ameaças com severidade, probabilidade, "
            "score de risco e mitigações específicas referenciadas em padrões "
            "como OWASP Top 10, CWE e AWS Well-Architected Framework.", body))
        elements.append(Spacer(1, 6 * mm))

        elements.append(Paragraph("Resumo Executivo", h2))
        summary_data = [
            ["Métrica", "Valor"],
            ["Total de Componentes", str(summary.get("total_components", 0))],
            ["Total de Ameaças", str(summary.get("total_threats", 0))],
            ["Ameaças Críticas", str(summary.get("critical_threats", 0))],
            ["Ameaças Altas", str(summary.get("high_threats", 0))],
            ["Ameaças Médias", str(summary.get("medium_threats", 0))],
            ["Ameaças Baixas", str(summary.get("low_threats", 0))],
        ]
        t = Table(summary_data, colWidths=[100 * mm, 60 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 10 * mm))

        # ── Detalhes por componente ──
        for comp in threat_model.get("components", []):
            elements.append(Paragraph(f"{comp['name']} ({comp['type']})", h2))
            for threat in comp.get("threats", []):
                cat = threat.get("category", "N/A")
                sev = threat.get("severity", "N/A")
                risk = threat.get("risk_level", "N/A")
                elements.append(Paragraph(f"[{cat}] — Severidade: {sev} | Risco: {risk}", h3))
                elements.append(Paragraph(threat.get("description", ""), body))

                if threat.get("mitigation"):
                    elements.append(Paragraph("<b>Mitigações:</b>", body))
                    for m in threat["mitigation"]:
                        elements.append(Paragraph(f"  • {m}", body))

                if threat.get("references"):
                    refs = ", ".join(threat["references"])
                    elements.append(Paragraph(f"<b>Referências:</b> {refs}", body))

                elements.append(Spacer(1, 4 * mm))

            elements.append(PageBreak())

        # ── Fluxos de dados ──
        data_flows = threat_model.get("data_flows", [])
        if data_flows:
            elements.append(Paragraph("Ameaças em Fluxos de Dados", h2))
            elements.append(Paragraph(
                f"{len(data_flows)} fluxos de dados identificados entre componentes. "
                "As ameaças abaixo referem-se a riscos no canal de comunicação.", body))
            elements.append(Spacer(1, 4 * mm))
            for flow in data_flows:
                elements.append(Paragraph(
                    f"{flow['source']} → {flow['target']}", h3))
                for threat in flow.get("threats", []):
                    cat = threat.get("category", "N/A")
                    sev = threat.get("severity", "N/A")
                    risk = threat.get("risk_level", "N/A")
                    elements.append(Paragraph(
                        f"[{cat}] — Severidade: {sev} | Risco: {risk}", body))
                    elements.append(Paragraph(threat.get("description", ""), body))
                    if threat.get("mitigation"):
                        for m in threat["mitigation"]:
                            elements.append(Paragraph(f"  • {m}", body))
                    elements.append(Spacer(1, 3 * mm))
            elements.append(PageBreak())

        # ── Análise Executiva LLM ──
        llm_text = threat_model.get("llm_analysis", "")
        if llm_text:
            elements.append(Paragraph("Análise Executiva (IA)", h2))
            elements.append(Paragraph(
                "<i>Análise gerada automaticamente por modelo de linguagem (LLM) "
                "a partir do threat model produzido.</i>", body))
            elements.append(Spacer(1, 4 * mm))
            for paragraph in llm_text.split("\n\n"):
                paragraph = paragraph.strip()
                if paragraph:
                    elements.append(Paragraph(paragraph.replace("\n", "<br/>"), body))
                    elements.append(Spacer(1, 3 * mm))
            elements.append(PageBreak())

        # ── Conclusão ──
        elements.append(Paragraph("Conclusão e Recomendações", h2))
        total = summary.get("total_threats", 0)
        crit = summary.get("critical_threats", 0)
        high = summary.get("high_threats", 0)
        n_comp = summary.get("total_components", 0)
        n_flows = len(data_flows)
        elements.append(Paragraph(
            f"A análise identificou <b>{total} ameaças</b> em {n_comp} componentes"
            f"{f' e {n_flows} fluxos de dados' if n_flows else ''}. "
            f"Destas, <b>{crit} são críticas</b> e <b>{high} são de alta severidade</b>, "
            "exigindo atenção prioritária.", body))
        elements.append(Spacer(1, 4 * mm))
        elements.append(Paragraph("<b>Recomendações prioritárias:</b>", body))
        recommendations = [
            "1. Remediar imediatamente todas as ameaças de severidade Crítica.",
            "2. Implementar criptografia TLS 1.2+ em todas as comunicações.",
            "3. Aplicar o princípio do menor privilégio em IAM/RBAC.",
            "4. Habilitar logging centralizado e imutável para auditoria.",
            "5. Realizar testes de penetração regulares nos componentes expostos.",
            "6. Automatizar detecção de misconfiguration com ferramentas CSPM.",
        ]
        for rec in recommendations:
            elements.append(Paragraph(rec, body))
        elements.append(Spacer(1, 6 * mm))

        doc.build(elements)
        logger.info("PDF gerado: %s", output_path)
        return output_path

    # ──────────────────────────────────────────────────────────────
    # Markdown
    # ──────────────────────────────────────────────────────────────

    def generate_markdown_report(
        self,
        threat_model: Dict,
        output_path: str,
        diagram_path: str | None = None,
        architecture_image: str | None = None,
        detections_image: str | None = None,
        ocr_image: str | None = None,
    ) -> str:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        lines: List[str] = []
        _a = lines.append

        _a("# Relatório de Análise STRIDE\n")
        _a(f"*Gerado em: {datetime.now():%d/%m/%Y %H:%M}*\n")

        # Metodologia
        _a("## Metodologia STRIDE\n")
        _a("STRIDE é uma metodologia de modelagem de ameaças desenvolvida pela Microsoft ")
        _a("que classifica riscos de segurança em seis categorias:\n")
        _a("| Categoria | Descrição |")
        _a("|-----------|-----------|")
        _a("| **S**poofing | Falsificação de identidade |")
        _a("| **T**ampering | Adulteração de dados |")
        _a("| **R**epudiation | Repúdio de ações |")
        _a("| **I**nformation Disclosure | Vazamento de informações |")
        _a("| **D**enial of Service | Negação de serviço |")
        _a("| **E**levation of Privilege | Escalação de privilégios |")
        _a("")
        _a("Cada componente é analisado contra estas categorias, gerando ameaças com ")
        _a("severidade, probabilidade, score de risco e mitigações referenciadas ")
        _a("(OWASP Top 10, CWE, AWS Well-Architected).\n")

        arch_img = diagram_path or architecture_image
        for img_path, caption in [
            (arch_img, "Diagrama de Arquitetura"),
            (detections_image, "Componentes Detectados"),
            (ocr_image, "Textos Detectados (OCR)"),
        ]:
            if img_path and os.path.isfile(img_path):
                _a(f"## {caption}\n")
                _a(f"![{caption}]({img_path})\n")

        # Resumo
        s = threat_model.get("summary", {})
        _a("## Resumo Executivo\n")
        _a("| Métrica | Valor |")
        _a("|---------|------:|")
        _a(f"| Componentes | {s.get('total_components', 0)} |")
        _a(f"| Total de Ameaças | {s.get('total_threats', 0)} |")
        _a(f"| Críticas | {s.get('critical_threats', 0)} |")
        _a(f"| Altas | {s.get('high_threats', 0)} |")
        _a(f"| Médias | {s.get('medium_threats', 0)} |")
        _a(f"| Baixas | {s.get('low_threats', 0)} |")
        _a("")

        # Componentes
        for comp in threat_model.get("components", []):
            _a(f"## {comp['name']} ({comp['type']})\n")
            for t in comp.get("threats", []):
                _a(f"### [{t.get('category', '')}] — Severidade: {t.get('severity', '')} | Risco: {t.get('risk_level', '')}\n")
                _a(f"{t.get('description', '')}\n")
                if t.get("mitigation"):
                    _a("**Mitigações:**\n")
                    for m in t["mitigation"]:
                        _a(f"- {m}")
                    _a("")
                if t.get("references"):
                    _a(f"**Referências:** {', '.join(t['references'])}\n")
                _a("---\n")

        # Fluxos de dados
        data_flows = threat_model.get("data_flows", [])
        if data_flows:
            _a("## Ameaças em Fluxos de Dados\n")
            _a(f"{len(data_flows)} fluxos de dados identificados entre componentes.\n")
            for flow in data_flows:
                _a(f"### {flow['source']} → {flow['target']}\n")
                for t in flow.get("threats", []):
                    _a(f"**[{t.get('category', '')}]** — Severidade: {t.get('severity', '')} | Risco: {t.get('risk_level', '')}\n")
                    _a(f"{t.get('description', '')}\n")
                    if t.get("mitigation"):
                        _a("**Mitigações:**")
                        for m in t["mitigation"]:
                            _a(f"- {m}")
                        _a("")
                _a("---\n")

        # Análise Executiva LLM
        llm_text = threat_model.get("llm_analysis", "")
        if llm_text:
            _a("## Análise Executiva (IA)\n")
            _a("*Análise gerada automaticamente por modelo de linguagem (LLM) ")
            _a("a partir do threat model produzido.*\n")
            _a(llm_text)
            _a("")

        # Conclusão
        total = s.get("total_threats", 0)
        crit = s.get("critical_threats", 0)
        high = s.get("high_threats", 0)
        n_comp = s.get("total_components", 0)
        _a("## Conclusão e Recomendações\n")
        _a(f"A análise identificou **{total} ameaças** em {n_comp} componentes")
        if data_flows:
            _a(f" e {len(data_flows)} fluxos de dados")
        _a(f". Destas, **{crit} são críticas** e **{high} de alta severidade**.\n")
        _a("### Recomendações Prioritárias\n")
        _a("1. Remediar imediatamente todas as ameaças de severidade Crítica.")
        _a("2. Implementar criptografia TLS 1.2+ em todas as comunicações.")
        _a("3. Aplicar o princípio do menor privilégio em IAM/RBAC.")
        _a("4. Habilitar logging centralizado e imutável para auditoria.")
        _a("5. Realizar testes de penetração regulares nos componentes expostos.")
        _a("6. Automatizar detecção de misconfiguration com ferramentas CSPM.")
        _a("")

        text = "\n".join(lines)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text)
        logger.info("Markdown gerado: %s", output_path)
        return output_path

    # ──────────────────────────────────────────────────────────────
    # LaTeX
    # ──────────────────────────────────────────────────────────────

    def generate_latex_report(
        self,
        threat_model: Dict,
        output_path: str,
        diagram_path: str | None = None,
        architecture_image: str | None = None,
        detections_image: str | None = None,
        ocr_image: str | None = None,
    ) -> str:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        lines: List[str] = []
        _a = lines.append

        _a(r"\documentclass[12pt,a4paper]{article}")
        _a(r"\usepackage[utf8]{inputenc}")
        _a(r"\usepackage[T1]{fontenc}")
        _a(r"\usepackage[brazil]{babel}")
        _a(r"\usepackage{geometry}")
        _a(r"\geometry{margin=2.5cm}")
        _a(r"\usepackage{booktabs}")
        _a(r"\usepackage{graphicx}")
        _a(r"\usepackage{xcolor}")
        _a(r"\usepackage{hyperref}")
        _a(r"\usepackage{enumitem}")
        _a("")
        _a(r"\title{Relatório de Análise STRIDE}")
        _a(r"\author{FIAP Software Security --- Tech Challenge 5}")
        _a(f"\\date{{{datetime.now():%d/%m/%Y}}}")
        _a("")
        _a(r"\begin{document}")
        _a(r"\maketitle")
        _a(r"\tableofcontents")
        _a(r"\newpage")
        _a("")

        # Diagrama e imagens de detecção
        arch_img = diagram_path or architecture_image
        for img_path, section_title, caption in [
            (arch_img, "Diagrama de Arquitetura", "Diagrama analisado"),
            (detections_image, "Componentes Detectados", "Componentes identificados"),
            (ocr_image, "Textos Detectados (OCR)", "Textos extraídos via OCR"),
        ]:
            if img_path and os.path.isfile(img_path):
                tex_path = img_path.replace("\\", "/")
                _a(f"\\section{{{section_title}}}")
                _a(r"\begin{figure}[h]")
                _a(r"\centering")
                _a(f"\\includegraphics[width=0.9\\textwidth]{{{tex_path}}}")
                _a(f"\\caption{{{caption}}}")
                _a(r"\end{figure}")
                _a("")

        # Resumo
        s = threat_model.get("summary", {})

        # Metodologia
        _a(r"\section{Metodologia STRIDE}")
        _a(r"STRIDE é uma metodologia de modelagem de ameaças desenvolvida pela Microsoft ")
        _a(r"que classifica riscos de segurança em seis categorias:")
        _a(r"\begin{description}[nosep]")
        _a(r"  \item[Spoofing] Falsificação de identidade.")
        _a(r"  \item[Tampering] Adulteração de dados.")
        _a(r"  \item[Repudiation] Repúdio de ações.")
        _a(r"  \item[Information Disclosure] Vazamento de informações.")
        _a(r"  \item[Denial of Service] Negação de serviço.")
        _a(r"  \item[Elevation of Privilege] Escalação de privilégios.")
        _a(r"\end{description}")
        _a(r"Cada componente detectado é analisado contra estas categorias, gerando")
        _a(r"ameaças com severidade, probabilidade, score de risco e mitigações")
        _a(r"referenciadas (OWASP Top~10, CWE, AWS Well-Architected Framework).")
        _a("")

        _a(r"\section{Resumo Executivo}")
        _a(r"\begin{table}[h]")
        _a(r"\centering")
        _a(r"\begin{tabular}{lr}")
        _a(r"\toprule")
        _a(r"\textbf{Métrica} & \textbf{Valor} \\")
        _a(r"\midrule")
        _a(f"Componentes & {s.get('total_components', 0)} \\\\")
        _a(f"Total de Ameaças & {s.get('total_threats', 0)} \\\\")
        _a(f"Críticas & {s.get('critical_threats', 0)} \\\\")
        _a(f"Altas & {s.get('high_threats', 0)} \\\\")
        _a(f"Médias & {s.get('medium_threats', 0)} \\\\")
        _a(f"Baixas & {s.get('low_threats', 0)} \\\\")
        _a(r"\bottomrule")
        _a(r"\end{tabular}")
        _a(r"\end{table}")
        _a("")

        # Componentes
        for comp in threat_model.get("components", []):
            name = self._escape_latex(comp["name"])
            ctype = self._escape_latex(comp["type"])
            _a(f"\\section{{{name} ({ctype})}}")
            for t in comp.get("threats", []):
                cat = self._escape_latex(t.get("category", ""))
                sev = self._escape_latex(t.get("severity", ""))
                risk = self._escape_latex(t.get("risk_level", ""))
                desc = self._escape_latex(t.get("description", ""))
                _a(f"\\subsection{{[{cat}] — Severidade: {sev} | Risco: {risk}}}")
                _a(f"{desc}\n")

                if t.get("mitigation"):
                    _a(r"\textbf{Mitigações:}")
                    _a(r"\begin{itemize}[nosep]")
                    for m in t["mitigation"]:
                        _a(f"  \\item {self._escape_latex(m)}")
                    _a(r"\end{itemize}")

                if t.get("references"):
                    refs = ", ".join(self._escape_latex(r) for r in t["references"])
                    _a(f"\\textbf{{Referências:}} {refs}\n")

            _a(r"\newpage")

        # Fluxos de dados
        data_flows = threat_model.get("data_flows", [])
        if data_flows:
            _a(r"\section{Ameaças em Fluxos de Dados}")
            _a(f"{len(data_flows)} fluxos de dados identificados entre componentes.")
            _a("As ameaças abaixo referem-se a riscos no canal de comunicação.")
            _a("")
            for flow in data_flows:
                src = self._escape_latex(flow["source"])
                tgt = self._escape_latex(flow["target"])
                _a(f"\\subsection{{{src} $\\rightarrow$ {tgt}}}")
                for t in flow.get("threats", []):
                    cat = self._escape_latex(t.get("category", ""))
                    sev = self._escape_latex(t.get("severity", ""))
                    risk = self._escape_latex(t.get("risk_level", ""))
                    desc = self._escape_latex(t.get("description", ""))
                    _a(f"\\textbf{{[{cat}]}} --- Severidade: {sev} | Risco: {risk}\\\\")
                    _a(f"{desc}")
                    if t.get("mitigation"):
                        _a(r"\begin{itemize}[nosep]")
                        for m in t["mitigation"]:
                            _a(f"  \\item {self._escape_latex(m)}")
                        _a(r"\end{itemize}")
                    _a("")
            _a(r"\newpage")

        # Análise Executiva LLM
        llm_text = threat_model.get("llm_analysis", "")
        if llm_text:
            _a(r"\section{Análise Executiva (IA)}")
            _a(r"\textit{Análise gerada automaticamente por modelo de linguagem (LLM)")
            _a(r"a partir do threat model produzido.}")
            _a("")
            for paragraph in llm_text.split("\n\n"):
                paragraph = paragraph.strip()
                if paragraph:
                    _a(self._escape_latex(paragraph))
                    _a("")
            _a(r"\newpage")

        # Conclusão
        total = s.get("total_threats", 0)
        crit = s.get("critical_threats", 0)
        high = s.get("high_threats", 0)
        n_comp = s.get("total_components", 0)
        _a(r"\section{Conclusão e Recomendações}")
        _a(f"A análise identificou \\textbf{{{total} ameaças}} em {n_comp} componentes")
        if data_flows:
            _a(f" e {len(data_flows)} fluxos de dados")
        _a(f". Destas, \\textbf{{{crit} são críticas}} e \\textbf{{{high} são de alta severidade}}.")
        _a("")
        _a(r"\subsection{Recomendações Prioritárias}")
        _a(r"\begin{enumerate}[nosep]")
        _a(r"  \item Remediar imediatamente todas as ameaças de severidade Crítica.")
        _a(r"  \item Implementar criptografia TLS 1.2+ em todas as comunicações.")
        _a(r"  \item Aplicar o princípio do menor privilégio em IAM/RBAC.")
        _a(r"  \item Habilitar logging centralizado e imutável para auditoria.")
        _a(r"  \item Realizar testes de penetração regulares nos componentes expostos.")
        _a(r"  \item Automatizar detecção de misconfiguration com ferramentas CSPM.")
        _a(r"\end{enumerate}")
        _a("")

        _a(r"\end{document}")

        text = "\n".join(lines)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text)
        logger.info("LaTeX gerado: %s", output_path)
        return output_path

    # ── helpers ────────────────────────────────────────────────────

    @staticmethod
    def _escape_latex(text: str) -> str:
        """Escapa caracteres especiais do LaTeX."""
        specials = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
                    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
                    "^": r"\textasciicircum{}"}
        pattern = re.compile("|".join(re.escape(k) for k in specials))
        return pattern.sub(lambda m: specials[m.group()], text)
