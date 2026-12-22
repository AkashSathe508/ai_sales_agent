"""Matplotlib chart and diagram generators (200 DPI PNG, consistent 3-color + neutral palette)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from app.tools.document_generator.calculators import format_currency
from app.tools.document_generator.schemas import DocumentROISummary, ProposalInput

# Strict 3-color + neutrals palette matching enterprise document design rules
PALETTE = {
    "navy": "#0F172A",  # Primary dark headings & borders
    "brand": "#312E81",  # Brand indigo
    "accent": "#059669",  # Positive emerald
    "slate": "#475569",  # Neutral dark text
    "muted": "#94A3B8",  # Neutral muted
    "surface": "#F8FAFC",  # Neutral light surface
    "tint_brand": "#EEF2FF",  # Soft indigo fill
    "tint_accent": "#ECFDF5",  # Soft emerald fill
    "white": "#FFFFFF",
}


def generate_architecture_diagram(proposal: ProposalInput, output_path: Path) -> Path:
    """Render a simple, client-facing 4-block solution architecture diagram (200 DPI PNG)."""
    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.6)
    ax.axis("off")
    fig.patch.set_facecolor(PALETTE["white"])

    ax.text(
        5.0,
        4.32,
        f"Solution Architecture for {proposal.client.name}",
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold",
        color=PALETTE["navy"],
    )

    blocks = [
        (
            0.35,
            "1. Client Channels & CRM",
            PALETTE["tint_brand"],
            PALETTE["brand"],
            [
                f"{proposal.client.size.split('(')[0].strip()}",
                "CRM Accounts & Opportunities",
                "RFP & Account Documents",
                "SSO / Role-Based Access",
            ],
        ),
        (
            2.80,
            "2. Knowledge & Context",
            PALETTE["surface"],
            PALETTE["navy"],
            [
                "Approved Case Studies",
                f"{proposal.client.industry[:26]}",
                "Security & SLA Policies",
                "Citation Traceability",
            ],
        ),
        (
            5.25,
            "3. Automation & Calculators",
            PALETTE["tint_brand"],
            PALETTE["brand"],
            [
                "Requirement Mapping (R1+)",
                "Catalog Pricing & GST Rules",
                "Deterministic ROI Engine",
                "Approval Policy Checks",
            ],
        ),
        (
            7.70,
            "4. Executive Deliverables",
            PALETTE["tint_accent"],
            PALETTE["accent"],
            [
                "Client Proposal (DOCX/PDF)",
                "Executive 12-Slide Deck",
                "Manager Sign-Off Audit",
                "Verified Client Dispatch",
            ],
        ),
    ]

    box_w = 1.95
    box_h = 2.75
    box_y = 0.95

    for idx, (x, title, fill, edge, lines) in enumerate(blocks):
        patch = FancyBboxPatch(
            (x, box_y),
            box_w,
            box_h,
            boxstyle="round,pad=0.06,rounding_size=0.14",
            facecolor=fill,
            edgecolor=edge,
            linewidth=1.6,
        )
        ax.add_patch(patch)

        header_patch = FancyBboxPatch(
            (x, box_y + box_h - 0.52),
            box_w,
            0.52,
            boxstyle="round,pad=0.02,rounding_size=0.10",
            facecolor=edge,
            edgecolor=edge,
            linewidth=0.8,
        )
        ax.add_patch(header_patch)
        ax.text(
            x + box_w / 2,
            box_y + box_h - 0.26,
            title,
            ha="center",
            va="center",
            fontsize=8.2,
            fontweight="bold",
            color=PALETTE["white"],
        )

        y_line = box_y + box_h - 0.88
        for item in lines:
            ax.text(
                x + 0.12,
                y_line,
                f"• {item[:30]}",
                ha="left",
                va="center",
                fontsize=7.4,
                color=PALETTE["slate"],
            )
            y_line -= 0.44

        if idx < len(blocks) - 1:
            ax.annotate(
                "",
                xy=(x + box_w + 0.45, box_y + box_h / 2),
                xytext=(x + box_w + 0.05, box_y + box_h / 2),
                arrowprops=dict(arrowstyle="->", color=PALETTE["navy"], lw=1.8),
            )

    # Bottom governance bar
    gov = FancyBboxPatch(
        (0.35, 0.22),
        9.30,
        0.46,
        boxstyle="round,pad=0.03,rounding_size=0.08",
        facecolor=PALETTE["surface"],
        edgecolor=PALETTE["muted"],
        linewidth=1.0,
    )
    ax.add_patch(gov)
    ax.text(
        5.0,
        0.45,
        "Enterprise Governance Layer: Tenant Data Isolation  |  Role-Based Access Control  |  Immutable Audit Trail  |  TLS Encryption",
        ha="center",
        va="center",
        fontsize=8.0,
        fontweight="bold",
        color=PALETTE["navy"],
    )

    plt.tight_layout(pad=0.3)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output_path


def generate_user_journey_diagram(
    steps: list[dict[str, str]],
    client_name: str,
    output_path: Path,
) -> Path:
    """Render a 5-6 step client user journey flow diagram (200 DPI PNG)."""
    fig, ax = plt.subplots(figsize=(9.2, 3.3), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3.6)
    ax.axis("off")
    fig.patch.set_facecolor(PALETTE["white"])

    ax.text(
        5.0,
        3.28,
        f"End-to-End Workflow for {client_name} Commercial Teams",
        ha="center",
        va="center",
        fontsize=11.5,
        fontweight="bold",
        color=PALETTE["navy"],
    )

    count = min(6, max(5, len(steps)))
    cols = 3
    box_w = 2.85
    box_h = 1.05
    xs = [0.35, 3.57, 6.79]
    ys = [1.80, 0.35]

    for idx in range(count):
        row = idx // cols
        col = idx % cols
        x = xs[col]
        y = ys[row]
        step = steps[idx]
        is_last = idx == count - 1
        fill = PALETTE["tint_accent"] if is_last else PALETTE["tint_brand"]
        edge = PALETTE["accent"] if is_last else PALETTE["brand"]

        patch = FancyBboxPatch(
            (x, y),
            box_w,
            box_h,
            boxstyle="round,pad=0.04,rounding_size=0.12",
            facecolor=fill,
            edgecolor=edge,
            linewidth=1.4,
        )
        ax.add_patch(patch)
        ax.text(
            x + 0.14,
            y + box_h - 0.25,
            step.get("step", f"Step {idx + 1}")[:30],
            ha="left",
            va="center",
            fontsize=8.5,
            fontweight="bold",
            color=edge,
        )
        detail = step.get("detail", "")
        # Wrap detail cleanly into 2 short lines
        words = detail.split()
        line1, line2 = [], []
        for w in words:
            if len(" ".join(line1 + [w])) <= 42:
                line1.append(w)
            elif len(" ".join(line2 + [w])) <= 42:
                line2.append(w)
        ax.text(
            x + 0.14,
            y + 0.47,
            " ".join(line1),
            ha="left",
            va="center",
            fontsize=7.3,
            color=PALETTE["slate"],
        )
        if line2:
            ax.text(
                x + 0.14,
                y + 0.23,
                " ".join(line2),
                ha="left",
                va="center",
                fontsize=7.3,
                color=PALETTE["slate"],
            )

        if col < cols - 1 and idx + 1 < count:
            ax.annotate(
                "",
                xy=(x + box_w + 0.35, y + box_h / 2),
                xytext=(x + box_w + 0.04, y + box_h / 2),
                arrowprops=dict(arrowstyle="->", color=PALETTE["navy"], lw=1.5),
            )

    # Connector from row 1 step 3 down to row 2 step 4
    if count > 3:
        ax.annotate(
            "",
            xy=(xs[0] + box_w / 2, ys[1] + box_h + 0.06),
            xytext=(xs[2] + box_w / 2, ys[0] - 0.04),
            arrowprops=dict(
                arrowstyle="->",
                color=PALETTE["muted"],
                lw=1.3,
                linestyle="--",
                connectionstyle="arc3,rad=0.10",
            ),
        )

    plt.tight_layout(pad=0.25)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output_path


def build_implementation_phases(timeline_weeks: int) -> list[dict[str, Any]]:
    """Deterministically split timeline_weeks into 4 structured delivery phases."""
    w = max(4, int(timeline_weeks))
    p1 = max(1, round(w * 0.25))
    p2 = max(1, round(w * 0.30))
    p3 = max(1, round(w * 0.25))
    p4 = max(1, w - p1 - p2 - p3)
    if p4 < 1:
        p4 = 1
        p2 = max(1, w - p1 - p3 - p4)

    phases = [
        {
            "phase": "Phase 1: Discovery & Tenant Setup",
            "start_week": 1,
            "duration_weeks": p1,
            "deliverables": "SSO & RBAC configuration, workspace provisioning, baseline KPI sign-off",
            "client_resp": "Provide SSO metadata, designate project sponsor & admin leads",
            "milestone": "Environment Ready",
        },
        {
            "phase": "Phase 2: CRM & Knowledge Integration",
            "start_week": 1 + p1,
            "duration_weeks": p2,
            "deliverables": "CRM pipeline sync, catalog pricing lock, indexed compliance & case-study hub",
            "client_resp": "Grant CRM API sandbox credentials & approve price book rules",
            "milestone": "Data & Catalog Verified",
        },
        {
            "phase": "Phase 3: UAT & Workflow Validation",
            "start_week": 1 + p1 + p2,
            "duration_weeks": p3,
            "deliverables": "End-to-end quote, ROI, DOCX/PDF export & manager approval gate testing",
            "client_resp": "Complete UAT test scenarios across pilot sales & finance reviewers",
            "milestone": "UAT Sign-Off",
        },
        {
            "phase": "Phase 4: Enablement & Production Go-Live",
            "start_week": 1 + p1 + p2 + p3,
            "duration_weeks": p4,
            "deliverables": "Role-based rep training, executive dashboard handover, production launch",
            "client_resp": "Coordinate rep attendance and confirm production cutover window",
            "milestone": "Production Go-Live",
        },
    ]
    return phases


def generate_gantt_chart(
    phases: list[dict[str, Any]],
    timeline_weeks: int,
    client_name: str,
    output_path: Path,
) -> Path:
    """Render a week-wise implementation Gantt chart (200 DPI PNG)."""
    fig, ax = plt.subplots(figsize=(9.0, 3.4), dpi=200)
    fig.patch.set_facecolor(PALETTE["white"])
    ax.set_facecolor(PALETTE["surface"])

    colors = [PALETTE["brand"], PALETTE["navy"], PALETTE["brand"], PALETTE["accent"]]
    labels = [p["phase"] for p in phases]
    y_pos = list(range(len(phases)))

    for idx, phase in enumerate(phases):
        start = phase["start_week"] - 1
        dur = phase["duration_weeks"]
        ax.barh(
            idx,
            dur,
            left=start,
            height=0.52,
            color=colors[idx % len(colors)],
            edgecolor=PALETTE["white"],
            linewidth=1.2,
            alpha=0.92,
        )
        end_week = phase["start_week"] + dur - 1
        span_txt = (
            f"Wk {phase['start_week']}" if dur == 1 else f"Wks {phase['start_week']}-{end_week}"
        )
        ax.text(
            start + dur + 0.15,
            idx,
            f"{span_txt} ({phase['milestone']})",
            va="center",
            ha="left",
            fontsize=8.2,
            fontweight="bold",
            color=PALETTE["navy"],
        )

    total_w = max(timeline_weeks, max(p["start_week"] + p["duration_weeks"] - 1 for p in phases))
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=8.8, fontweight="bold", color=PALETTE["navy"])
    ax.invert_yaxis()
    ax.set_xlim(0, total_w + max(2.8, total_w * 0.35))
    ax.set_xticks(range(0, total_w + 1))
    ax.set_xticklabels(
        [f"W{i}" if i > 0 else "Start" for i in range(0, total_w + 1)],
        fontsize=8.2,
        color=PALETTE["slate"],
    )
    ax.set_xlabel(
        "Implementation Timeline (Weeks)", fontsize=9.0, fontweight="bold", color=PALETTE["navy"]
    )
    ax.set_title(
        f"{total_w}-Week Phased Delivery Plan — {client_name}",
        fontsize=11,
        fontweight="bold",
        color=PALETTE["navy"],
        pad=10,
    )
    ax.grid(axis="x", linestyle="--", alpha=0.5, color=PALETTE["muted"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(pad=0.4)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output_path


def generate_roi_chart(
    roi: DocumentROISummary,
    client_name: str,
    output_path: Path,
) -> Path:
    """Render 12/24/36-month cumulative gross savings vs net benefit chart (200 DPI PNG)."""
    fig, ax = plt.subplots(figsize=(8.8, 3.8), dpi=200)
    fig.patch.set_facecolor(PALETTE["white"])
    ax.set_facecolor(PALETTE["surface"])

    horizons = ["12 Months", "24 Months", "36 Months"]
    gross_vals = [roi.benefit_12m_gross, roi.benefit_24m_gross, roi.benefit_36m_gross]
    net_vals = [roi.benefit_12m_net, roi.benefit_24m_net, roi.benefit_36m_net]

    scale = 1.0
    unit_label = roi.currency
    max_abs = max(max(abs(v) for v in gross_vals), max(abs(v) for v in net_vals), 1.0)
    if roi.currency == "INR" and max_abs >= 100_000:
        scale = 100_000.0
        unit_label = "INR Lakhs"
    elif max_abs >= 1_000_000:
        scale = 1_000_000.0
        unit_label = f"{roi.currency} (Millions)"

    gross_plot = [v / scale for v in gross_vals]
    net_plot = [v / scale for v in net_vals]

    x = [0, 1, 2]
    width = 0.34
    bars1 = ax.bar(
        [i - width / 2 for i in x],
        gross_plot,
        width=width,
        label="Cumulative Gross Savings",
        color=PALETTE["brand"],
        edgecolor=PALETTE["white"],
    )
    bars2 = ax.bar(
        [i + width / 2 for i in x],
        net_plot,
        width=width,
        label="Cumulative Net Benefit (After Investment & Ongoing Cost)",
        color=PALETTE["accent"],
        edgecolor=PALETTE["white"],
    )

    for bars, raw_vals in ((bars1, gross_vals), (bars2, net_vals)):
        for bar, raw in zip(bars, raw_vals):
            h = bar.get_height()
            label_txt = format_currency(raw, roi.currency, decimals=0)
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h + (max(gross_plot) * 0.025 if h >= 0 else -max(gross_plot) * 0.06),
                label_txt,
                ha="center",
                va="bottom" if h >= 0 else "top",
                fontsize=7.6,
                fontweight="bold",
                color=PALETTE["navy"],
            )

    ax.axhline(0, color=PALETTE["navy"], linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(horizons, fontsize=9.2, fontweight="bold", color=PALETTE["navy"])
    ax.set_ylabel(unit_label, fontsize=9.0, fontweight="bold", color=PALETTE["navy"])
    ax.set_ylim(min(0, min(net_plot) * 1.25), max(gross_plot) * 1.22)
    ax.set_title(
        f"12 / 24 / 36-Month Financial Benefit Projection — {client_name} (Payback: {roi.payback_display})",
        fontsize=10.5,
        fontweight="bold",
        color=PALETTE["navy"],
        pad=10,
    )
    ax.legend(loc="upper left", frameon=True, facecolor=PALETTE["white"], fontsize=8.2)
    ax.grid(axis="y", linestyle="--", alpha=0.5, color=PALETTE["muted"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(pad=0.4)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return output_path
