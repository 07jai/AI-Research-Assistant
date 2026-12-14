
import os
import tempfile
import re
from datetime import datetime
from xml.sax.saxutils import escape

import gradio as gr
from dotenv import load_dotenv
from ddgs import DDGS
from groq import Groq

# PDF Libraries
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable
)
from reportlab.lib.units import inch

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


# AI CONNECTION
def ask_ai(prompt):

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key or api_key == "YOUR_GROQ_API_KEY":
        raise ValueError(
            "Please add your Groq API key in the .env file."
        )

    client = Groq(api_key=api_key)

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )

    return response.choices[0].message.content


# AGENT 1: RESEARCH AGENT
def research_agent(topic):

    results = []

    with DDGS() as search:

        for result in search.text(
            topic,
            max_results=5
        ):
            results.append(result)

    return results


# AGENT 2: SUMMARIZER AGENT
def summarizer_agent(topic, results):

    source_data = ""

    for item in results:

        source_data += (
            f"\nTitle: {item.get('title', '')}"
            f"\nLink: {item.get('href', '')}"
            f"\nDetails: {item.get('body', '')}\n"
        )

    prompt = f"""
    Summarize the following research information.

    Topic: {topic}

    Information:
    {source_data}

    Give:
    1. Overview
    2. Key Findings
    3. Important Points
    4. Conclusion

    Do not invent facts.
    """

    return ask_ai(prompt)


# AGENT 3: REPORT GENERATOR
def report_generator_agent(topic, summary, results):

    references = "\n".join(
        f"- {item.get('title', '')}: {item.get('href', '')}"
        for item in results
    )

    prompt = f"""
    Create a professional student research report.

    Topic: {topic}

    Summary:
    {summary}

    References:
    {references}

    Include:
    1. Introduction
    2. Research Findings
    3. Discussion
    4. Conclusion
    5. References

    Use clear headings and professional language.
    Do not invent facts or references.
    """

    return ask_ai(prompt)


# PDF GENERATOR
def generate_pdf(topic, report):

    filename = (
        "AI_Research_Report_"
        + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        + ".pdf"
    )

    filepath = os.path.join(
        tempfile.gettempdir(),
        filename
    )

    pdf = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=55,
        leftMargin=55,
        topMargin=55,
        bottomMargin=55
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=21,
        textColor=colors.HexColor("#174EA6"),
        alignment=TA_CENTER,
        spaceAfter=15
    )

    heading_style = ParagraphStyle(
        "ReportHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#174EA6"),
        spaceBefore=14,
        spaceAfter=8
    )

    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontSize=10,
        leading=16,
        spaceAfter=8
    )

    story = []

    # TITLE
    story.append(
        Paragraph(
            "AI RESEARCH ASSISTANT",
            title_style
        )
    )

    story.append(
        Paragraph(
            "Research Report",
            ParagraphStyle(
                "Subtitle",
                parent=styles["Normal"],
                alignment=TA_CENTER,
                fontSize=13,
                textColor=colors.HexColor("#555555")
            )
        )
    )

    story.append(Spacer(1, 15))

    # TOPIC
    story.append(
        Paragraph(
            f"<b>Research Topic:</b> {escape(topic)}",
            body_style
        )
    )

    story.append(
        Paragraph(
            f"<b>Generated Date:</b> "
            f"{datetime.now().strftime('%d-%m-%Y')}",
            body_style
        )
    )

    story.append(Spacer(1, 15))

    story.append(
        HRFlowable(
            width="100%",
            color=colors.HexColor("#174EA6")
        )
    )

    story.append(Spacer(1, 15))

    # REPORT CONTENT
    for line in report.split("\n"):

        line = line.strip()

        if not line:
            story.append(Spacer(1, 5))
            continue

        # Escape unsafe HTML characters
        safe_line = escape(line)

        # Convert Markdown bold text
        safe_line = re.sub(
            r"\*\*(.*?)\*\*",
            r"<b>\1</b>",
            safe_line
        )

        # Main headings
        if line.startswith("# "):

            heading = escape(line[2:])

            story.append(
                Paragraph(
                    heading,
                    heading_style
                )
            )

        # Subheadings
        elif line.startswith("## ") or line.startswith("### "):

            heading = escape(
                line.lstrip("#").strip()
            )

            story.append(
                Paragraph(
                    heading,
                    heading_style
                )
            )

        # Bullet points
        elif line.startswith("- ") or line.startswith("* "):

            story.append(
                Paragraph(
                    "&#8226; " + safe_line[2:],
                    body_style
                )
            )

        # Numbered points
        elif re.match(r"^\d+[\.\)]\s", line):

            story.append(
                Paragraph(
                    safe_line,
                    body_style
                )
            )

        # Normal paragraphs
        else:

            story.append(
                Paragraph(
                    safe_line,
                    body_style
                )
            )

    # FOOTER
    def add_footer(canvas, document):

        canvas.saveState()

        canvas.setFont("Helvetica", 8)

        canvas.setFillColor(
            colors.HexColor("#777777")
        )

        canvas.drawString(
            55,
            30,
            "AI Research Assistant"
        )

        canvas.drawRightString(
            A4[0] - 55,
            30,
            f"Page {document.page}"
        )

        canvas.restoreState()

    pdf.build(
        story,
        onFirstPage=add_footer,
        onLaterPages=add_footer
    )

    return filepath


# MAIN FUNCTION
def run_assistant(topic):

    if not topic or len(topic.strip()) < 4:

        return (
            "Enter a valid topic.",
            "",
            "",
            None
        )

    try:

        # Research Agent
        results = research_agent(topic)

        if not results:

            return (
                "No search results found.",
                "",
                "",
                None
            )

        sources = "\n\n".join(
            f"**{i}. {r.get('title', '')}**\n"
            f"{r.get('href', '')}\n"
            f"{r.get('body', '')}"
            for i, r in enumerate(results, 1)
        )

        # Summarizer Agent
        summary = summarizer_agent(
            topic,
            results
        )

        # Report Generator Agent
        report = report_generator_agent(
            topic,
            summary,
            results
        )

        # PDF Generator
        pdf_file = generate_pdf(
            topic,
            report
        )

        return (
            sources,
            summary,
            report,
            pdf_file
        )

    except Exception as error:

        message = f"Error: {error}"

        return (
            message,
            "",
            "",
            None
        )


# GRADIO INTERFACE
with gr.Blocks(
    theme=gr.themes.Soft(),
    title="AI Research Assistant"
) as app:

    gr.Markdown("""
    # 🔎 AI Research Assistant

    ### Multi-Agent Research and Report Generation System

    Three AI Agents work together:

    🌐 Research Agent

    📝 Summarizer Agent

    📄 Report Generator Agent

    📥 PDF Report Generator
    """)

    topic = gr.Textbox(
        label="Enter Research Topic",
        placeholder="Example: Artificial Intelligence in Education"
    )

    start = gr.Button(
        "🚀 Start AI Research",
        variant="primary"
    )

    with gr.Tab("Research Results"):

        sources = gr.Markdown()

    with gr.Tab("Summary"):

        summary = gr.Markdown()

    with gr.Tab("Final Report"):

        report = gr.Markdown()

        pdf_file = gr.File(
            label="📥 Download Research Report (PDF)"
        )

    start.click(
        fn=run_assistant,
        inputs=topic,
        outputs=[
            sources,
            summary,
            report,
            pdf_file
        ]
    )

    gr.Markdown("""
    ---
    **AI Research Assistant | Week 3 Mini Project**
    """)


if __name__ == "__main__":

    app.launch()
 