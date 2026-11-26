from __future__ import annotations

import os
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = Path(os.environ.get("SPRINTFORGE_REPORT_TEMPLATE", ROOT / "project-report-template.docx"))
OUTPUT = ROOT / "artifacts" / "SprintForge_Project_Report.docx"
DIAGRAM_DIR = ROOT / "artifacts" / "report-diagrams"
BLACK = RGBColor(0, 0, 0)
BLUE = (31, 78, 121)
LIGHT_BLUE = (221, 235, 247)
GRAY = (89, 89, 89)


def font(size: int, bold: bool = False):
    candidates = [
        Path("C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def rounded_box(draw: ImageDraw.ImageDraw, xy, title: str, lines: list[str], fill=LIGHT_BLUE):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=24, fill=fill, outline=BLUE, width=4)
    draw.text((x1 + 22, y1 + 16), title, font=font(30, True), fill=(0, 0, 0))
    y = y1 + 60
    for line in lines:
        draw.text((x1 + 24, y), line, font=font(23), fill=(0, 0, 0))
        y += 31


def arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int]):
    draw.line([start, end], fill=GRAY, width=6)
    x, y = end
    if abs(end[0] - start[0]) >= abs(end[1] - start[1]):
        direction = 1 if end[0] > start[0] else -1
        points = [(x, y), (x - direction * 22, y - 13), (x - direction * 22, y + 13)]
    else:
        direction = 1 if end[1] > start[1] else -1
        points = [(x, y), (x - 13, y - direction * 22), (x + 13, y - direction * 22)]
    draw.polygon(points, fill=GRAY)


def save_diagrams() -> dict[str, Path]:
    DIAGRAM_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    rounded_box(draw, (70, 325, 320, 545), "Client", ["Web or mobile", "Bearer token", "JSON over HTTPS"])
    rounded_box(draw, (420, 180, 730, 410), "HTTP and Router", ["Request parsing", "Route matching", "Error envelope"])
    rounded_box(draw, (420, 500, 730, 730), "Security", ["Token signature", "Expiry check", "Role lookup"])
    rounded_box(draw, (835, 180, 1145, 410), "Service Layer", ["Business rules", "Transactions", "Concurrency"])
    rounded_box(draw, (835, 500, 1145, 730), "Repositories", ["Parameterized SQL", "Row mapping", "Query filters"])
    rounded_box(draw, (1250, 325, 1530, 545), "SQLite", ["Foreign keys", "WAL mode", "Indexes and audit"])
    arrow(draw, (320, 435), (420, 300)); arrow(draw, (320, 435), (420, 615))
    arrow(draw, (730, 295), (835, 295)); arrow(draw, (730, 615), (835, 615))
    arrow(draw, (990, 410), (990, 500)); arrow(draw, (1145, 615), (1250, 435))
    paths["architecture"] = DIAGRAM_DIR / "architecture.png"; image.save(paths["architecture"])

    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    steps = [
        ("1 Request", ["Parse method and path", "Read headers and JSON"]),
        ("2 Authenticate", ["Verify HMAC signature", "Check token expiry"]),
        ("3 Authorize", ["Load membership", "Check project role"]),
        ("4 Validate", ["Normalize fields", "Reject invalid input"]),
        ("5 Transact", ["Apply business rule", "Write audit record"]),
        ("6 Respond", ["Return stable JSON", "Set HTTP status"]),
    ]
    positions = [
        (70, 110, 470, 340), (600, 110, 1000, 340), (1130, 110, 1530, 340),
        (1130, 560, 1530, 790), (600, 560, 1000, 790), (70, 560, 470, 790),
    ]
    for (title, details), position in zip(steps, positions):
        rounded_box(draw, position, title, details, fill=(242, 246, 250))
    arrow(draw, (470, 225), (600, 225))
    arrow(draw, (1000, 225), (1130, 225))
    arrow(draw, (1330, 340), (1330, 560))
    arrow(draw, (1130, 675), (1000, 675))
    arrow(draw, (600, 675), (470, 675))
    paths["request_flow"] = DIAGRAM_DIR / "request-flow.png"; image.save(paths["request_flow"])

    image = Image.new("RGB", (1600, 1050), "white")
    draw = ImageDraw.Draw(image)
    boxes = {
        "Users": ((60, 80, 420, 300), ["id PK", "email UNIQUE", "password_hash", "created_at"]),
        "Projects": ((620, 60, 980, 300), ["id PK", "owner_id FK", "slug UNIQUE", "version"]),
        "Memberships": ((1120, 80, 1540, 300), ["project_id PK/FK", "user_id PK/FK", "role", "created_at"]),
        "Tasks": ((580, 430, 1020, 760), ["id PK", "project_id FK", "assignee_id FK", "status and priority", "version and due_date"]),
        "Comments": ((70, 780, 500, 1000), ["id PK", "task_id FK", "author_id FK", "body and created_at"]),
        "Audit Logs": ((1100, 780, 1530, 1000), ["id PK", "actor_id FK", "resource identity", "metadata_json"]),
    }
    for title, (xy, lines) in boxes.items():
        rounded_box(draw, xy, title, lines)
    arrow(draw, (420, 190), (620, 180)); arrow(draw, (980, 180), (1120, 190))
    arrow(draw, (800, 300), (800, 430)); arrow(draw, (580, 650), (500, 840))
    arrow(draw, (1020, 650), (1100, 840)); arrow(draw, (1120, 250), (980, 520))
    paths["er"] = DIAGRAM_DIR / "er-diagram.png"; image.save(paths["er"])

    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    rounded_box(draw, (70, 300, 350, 570), "Internet", ["HTTPS clients", "DNS", "Public endpoint"])
    rounded_box(draw, (440, 180, 760, 440), "Application Load Balancer", ["TLS termination", "Health checks", "Request routing"])
    rounded_box(draw, (440, 520, 760, 780), "CloudWatch", ["Logs", "Metrics", "Alarms"])
    rounded_box(draw, (850, 180, 1160, 440), "ECS Fargate", ["SprintForge container", "Private subnets", "Non-root runtime"])
    rounded_box(draw, (1240, 180, 1530, 440), "RDS PostgreSQL", ["Multi-AZ option", "Backups", "Encryption"])
    rounded_box(draw, (850, 520, 1160, 780), "Secrets Manager", ["Signing secret", "Rotation", "Least privilege"])
    arrow(draw, (350, 435), (440, 310)); arrow(draw, (760, 310), (850, 310)); arrow(draw, (1160, 310), (1240, 310))
    arrow(draw, (1005, 440), (1005, 520)); arrow(draw, (850, 650), (760, 650))
    paths["deployment"] = DIAGRAM_DIR / "aws-deployment.png"; image.save(paths["deployment"])

    image = Image.new("RGB", (1600, 800), "white")
    draw = ImageDraw.Draw(image)
    labels = ["Commit", "Compile", "Unit tests", "Service tests", "HTTP smoke", "Artifact"]
    for index, label in enumerate(labels):
        x = 55 + index * 255
        rounded_box(draw, (x, 275, x + 205, 520), label, ["Automated gate", "Fail fast", "Repeatable output"], fill=(242, 246, 250))
        if index < len(labels) - 1:
            arrow(draw, (x + 205, 395), (x + 255, 395))
    paths["ci"] = DIAGRAM_DIR / "ci-pipeline.png"; image.save(paths["ci"])

    image = Image.new("RGB", (1600, 850), "white")
    draw = ImageDraw.Draw(image)
    draw.polygon([(240, 690), (1360, 690), (1120, 500), (480, 500)], fill=(221, 235, 247), outline=BLUE)
    draw.polygon([(430, 470), (1170, 470), (1010, 300), (590, 300)], fill=(226, 239, 218), outline=(84, 130, 53))
    draw.polygon([(610, 270), (990, 270), (900, 110), (700, 110)], fill=(255, 230, 204), outline=(196, 98, 16))
    draw.text((650, 610), "Unit tests: fast and focused", font=font(34, True), fill=(0, 0, 0))
    draw.text((625, 380), "Service and router tests", font=font(34, True), fill=(0, 0, 0))
    draw.text((700, 175), "HTTP smoke", font=font(34, True), fill=(0, 0, 0))
    paths["testing"] = DIAGRAM_DIR / "test-pyramid.png"; image.save(paths["testing"])
    return paths


def set_run_font(run, size: float = 12, bold: bool | None = None, color=BLACK):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), "Times New Roman")
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), "Times New Roman")
    run.font.size = Pt(size)
    run.font.color.rgb = color
    if bold is not None:
        run.bold = bold


def replace_paragraph(paragraph, text: str, *, size: float = 12, bold: bool = False, align=None):
    for run in list(paragraph.runs):
        paragraph._element.remove(run._element)
    run = paragraph.add_run(text)
    set_run_font(run, size, bold)
    if align is not None:
        paragraph.alignment = align


def configure_document(doc: Document):
    section = doc.sections[0]
    section.left_margin = Inches(1.25)
    section.right_margin = Inches(1.25)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    normal.paragraph_format.space_after = Pt(7)

    for style_name, size, align in (
        ("Title", 18, WD_ALIGN_PARAGRAPH.CENTER),
        ("Heading 1", 14, WD_ALIGN_PARAGRAPH.CENTER),
        ("Heading 2", 14, WD_ALIGN_PARAGRAPH.LEFT),
        ("Heading 3", 12, WD_ALIGN_PARAGRAPH.LEFT),
    ):
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK
        style.paragraph_format.alignment = align
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(12)


def remove_after(doc: Document, paragraph_index: int):
    anchor = doc.paragraphs[paragraph_index]._element
    body = doc._body._element
    children = list(body)
    start = children.index(anchor)
    for child in children[start:]:
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def remove_after_paragraph(doc: Document, paragraph):
    body = doc._body._element
    children = list(body)
    start = children.index(paragraph._element) + 1
    for child in children[start:]:
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def remove_paragraphs(paragraphs):
    for paragraph in paragraphs:
        parent = paragraph._element.getparent()
        if parent is not None:
            parent.remove(paragraph._element)


def shade_cell(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=100, start=100, bottom=100, end=100):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table, color: str = "D9D9D9", size: str = "8"):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def add_table(doc: Document, caption: str, headers: list[str], rows: list[list[str]], widths=None):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1
    run = p.add_run(caption)
    set_run_font(run, 12, True)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    header_cells = table.rows[0].cells
    for index, header in enumerate(headers):
        header_cells[index].text = header
        shade_cell(header_cells[index], "1F4E79")
        header_cells[index].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for run in header_cells[index].paragraphs[0].runs:
            set_run_font(run, 10.5, True, RGBColor(255, 255, 255))
        if widths:
            header_cells[index].width = Inches(widths[index])
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(values):
            cells[index].text = str(value)
            cells[index].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cells[index])
            if row_index % 2 == 1:
                shade_cell(cells[index], "EAF2F8")
            for paragraph in cells[index].paragraphs:
                paragraph.paragraph_format.line_spacing = 1
                paragraph.paragraph_format.space_after = Pt(2)
                for run in paragraph.runs:
                    set_run_font(run, 10.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_figure(doc: Document, path: Path, caption: str, width: float = 6.0):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.add_run().add_picture(str(path), width=Inches(width))
    caption_p = doc.add_paragraph()
    caption_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_p.paragraph_format.line_spacing = 1
    run = caption_p.add_run(caption)
    set_run_font(run, 11, True)


def add_body_paragraph(doc: Document, text: str):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.left_indent = Inches(0)
    paragraph.paragraph_format.right_indent = Inches(0)
    paragraph.paragraph_format.first_line_indent = Inches(0.3)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    run = paragraph.add_run(text)
    set_run_font(run, 12)


def add_bullets(doc: Document, bullets: list[str]):
    for text in bullets:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.left_indent = Inches(0.3)
        paragraph.paragraph_format.first_line_indent = Inches(-0.18)
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        paragraph.paragraph_format.space_after = Pt(3)
        for run in paragraph.runs:
            set_run_font(run, 12)
        set_run_font(paragraph.add_run(f"• {text}"), 12)


SECTIONS = [
    {
        "title": "Abstract",
        "paragraphs": [
            "SprintForge is a secure project and task-management backend designed for small teams that need a reliable shared view of delivery work. The project demonstrates how authentication, authorization, relational data modeling, API design, validation, transactions, testing, and deployment can be combined in one coherent backend service. It uses Python's standard library and SQLite so the complete application can be evaluated without downloading runtime dependencies.",
            "The implemented API supports account registration and login, project creation, role-based membership, task planning and assignment, comments, audit logs, search, pagination, optimistic concurrency, and project analytics. Passwords are protected with salted PBKDF2-SHA256 hashes, bearer tokens are signed with HMAC-SHA256, SQL statements use parameter binding, and all write operations run within explicit database transactions. The data model enforces foreign keys, uniqueness, enumerated values, and indexes for common query paths.",
            "Verification included ten automated tests across security helpers, service workflows, authorization, concurrency behavior, request routing, validation, and a live HTTP smoke test. All ten tests passed. A local benchmark of 200 task-search operations over 100 tasks measured a mean of 13.580 milliseconds and a 95th-percentile latency of 17.502 milliseconds. These results show that the design is suitable for educational use and low-volume team deployments, while the documented architecture provides a clear migration path to PostgreSQL and horizontally scaled infrastructure.",
        ],
    },
    {
        "title": "Project Description",
        "paragraphs": [
            "SprintForge addresses a common operational problem: teams often coordinate work through disconnected spreadsheets, chat messages, and personal notes. Those tools make ownership ambiguous, hide delivery risk, and provide weak history when priorities or responsibilities change. SprintForge centralizes projects, members, tasks, comments, and progress indicators behind a consistent REST interface.",
            "The service is intentionally backend-focused. It exposes JSON endpoints that can support a web interface, mobile client, command-line tool, or automated integration. The design separates transport concerns from business rules and persistence. HTTP parsing is handled by a thin adapter, routing establishes identity, services enforce permissions and transactions, repositories execute parameterized SQL, and SQLite provides durable storage with foreign-key integrity.",
            "The software is distributed with a seed script, Docker image, Compose configuration, OpenAPI description, architecture and security notes, benchmark utility, and continuous-integration workflow. This makes the repository more than a set of source files: it is a reproducible software package that another developer can run, test, inspect, and extend.",
        ],
    },
    {
        "title": "Problem Statement",
        "paragraphs": [
            "A delivery team needs to know what work exists, who owns it, when it is due, and whether it is blocked. When this information is spread across channels, a status update becomes a manual reconciliation exercise. Duplicate tasks appear, completed work is not reflected everywhere, and stakeholders receive inconsistent progress information. The absence of a reliable audit trail also makes it difficult to understand who changed an assignment or status.",
            "The backend must therefore provide a single source of truth while protecting project boundaries. A viewer should be able to read a project without altering delivery state. A contributor should update tasks but not change membership. Managers need operational control, and the owner must retain ultimate authority. Concurrent edits must not silently overwrite each other, and invalid data must be rejected before it reaches storage.",
            "SprintForge solves these requirements with explicit roles, normalized tables, transactional writes, version-based concurrency checks, stable error responses, and analytics derived from the same underlying task records. The project focuses on correctness and traceability before adding optional platform complexity.",
        ],
    },
    {
        "title": "Objectives and Scope",
        "paragraphs": [
            "The primary objective was to build an elaborate but understandable backend that demonstrates the full lifecycle of a software project: requirement analysis, low-level design, implementation, verification, packaging, and deployment planning. The project had to be easy to evaluate on a fresh machine, so the runtime avoids third-party application dependencies while retaining clear extension points.",
        ],
        "bullets": [
            "Provide secure user registration, login, token validation, and current-user lookup.",
            "Model projects, memberships, tasks, comments, and audit records with enforced relationships.",
            "Apply role-based authorization and transactional business rules in a dedicated service layer.",
            "Support task search, filtering, pagination, analytics, and optimistic concurrency.",
            "Deliver automated tests, API documentation, container configuration, seed data, and CI.",
            "Document limitations and a credible path from SQLite to a cloud-scale relational platform.",
        ],
    },
    {
        "title": "Stakeholders and Personas",
        "paragraphs": [
            "The system was designed around four operational personas. The project owner creates the workspace and retains authority over project settings. A manager coordinates people and delivery priorities. A contributor performs planned work and updates tasks. A viewer follows progress and can participate through comments without changing the delivery plan. A fifth stakeholder, the platform operator, is responsible for deployment, secrets, backups, and monitoring.",
            "These personas are represented through project memberships rather than a global account role. The same user can own one project, contribute to another, and view a third. This local authorization model is more flexible than assigning one permanent role to an account and ensures that permissions are evaluated in the context of the resource being accessed.",
        ],
        "table": ("Table 1.1 Stakeholder responsibilities", ["Persona", "Primary goals", "Key permissions"], [
            ["Owner", "Establish and govern a project", "Project settings, membership, all task operations"],
            ["Manager", "Coordinate team delivery", "Membership and task operations"],
            ["Contributor", "Execute assigned work", "Create and update tasks, comment"],
            ["Viewer", "Observe progress", "Read project data and comment"],
            ["Operator", "Keep the service reliable", "Configuration, backups, deployment and monitoring"],
        ]),
    },
    {
        "title": "Functional Requirements",
        "paragraphs": [
            "Functional requirements describe behavior visible to clients. The authentication domain must create accounts, reject duplicate email addresses, verify credentials, and issue expiring access tokens. The project domain must create projects, list only projects visible to the caller, expose current members, update project metadata, and archive completed initiatives.",
            "The task domain must support creation, assignment, priority, due dates, status, description changes, filtering, search, and comments. Updates must include the last known version so concurrent changes are detected. The analytics endpoint must calculate total tasks, completion percentage, overdue work, and grouped counts by status and priority. Each important write must create an audit record in the same transaction as the business change.",
        ],
        "table": ("Table 1.2 Functional requirement traceability", ["ID", "Requirement", "Implementation"], [
            ["FR-01", "Register and authenticate users", "Auth service and signed bearer tokens"],
            ["FR-02", "Manage project membership", "Membership table and role checks"],
            ["FR-03", "Plan and update tasks", "Task service with version checks"],
            ["FR-04", "Discuss work", "Task comments with authorship"],
            ["FR-05", "Find work efficiently", "Search, filters and pagination"],
            ["FR-06", "Summarize delivery", "Project analytics queries"],
        ]),
    },
    {
        "title": "Non Functional Requirements",
        "paragraphs": [
            "Security, consistency, maintainability, portability, and observability were treated as non-functional requirements. Passwords must never be stored in plaintext. Tokens must be verifiable without a database write, expire predictably, and fail closed when altered. SQL must use bound parameters. Authorization must be centralized so an endpoint cannot accidentally bypass project membership rules.",
            "Consistency requirements include foreign-key enforcement, check constraints, uniqueness, transactions, and conflict detection. Maintainability requires a layered package with small modules and explicit responsibilities. Portability requires Python 3.11 or later with no runtime package installation. Operational readiness requires a health endpoint, environment-based configuration, Docker support, predictable logs, and documentation for backup and cloud migration.",
        ],
        "bullets": [
            "NFR-01 Security: salted password hashes, signed expiring tokens, bound SQL, and least privilege.",
            "NFR-02 Reliability: atomic writes, referential integrity, and recoverable persistent storage.",
            "NFR-03 Performance: indexed common paths and paginated collections.",
            "NFR-04 Maintainability: layered design, automated tests, and documented contracts.",
            "NFR-05 Portability: dependency-free runtime and container packaging.",
        ],
    },
    {
        "title": "Use Cases",
        "paragraphs": [
            "A typical workflow begins when a user registers and receives an access token. The user creates a project and becomes its owner automatically. The owner adds an existing account as a contributor. The contributor creates tasks, assigns work to a project member, and moves a task from backlog to in progress. A reviewer adds a comment, and the contributor completes the task. The owner then reads analytics to assess completion and overdue risk.",
            "Alternative flows are equally important. A duplicate email or slug returns a conflict. An expired or modified token returns an authentication error. A viewer attempting to create a task receives a forbidden response. An assignee outside the project is rejected. A client that updates a stale version receives HTTP 409 and must reload the resource before applying a new change.",
        ],
        "figure": ("request_flow", "Figure 1.1 End to end request processing flow", 6.0),
    },
    {
        "title": "Architecture Overview",
        "paragraphs": [
            "SprintForge uses a layered monolith. This architecture keeps deployment simple while enforcing separation between transport, application rules, and persistence. The HTTP server handles network concerns and delegates every operation to the router. The router performs path matching, token verification, JSON parsing, and error normalization. It does not implement project policy.",
            "The service layer owns business behavior. It validates domain fields, checks membership roles, opens transaction boundaries, detects stale versions, and records audits. Repositories contain SQL and map result rows. SQLite supplies ACID transactions, indexes, and constraints. Because repositories isolate database access, a future PostgreSQL implementation can preserve service and route contracts.",
        ],
        "figure": ("architecture", "Figure 1.2 SprintForge layered backend architecture", 6.0),
    },
    {
        "title": "Layered Component Design",
        "paragraphs": [
            "The configuration component reads environment variables into an immutable settings object. The database component creates configured connections, enables foreign keys and busy timeouts, initializes migrations, and provides read or transactional context managers. The security component hashes passwords and signs or verifies bearer tokens. Validation helpers normalize input and raise structured domain errors.",
            "Repositories are deliberately free of authorization logic. They perform defined persistence operations and return dictionaries suitable for the service layer. Services orchestrate repositories and maintain invariants. The router converts domain errors into HTTP responses, while the server writes headers and bytes. This direction of dependency makes the business behavior testable without opening a network port.",
        ],
        "table": ("Table 1.3 Component responsibilities", ["Component", "Responsibility", "Depends on"], [
            ["Server", "HTTP protocol adapter", "Router"],
            ["Router", "Routing, identity, error envelope", "Service and security"],
            ["Service", "Business rules and transactions", "Repositories and validation"],
            ["Repository", "Parameterized SQL and row mapping", "SQLite connection"],
            ["Database", "Connections, migration, transaction context", "sqlite3"],
            ["Security", "Password and token primitives", "hashlib, hmac, secrets"],
        ]),
    },
    {
        "title": "Request Lifecycle",
        "paragraphs": [
            "A protected request enters the HTTP adapter with a method, target, headers, and optional body. The router matches a route and verifies the Authorization header. Token verification recomputes the HMAC signature, compares it in constant time, checks expiry, and extracts the subject. The current account is loaded before business processing continues.",
            "Input is decoded as UTF-8 JSON and must be an object. Field validators enforce type, length, enumeration, date, email, and slug rules. The service loads the target resource, checks membership and role, starts a transaction for writes, executes the business change, and inserts an audit record. The router returns a stable data or error envelope, and the HTTP adapter adds content, cache, and security headers.",
        ],
        "figure": ("request_flow", "Figure 1.3 Detailed lifecycle of an authenticated write request", 6.0),
    },
    {
        "title": "Domain Model",
        "paragraphs": [
            "The core aggregate is Project. A project has one owning user and multiple memberships. Membership connects a user to a project with a role, allowing the same account to have different authority in different projects. Tasks belong to one project and retain reporter, optional assignee, priority, status, due date, and version. Comments belong to tasks and retain their author.",
            "Audit records are append-only evidence of important actions. They reference an actor when available, a resource type and identity, an action name, serialized metadata, and a timestamp. The model avoids duplicating user names or project fields inside dependent rows; joins provide current descriptive data while keys preserve stable identity.",
        ],
        "figure": ("er", "Figure 1.4 SprintForge domain entities and relationships", 6.0),
    },
    {
        "title": "Class Design",
        "paragraphs": [
            "The implementation favors cohesive classes over a large framework object graph. Settings is an immutable data class. Database owns connection creation and context managers. Router stores route definitions and dispatches typed Request objects to handlers that return Response objects. SprintForgeService presents the complete application use-case surface. Repository classes group related SQL operations as stateless methods.",
            "Domain errors form a small hierarchy containing status, machine code, human message, and optional details. This prevents lower layers from formatting HTTP responses while still allowing the router to preserve semantic error information. The request and response data classes make routing tests direct and readable because they do not require a running server.",
        ],
        "table": ("Table 1.4 Main classes and collaborations", ["Class", "Key methods", "Collaborators"], [
            ["Settings", "from_env", "Operating system environment"],
            ["Database", "initialize, connection, transaction", "SQLite"],
            ["Router", "add, dispatch, endpoint handlers", "Service and security"],
            ["SprintForgeService", "register, project and task use cases", "Repositories"],
            ["Repositories", "create, find, list, aggregate", "Database connection"],
            ["HTTPServer", "serve_forever and request handling", "Router"],
        ]),
    },
    {
        "title": "Database Schema Overview",
        "paragraphs": [
            "The schema contains six tables: users, projects, project_members, tasks, comments, and audit_logs. Text identifiers contain a resource prefix and random suffix, which makes logs easier to read and avoids exposing sequential business counts. Timestamps are stored in normalized UTC ISO 8601 form. Enumerations are protected with CHECK constraints, and email and project slug values are unique without case sensitivity.",
            "Foreign keys preserve valid ownership and authorship. Deleting a project cascades memberships, tasks, and comments, while user references that represent historical ownership use restrictive or nullifying behavior. Public APIs archive projects rather than deleting them, so destructive cascades remain a controlled administrative capability rather than a normal user action.",
        ],
        "figure": ("er", "Figure 1.5 Relational schema and foreign key structure", 6.0),
    },
    {
        "title": "Users and Membership Schema",
        "paragraphs": [
            "The users table stores stable identity, display name, normalized email, password hash, and creation time. The raw password never reaches persistent storage. A unique case-insensitive index on email prevents duplicate accounts with different capitalization. The project_members table uses a composite primary key of project and user, so a user can hold only one current role in a project.",
            "Membership roles are constrained to owner, manager, contributor, or viewer. Project creation inserts the owner membership inside the same transaction as the project row. Membership updates use an upsert, enabling a manager to promote or reduce access without creating duplicate records. Authorization always reads the current membership, so permission changes take effect immediately.",
        ],
        "table": ("Table 1.5 Membership role permissions", ["Capability", "Owner", "Manager", "Contributor", "Viewer"], [
            ["Read project and tasks", "Yes", "Yes", "Yes", "Yes"],
            ["Create and update tasks", "Yes", "Yes", "Yes", "No"],
            ["Add comments", "Yes", "Yes", "Yes", "Yes"],
            ["Manage membership", "Yes", "Yes", "No", "No"],
            ["Archive project", "Yes", "Yes", "No", "No"],
        ]),
    },
    {
        "title": "Projects and Tasks Schema",
        "paragraphs": [
            "Projects contain a unique slug for URL-friendly identification, descriptive fields, an owner, an archived flag, and a version. Tasks reference their project, reporter, and optional assignee. Their status and priority values are constrained to known enumerations. Due dates are optional because early backlog items may not have a committed schedule.",
            "Both projects and tasks carry version, created_at, and updated_at fields. The version begins at one and increments on each update. Clients include the version they last read. SQL updates contain the version in the WHERE clause and therefore affect exactly one row only when the client is current. This converts a subtle overwrite risk into an explicit conflict response.",
        ],
        "bullets": [
            "Task statuses: backlog, in_progress, blocked, and done.",
            "Task priorities: low, medium, high, and critical.",
            "Assignees must already be members of the task's project.",
            "Reporters and authors remain linked for accountability.",
            "Project archival preserves history while hiding inactive work by default.",
        ],
    },
    {
        "title": "Comments Audit and Integrity",
        "paragraphs": [
            "Comments provide a chronological discussion attached to a task. The design stores body, author, task, and creation time. Edits and deletion are intentionally absent from the first release, reducing ambiguity in the delivery record. A viewer can comment because discussion does not change the planned state of work, but the caller must still be a current project member.",
            "Audit records complement comments by capturing system actions such as registration, project creation, membership updates, task creation, task updates, and comment creation. The audit insert happens in the same transaction as the main change. If either statement fails, both are rolled back, which prevents history from claiming that an action occurred when the domain record was not committed.",
            "Database constraints add a final integrity layer. The application validates requests for helpful messages, but constraints remain authoritative when a programming error or competing process writes invalid data. This defense-in-depth approach protects the model beyond individual endpoint code paths.",
        ],
    },
    {
        "title": "Indexing and Query Strategy",
        "paragraphs": [
            "Indexes were selected from actual access paths rather than added to every column. Membership lookup by user supports the project list. Project and status support task boards. Assignee supports personal work views. Due date supports risk queries. Task and creation time support chronological comments, while resource identity and time support audit investigation.",
            "Task listing builds a parameterized WHERE clause from optional status, assignee, and text-search inputs. Results are ordered by business priority, due date, and creation time, then limited and offset for pagination. A separate count query returns collection metadata. Parameter binding prevents values from becoming executable SQL and makes filters safe even when text contains quote characters.",
        ],
        "table": ("Table 1.6 Database indexes", ["Index", "Columns", "Supported query"], [
            ["idx_members_user", "project_members.user_id", "List projects for a user"],
            ["idx_tasks_project_status", "project_id, status", "Project task board"],
            ["idx_tasks_assignee", "assignee_id", "Assigned work"],
            ["idx_tasks_due_date", "due_date", "Overdue and upcoming work"],
            ["idx_comments_task_created", "task_id, created_at", "Task discussion timeline"],
            ["idx_audit_resource", "resource_type, resource_id, created_at", "Resource audit trail"],
        ]),
    },
    {
        "title": "Security Architecture",
        "paragraphs": [
            "Security is implemented across layers. Password validation and hashing protect credentials. Signed tokens protect identity claims. Router authentication rejects missing, malformed, modified, or expired tokens. Services verify current project membership and role for every protected use case. Repositories use bound SQL, and the database enforces relationships and enumerations.",
            "The HTTP adapter limits request body size, marks responses as no-store, and sends a content-type protection header. Internal exceptions are converted to a generic server error rather than returned to clients. The container runs as a non-root user. Production guidance requires TLS, a strong injected signing secret, restricted CORS, centralized logs, regular backups, and an external rate limiter.",
        ],
        "figure": ("architecture", "Figure 1.6 Security controls across application layers", 6.0),
    },
    {
        "title": "Authentication Design",
        "paragraphs": [
            "Registration normalizes email, validates password quality, generates a random user identifier, and hashes the password with PBKDF2-HMAC-SHA256. Each hash uses a 16-byte random salt and 210,000 iterations. The stored value includes algorithm, iteration count, salt, and digest so future verification is deterministic and the iteration count can evolve.",
            "Login performs the same email normalization and verifies the password using constant-time comparison. A successful login creates a compact token containing subject, email, issue time, and expiry. The token header and payload are encoded with URL-safe Base64 and signed with HMAC-SHA256. Verification recomputes the signature and rejects expired tokens before any protected operation proceeds.",
            "The current implementation intentionally avoids refresh tokens, password reset, and revocation to keep the educational scope focused. Production evolution would add email verification, one-time reset tokens, key identifiers, rotation, and a revocation or short-lived-session strategy.",
        ],
    },
    {
        "title": "Authorization Matrix",
        "paragraphs": [
            "Authorization is resource-local. A token identifies the account but does not embed project roles, because embedded roles can become stale after a membership change. Services load current membership each time. Read operations require any membership. Task writes require owner, manager, or contributor. Project and membership administration require owner or manager.",
            "The owner role is inserted automatically and cannot be changed through the member endpoint. An assignee must both exist and belong to the same project. These rules prevent accidental cross-project data exposure and assignment. Tests verify that a viewer cannot create tasks and that valid members can complete the full workflow.",
        ],
        "table": ("Table 1.7 Endpoint authorization summary", ["Operation", "Minimum membership", "Additional rule"], [
            ["Read project or tasks", "Viewer", "Must be a project member"],
            ["Add comment", "Viewer", "Task must belong to the project"],
            ["Create or update task", "Contributor", "Assignee must be a member"],
            ["Manage members", "Manager", "Owner role cannot be overwritten"],
            ["Update or archive project", "Manager", "Correct resource version required"],
        ]),
    },
    {
        "title": "API Design Principles",
        "paragraphs": [
            "The API uses resource-oriented paths, standard HTTP methods, and JSON representations. Collection paths create and list resources, while identity paths read or update one resource. Version one is included in the path so future incompatible contracts can coexist. Success responses wrap data under a data key. Failures wrap code, message, and optional details under an error key.",
            "HTTP status codes communicate semantics: 200 for reads and updates, 201 for creation, 401 for authentication failure, 403 for authorization failure, 404 for missing resources, 409 for uniqueness or concurrency conflicts, 413 for excessive bodies, 422 for validation errors, and 500 for unexpected failures. The stable envelope makes client behavior predictable across endpoints.",
            "Collection endpoints expose page and page_size, with a maximum page size of 100. Optional query parameters narrow task results. The OpenAPI document records schemas, security, paths, parameters, and representative responses, allowing client generation or interactive documentation to be added later.",
        ],
    },
    {
        "title": "Endpoint Catalog",
        "paragraphs": [
            "The endpoint set is intentionally compact and aligned with the project use cases. Authentication routes are public. All other application routes require a bearer token. Project identifiers and task identifiers are opaque strings generated by the service.",
        ],
        "table": ("Table 1.8 SprintForge endpoint catalog", ["Method", "Path", "Purpose"], [
            ["GET", "/health", "Readiness and version"],
            ["POST", "/api/v1/auth/register", "Create account and session"],
            ["POST", "/api/v1/auth/login", "Authenticate account"],
            ["GET", "/api/v1/me", "Current user profile"],
            ["GET POST", "/api/v1/projects", "List or create projects"],
            ["GET PATCH", "/api/v1/projects/{id}", "Read or update project"],
            ["POST", "/api/v1/projects/{id}/members", "Upsert membership"],
            ["GET POST", "/api/v1/projects/{id}/tasks", "List or create tasks"],
            ["GET PATCH", "/api/v1/tasks/{id}", "Read or update task"],
            ["POST", "/api/v1/tasks/{id}/comments", "Add discussion comment"],
            ["GET", "/api/v1/projects/{id}/analytics", "Delivery summary"],
        ]),
    },
    {
        "title": "Validation and Error Handling",
        "paragraphs": [
            "Validation is centralized in small functions that enforce string length, email form, password composition, slug format, date format, enumerations, and pagination bounds. Service methods validate fields before opening a write transaction when possible, reducing lock time. Cross-record rules such as membership and assignment are checked inside the transaction so their result is consistent with the write.",
            "Domain exceptions carry an HTTP status, a machine-readable code, a user-facing message, and optional details. The router catches these exceptions and produces one error shape. Unexpected exceptions produce a generic internal_error message without stack traces or database content. This separation improves security and lets tests assert behavior without depending on implementation-specific exception text.",
        ],
        "table": ("Table 1.9 Error contract", ["Status", "Code", "Typical cause"], [
            ["401", "unauthorized", "Missing, altered or expired token"],
            ["403", "forbidden", "Membership role does not permit action"],
            ["404", "not_found", "Project, task, user or assignee missing"],
            ["409", "conflict", "Duplicate identity or stale version"],
            ["422", "validation_error", "Malformed or out-of-range input"],
            ["500", "internal_error", "Unexpected implementation failure"],
        ]),
    },
    {
        "title": "Feature Development Task Workflow",
        "paragraphs": [
            "Task management was selected as the key feature because it crosses every layer. The request begins at POST /api/v1/projects/{id}/tasks with a bearer token and JSON payload. The router establishes actor identity. The service validates title, description, status, priority, assignee, and due date, then confirms the project exists and the actor has a write-capable membership.",
            "If an assignee is present, the service verifies that the account exists and belongs to the project. The transaction inserts the task and an audit record. The repository immediately reloads the new task with reporter and assignee display names. The router wraps this representation in a 201 response. Any failure rolls back both task and audit insert.",
            "Update follows the same flow but adds optimistic concurrency. Search uses dynamic bound clauses and business ordering. Analytics aggregates the exact task rows, so delivery metrics cannot drift from the work board.",
        ],
        "figure": ("request_flow", "Figure 1.7 Task creation request flow", 6.0),
    },
    {
        "title": "Optimistic Concurrency",
        "paragraphs": [
            "Two clients can read the same task and independently submit changes. Without concurrency control, the later request silently overwrites the earlier one. SprintForge adds a version integer to projects and tasks. Every response includes the current version, and every update request must send the version it observed.",
            "The SQL update includes both identity and version in its predicate. A successful update increments the version. If another request has already changed the record, the predicate matches zero rows and the service returns HTTP 409. The client can then reload, compare changes, and intentionally retry. This approach avoids long-lived locks while preventing lost updates.",
            "The automated suite creates a project, applies one update at version one, then attempts another update using the stale version. The second operation is rejected, demonstrating that concurrency protection is enforced at the database write rather than only in memory.",
        ],
    },
    {
        "title": "Search Filtering and Pagination",
        "paragraphs": [
            "Project task lists can be filtered by status or assignee and searched by title or description. Each optional condition adds a bound clause and parameter. The repository never concatenates user values into executable SQL. Results are ordered first by criticality, then due date, and finally recency, which surfaces important and time-sensitive work before routine backlog items.",
            "Pagination uses page and page_size. The router bounds page size at 100, the service converts a page into an offset, and the repository returns both result items and total count. This allows clients to render navigation without loading the entire project. The same pattern is used for project lists, and archived projects are excluded unless explicitly requested.",
            "The current text search uses SQL LIKE because the target scale is modest and portability is a priority. Future growth could introduce SQLite FTS5 or PostgreSQL full-text search behind the repository interface without changing endpoint behavior.",
        ],
    },
    {
        "title": "Analytics",
        "paragraphs": [
            "The analytics endpoint turns task records into a delivery snapshot. It counts total tasks, groups by status and priority, counts overdue tasks whose due date is before the current date and status is not done, and calculates completion percentage. Empty categories are returned as zero so client charts can rely on stable keys.",
            "Analytics are computed on demand rather than stored. This avoids synchronization problems between task updates and summary rows. For the intended team scale, indexed aggregate queries are inexpensive. At higher volume the same contract could be served by cached projections or event-driven read models.",
        ],
        "table": ("Table 1.10 Analytics response fields", ["Field", "Meaning", "Calculation"], [
            ["total_tasks", "All project tasks", "COUNT by project"],
            ["completion_percent", "Share of completed work", "done divided by total"],
            ["overdue_tasks", "Late incomplete work", "due date before today and not done"],
            ["tasks_by_status", "Workflow distribution", "GROUP BY status"],
            ["tasks_by_priority", "Urgency distribution", "GROUP BY priority"],
        ]),
    },
    {
        "title": "Testing Strategy",
        "paragraphs": [
            "The test strategy follows a pyramid. Security unit tests cover password hashing, correct and incorrect verification, token round trips, expiration, and tamper rejection. Service tests exercise complete workflows with temporary databases, including role changes, task updates, comments, analytics, viewer restrictions, and stale version conflicts.",
            "Router tests validate public health, registration, authenticated project creation, project listing, missing-token handling, and invalid JSON without a live socket. A final smoke test starts the real HTTP server on an ephemeral local port and performs a network request to /health. Together these levels test algorithms, business rules, contracts, persistence, and transport integration.",
        ],
        "figure": ("testing", "Figure 1.8 Automated testing pyramid", 5.8),
    },
    {
        "title": "Test Cases and Results",
        "paragraphs": [
            "The suite was executed with the bundled Python runtime after source compilation. All ten tests passed. Temporary databases ensured isolation, and the HTTP smoke test used an operating-system-assigned port. No test depended on external network services or retained data between runs.",
        ],
        "table": ("Table 1.11 Automated test results", ["Area", "Representative assertion", "Result"], [
            ["Password security", "Correct password verifies and wrong password fails", "Pass"],
            ["Token security", "Valid token decodes; expired and tampered tokens fail", "Pass"],
            ["Workflow", "Project, membership, task, comment and analytics", "Pass"],
            ["Authorization", "Viewer cannot create a task", "Pass"],
            ["Concurrency", "Stale project version returns conflict", "Pass"],
            ["Routing", "Health, registration, project creation and listing", "Pass"],
            ["Validation", "Malformed JSON returns validation error", "Pass"],
            ["HTTP integration", "Live server returns healthy response", "Pass"],
        ]),
        "bullets": [
            "Execution summary: 10 tests run, 10 passed, 0 failed, 0 skipped.",
            "Measured suite duration: approximately 2.9 seconds in the verification environment.",
            "Source and tests also passed Python bytecode compilation before execution.",
        ],
    },
    {
        "title": "Performance Evaluation",
        "paragraphs": [
            "A repeatable benchmark utility created a temporary database, registered a user, created one project, inserted 100 tasks, and executed 200 task searches returning the first 20 results. Timing used a high-resolution monotonic clock around the service call. The benchmark measures application and SQLite query behavior on a local development environment; it is not a substitute for production load testing.",
            "The mean latency was 13.580 milliseconds, the median was 13.326 milliseconds, and the 95th percentile was 17.502 milliseconds. The minimum was 8.178 milliseconds and the maximum was 40.819 milliseconds. The p95 result indicates consistent local behavior for the intended low-volume team workload.",
            "The project-status and ordering indexes reduce the number of rows SQLite must inspect. Pagination limits row materialization, and validation outside write transactions reduces lock duration. A production evaluation would add concurrent clients, larger datasets, disk variation, container limits, and end-to-end HTTPS timing.",
        ],
        "table": ("Table 1.12 Local benchmark results", ["Metric", "Result", "Interpretation"], [
            ["Iterations", "200", "Repeated task search operations"],
            ["Dataset", "100 tasks", "Single populated project"],
            ["Mean", "13.580 ms", "Average service latency"],
            ["Median", "13.326 ms", "Typical service latency"],
            ["95th percentile", "17.502 ms", "95 percent completed within this time"],
            ["Range", "8.178 to 40.819 ms", "Observed minimum and maximum"],
        ]),
    },
    {
        "title": "Local and Docker Deployment",
        "paragraphs": [
            "Local execution requires Python 3.11 or newer and PYTHONPATH set to the src directory. The seed script initializes the schema and creates demonstration records. The main module initializes migrations, builds the router and service graph, and starts the threaded HTTP server. Configuration is supplied through environment variables or command-line host, port, and database options.",
            "The Dockerfile uses a Python slim base, copies the repository into /app, runs as a dedicated non-root user, persists data under /app/data, exposes port 8080, and defines an HTTP health check. Docker Compose injects a signing secret, maps the API port, and mounts a named volume. This package gives evaluators a consistent runtime while keeping source execution straightforward.",
        ],
        "bullets": [
            "Build and run: docker compose up --build.",
            "Health: GET http://127.0.0.1:8080/health.",
            "Persistent state: named volume mounted at /app/data.",
            "Production requirement: replace the default signing secret and terminate TLS upstream.",
        ],
    },
    {
        "title": "AWS Reference Deployment",
        "paragraphs": [
            "A low-volume cloud deployment can run the container on one EC2 instance in a private subnet behind an Application Load Balancer. The load balancer terminates TLS, performs health checks, and routes requests through a security group that exposes only the application port from the load balancer. Backups can be copied to S3 and operational logs sent to CloudWatch.",
            "For horizontal scale, the same image can run on ECS Fargate across multiple availability zones. Persistence should move from local SQLite to Amazon RDS for PostgreSQL because multiple replicas cannot safely share one local database file. Secrets Manager stores the signing secret, IAM grants least-privilege access, and CloudWatch alarms cover error rate, latency, CPU, memory, and database health.",
        ],
        "figure": ("deployment", "Figure 1.9 AWS reference deployment for SprintForge", 6.0),
    },
    {
        "title": "Observability and Operations",
        "paragraphs": [
            "The current server emits one access-log line per HTTP request and exposes a health endpoint. Audit records provide business-level traceability that infrastructure logs cannot replace. Configuration is explicit and environment-based, which supports repeatable environments without modifying source files.",
            "A production extension should emit structured JSON logs with request identifiers, actor identifiers where appropriate, route templates, status codes, and elapsed time. Metrics should include request volume, error rate, latency percentiles, authentication failure, database lock waits, task creation, and overdue counts. Alerts should be actionable and tied to documented response procedures.",
            "Operational runbooks should cover backup, restore, secret rotation, schema migration, incident triage, and rollback. SQLite backup can use a consistent database copy or online backup API. PostgreSQL deployment should use managed snapshots and tested point-in-time recovery.",
        ],
    },
    {
        "title": "Continuous Integration and Delivery",
        "paragraphs": [
            "The repository includes a GitHub Actions workflow triggered by pushes to main and pull requests. The job runs against Python 3.11 and 3.12, compiles source and tests, and executes the full unittest suite. Read-only repository permissions follow least privilege. A failure in compilation or any test blocks the workflow.",
            "A mature delivery pipeline would add static analysis, dependency and container scanning, image publication, deployment to a staging environment, database migration checks, and a controlled promotion to production. The existing pipeline establishes the essential invariant that every published change can be compiled and its core behavior verified automatically.",
        ],
        "figure": ("ci", "Figure 1.10 Continuous integration quality gates", 6.0),
    },
    {
        "title": "Technology Selection",
        "paragraphs": [
            "Python 3.11 was selected for readable standard-library support, strong testability, and broad availability. ThreadingHTTPServer supplies a transparent HTTP adapter suitable for the project scale. SQLite provides ACID transactions, foreign keys, indexes, and a zero-administration database file. PBKDF2, HMAC, SHA-256, secure randomness, JSON, URL parsing, and unittest are all supplied by the standard library.",
            "The absence of external runtime libraries is a deliberate portability decision, not a claim that frameworks are unnecessary. FastAPI or Django could add automatic schema binding, middleware, ecosystem integrations, and asynchronous processing. PostgreSQL could add richer concurrency and scale. The layered design allows those technologies to replace adapters while preserving domain rules and API behavior.",
        ],
        "table": ("Table 1.13 Technology rationale", ["Technology", "Role", "Reason selected"], [
            ["Python 3.11", "Application runtime", "Readable and widely available"],
            ["SQLite", "Relational persistence", "ACID and zero administration"],
            ["PBKDF2 HMAC SHA256", "Credential protection", "Salted adaptive hashing in standard library"],
            ["ThreadingHTTPServer", "HTTP transport", "Transparent dependency-free adapter"],
            ["unittest", "Automated verification", "Bundled and deterministic"],
            ["Docker", "Runtime packaging", "Consistent deployment environment"],
            ["GitHub Actions", "Continuous integration", "Repository-native automation"],
        ]),
    },
    {
        "title": "Limitations",
        "paragraphs": [
            "The project is deliberately scoped for education and low-volume teams. SQLite limits horizontal write scaling, and the threaded standard-library server lacks the tuning and middleware ecosystem of a production application server. Search uses LIKE rather than a dedicated text index. Offset pagination becomes less efficient at very large offsets.",
            "Authentication lacks email verification, password reset, multi-factor authentication, refresh tokens, and revocation. Tokens use one symmetric signing secret, so compromise requires immediate rotation and invalidates the ability to distinguish keys. CORS is permissive for development. There is no external rate limiter, distributed cache, background queue, or file attachment support.",
            "Operational limitations include plain access logs, no metrics exporter, no migration version table, and no administration interface. These limitations are stated so the project can be evaluated honestly and extended intentionally rather than mistaken for hidden production readiness.",
        ],
    },
    {
        "title": "Future Enhancements",
        "paragraphs": [
            "The first enhancement path is production hardening: PostgreSQL repositories, a versioned migration tool, restricted CORS, TLS, key rotation, refresh or short-lived sessions, rate limiting, structured logs, and metrics. A reverse proxy or managed load balancer would enforce network policy, while Secrets Manager or an equivalent vault would protect credentials.",
            "Product enhancements include invitations, password reset, labels, subtasks, task dependencies, attachments, webhooks, notifications, saved filters, kanban ordering, sprint planning, and richer analytics. Cursor pagination and full-text search would improve large datasets. Background workers could deliver notifications and scheduled summaries.",
            "Architecture can evolve incrementally. The API contract and services can remain stable while repositories move to PostgreSQL. Domain events can be emitted after successful commits, allowing analytics and notification consumers to grow independently. This staged path avoids premature complexity while retaining a credible route to scale.",
        ],
        "bullets": [
            "Phase 1: security hardening and operational telemetry.",
            "Phase 2: PostgreSQL, migrations, cursor pagination, and full-text search.",
            "Phase 3: invitations, notifications, webhooks, and task dependencies.",
            "Phase 4: event-driven analytics and horizontally scaled deployment.",
        ],
    },
    {
        "title": "Conclusion",
        "paragraphs": [
            "SprintForge demonstrates that an elaborate backend can remain understandable when responsibilities are separated clearly. The project combines secure credential handling, signed sessions, resource-local roles, normalized relational data, transactions, optimistic concurrency, auditability, filtering, pagination, analytics, automated tests, documentation, containerization, and continuous integration.",
            "The implementation met its defined objectives. All ten automated tests passed, including a live HTTP check. The repeatable local benchmark produced a 13.580 millisecond mean and 17.502 millisecond 95th percentile for task search over 100 records. These figures support the intended low-volume use case without overstating production-scale capacity.",
            "The most important learning is that backend quality comes from aligned layers rather than a single technology. Validation, authorization, database constraints, transactions, tests, and operational documentation reinforce each other. The documented limitations and migration path make future improvement concrete: adopt managed relational storage, stronger identity lifecycle controls, observability, and scalable deployment while preserving the domain model and API contract.",
        ],
    },
    {
        "title": "References",
        "paragraphs": [
            "The following primary documentation was consulted for implementation concepts and report preparation. Access date for online sources: 26 November 2026.",
        ],
        "bullets": [
            "Python Software Foundation. Python 3 Documentation: sqlite3, http.server, hashlib, hmac, secrets, json, unittest, and urllib.parse.",
            "SQLite Consortium. SQLite Documentation: foreign keys, WAL mode, transactions, query planning, and CREATE INDEX.",
            "Internet Engineering Task Force. RFC 7519 JSON Web Token and RFC 2104 HMAC: Keyed-Hashing for Message Authentication.",
            "OpenAPI Initiative. OpenAPI Specification version 3.0.3.",
            "Docker Inc. Dockerfile and Compose documentation.",
            "GitHub. GitHub Actions workflow syntax documentation.",
            "Amazon Web Services. Elastic Load Balancing, ECS Fargate, RDS, CloudWatch, IAM, and Secrets Manager documentation.",
        ],
    },
]


def add_compact_toc(doc: Document):
    title = doc.add_paragraph(style="Heading 1")
    title.paragraph_format.page_break_before = True
    title.add_run("Table of Contents")
    entries = [("List of Tables", 6), ("List of Figures", 7)] + [
        (section["title"], 8 + index) for index, section in enumerate(SECTIONS)
    ]
    left = entries[: (len(entries) + 1) // 2]
    right = entries[(len(entries) + 1) // 2 :]
    rows = []
    for index in range(max(len(left), len(right))):
        row = []
        for group in (left, right):
            if index < len(group):
                row.extend([group[index][0], str(group[index][1])])
            else:
                row.extend(["", ""])
        rows.append(row)
    table = doc.add_table(rows=0, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [2.35, 0.35, 2.35, 0.35]
    for values in rows:
        cells = table.add_row().cells
        for col, value in enumerate(values):
            cells[col].text = value
            cells[col].width = Inches(widths[col])
            for paragraph in cells[col].paragraphs:
                paragraph.paragraph_format.line_spacing = 1
                paragraph.paragraph_format.space_after = Pt(1)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT if col in (1, 3) else WD_ALIGN_PARAGRAPH.LEFT
                for run in paragraph.runs:
                    set_run_font(run, 9.5, bold=(value in {"List of Tables", "List of Figures"}))


def add_list_page(doc: Document, title_text: str, entries: list[tuple[str, int]]):
    title = doc.add_paragraph(style="Heading 1")
    title.add_run(title_text)
    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    headers = ["No.", "Title", "Page"]
    for index, header in enumerate(headers):
        table.rows[0].cells[index].text = header
        shade_cell(table.rows[0].cells[index], "1F4E79")
        for run in table.rows[0].cells[index].paragraphs[0].runs:
            set_run_font(run, 11, True, RGBColor(255, 255, 255))
    for number, (text, page) in enumerate(entries, start=1):
        cells = table.add_row().cells
        cells[0].text = str(number); cells[1].text = text; cells[2].text = str(page)
        for index, cell in enumerate(cells):
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.line_spacing = 1
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if index in (0, 2) else WD_ALIGN_PARAGRAPH.LEFT
                for run in paragraph.runs:
                    set_run_font(run, 10.5)


def build_report():
    if not REFERENCE.exists():
        raise FileNotFoundError(REFERENCE)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    diagrams = save_diagrams()
    woolf_logo = DIAGRAM_DIR / "woolf-logo.jpg"
    with zipfile.ZipFile(REFERENCE) as package:
        woolf_logo.write_bytes(package.read("word/media/image2.jpg"))
    shutil.copy2(REFERENCE, OUTPUT)
    doc = Document(OUTPUT)
    configure_document(doc)

    logo_paragraph = doc.paragraphs[0].insert_paragraph_before()
    logo_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    logo_paragraph.paragraph_format.space_after = Pt(8)
    logo_paragraph.add_run().add_picture(str(woolf_logo), width=Inches(2.15))

    replace_paragraph(doc.paragraphs[1], "Applied Software Project Report", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph(doc.paragraphs[4], "SprintForge Project Management Backend", size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph(doc.paragraphs[6], "[Enter Full Name of the Student]", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph(doc.paragraphs[9], "A Master's Project Report submitted to Scaler Neovarsity - Woolf in partial fulfillment of the requirements for the degree of Master of Science in Computer Science", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph(doc.paragraphs[11], "November 2026", size=13, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    replace_paragraph(doc.paragraphs[13], "Scaler Mentee Email ID : [Enter Registered Scaler Email ID]", size=12, bold=False)
    replace_paragraph(doc.paragraphs[15], "Date of Submission : 26/11/2026", size=12, bold=False)
    declaration = (
        "I confirm that this project report, submitted to fulfill the requirements for the Master of Science in Computer Science degree, "
        "covers the SprintForge project developed during the project module. The candidate must review this report, verify the implementation, "
        "add personal contributions and citations where applicable, and sign below only when the declaration accurately represents the candidate's own work."
    )
    replace_paragraph(doc.paragraphs[51], declaration, size=12, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    replace_paragraph(doc.paragraphs[64], "[Enter Full Name of the Candidate]", size=12, bold=True)
    replace_paragraph(doc.paragraphs[67], "[Signature of the Candidate]                                           Date: 26 November 2026", size=12, bold=True)
    acknowledgment = (
        "I acknowledge the guidance provided by Scaler instructors and the academic framework supplied by Woolf. I am grateful to the reviewers, "
        "peers, friends, and family members who supported the learning process. Their feedback encouraged a disciplined approach to requirements, "
        "software design, testing, documentation, and reflection."
    )
    replace_paragraph(doc.paragraphs[76], acknowledgment, size=12, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

    replace_paragraph(doc.paragraphs[33], "____________________", size=12, bold=False)
    replace_paragraph(doc.paragraphs[34], "", size=10, bold=False)
    declaration_blanks = [doc.paragraphs[index] for index in list(range(52, 64)) + [65, 66, 68, 69, 70, 71, 72]]
    acknowledgment_anchor = doc.paragraphs[76]
    remove_paragraphs(declaration_blanks)

    first_footer = doc.sections[0].first_page_footer
    replace_paragraph(
        first_footer.paragraphs[0],
        "© The project report of [Enter Full Name of the Student] is approved and acceptable in quality and form for electronic publication.",
        size=11,
        bold=False,
    )

    remove_after_paragraph(doc, acknowledgment_anchor)
    add_compact_toc(doc)
    doc.add_page_break()

    table_entries = [
        ("Stakeholder responsibilities", 12), ("Functional requirement traceability", 13),
        ("Component responsibilities", 17), ("Main classes and collaborations", 20),
        ("Membership role permissions", 22), ("Database indexes", 25),
        ("Endpoint authorization summary", 28), ("SprintForge endpoint catalog", 30),
        ("Error contract", 31), ("Analytics response fields", 35),
        ("Automated test results", 37), ("Local benchmark results", 38),
        ("Technology rationale", 43),
    ]
    add_list_page(doc, "List of Tables", table_entries)
    doc.add_page_break()
    figure_entries = [
        ("End to end request processing flow", 15), ("SprintForge layered backend architecture", 16),
        ("Detailed lifecycle of an authenticated write request", 18),
        ("SprintForge domain entities and relationships", 19),
        ("Relational schema and foreign key structure", 21),
        ("Security controls across application layers", 26),
        ("Task creation request flow", 32), ("Automated testing pyramid", 36),
        ("AWS reference deployment for SprintForge", 40),
        ("Continuous integration quality gates", 42),
    ]
    add_list_page(doc, "List of Figures", figure_entries)
    doc.add_page_break()

    table_number = 1
    figure_number = 1
    for index, section in enumerate(SECTIONS):
        heading = doc.add_paragraph(style="Heading 1")
        heading.add_run(section["title"])
        for text in section.get("paragraphs", []):
            add_body_paragraph(doc, text)
        if section.get("bullets"):
            add_bullets(doc, section["bullets"])
        if section.get("table"):
            caption, headers, rows = section["table"]
            add_table(doc, caption, headers, rows)
            table_number += 1
        if section.get("figure"):
            key, caption, width = section["figure"]
            add_figure(doc, diagrams[key], caption, width)
            figure_number += 1
        if index != len(SECTIONS) - 1:
            doc.add_page_break()

    settings = doc.settings._element
    update_fields = settings.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings.append(update_fields)
    update_fields.set(qn("w:val"), "true")
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build_report()
