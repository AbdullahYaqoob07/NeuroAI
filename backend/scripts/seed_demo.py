"""Seed realistic demo data so the admin dashboard has something to show.

Creates course categories, courses with modules and lessons, demo students,
payments, enrollments, lesson progress and contact inquiries spread over the
last six months. Everything is deterministic (fixed random seed) and the script
refuses to run twice, so it never duplicates rows.

Demo students use the reserved ``demo.neuroai.example`` domain.

Usage:
    .venv/bin/python -m scripts.seed_demo
"""

from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.permissions import UserRole
from app.db.session import build_async_engine
from app.models.commerce import Enrollment, LessonProgress, Payment
from app.models.lms import Course, CourseCategory, CourseModule, Lesson
from app.models.solutions import ContactInquiry
from app.models.user import User

DEMO_DOMAIN = "demo.neuroai.example"
MARKER_SLUG = "foundations-of-machine-learning"
DAYS_BACK = 180

rng = random.Random(2026)  # noqa: S311 - deterministic demo data, not security
NOW = datetime.now(UTC)


CATEGORIES = [
    ("machine-learning", "Machine Learning", "Core ML theory and practice."),
    ("generative-ai", "Generative AI", "LLMs, prompting and AI product building."),
    ("data-engineering", "Data Engineering", "Pipelines and data platforms for AI."),
    ("ai-for-business", "AI for Business", "Strategy and adoption for teams and leaders."),
]


@dataclass
class CourseSpec:
    slug: str
    title: str
    category: str
    format: str
    price_cents: int
    status: str
    duration_text: str
    summary: str
    modules: list[tuple[str, list[tuple[str, str]]]] = field(default_factory=list)
    popularity: int = 1


COURSES = [
    CourseSpec(
        MARKER_SLUG,
        "Foundations of Machine Learning",
        "machine-learning",
        "recorded",
        19900,
        "published",
        "6 weeks",
        "Supervised and unsupervised learning from first principles.",
        [
            (
                "Getting started",
                [("video", "Welcome and course map"), ("text", "Setting up Python")],
            ),
            (
                "Supervised learning",
                [
                    ("video", "Linear regression"),
                    ("video", "Logistic regression"),
                    ("text", "Evaluating models"),
                ],
            ),
            (
                "Unsupervised learning",
                [("video", "Clustering"), ("video", "Dimensionality reduction")],
            ),
        ],
        popularity=5,
    ),
    CourseSpec(
        "deep-learning-with-pytorch",
        "Deep Learning with PyTorch",
        "machine-learning",
        "recorded",
        24900,
        "published",
        "8 weeks",
        "Build and train neural networks with PyTorch.",
        [
            ("Tensors and autograd", [("video", "Tensors 101"), ("video", "Autograd explained")]),
            (
                "Neural networks",
                [
                    ("video", "Your first network"),
                    ("video", "Training loops"),
                    ("text", "Regularisation cheatsheet"),
                ],
            ),
            ("Convolutional networks", [("video", "Convolutions"), ("video", "Transfer learning")]),
        ],
        popularity=4,
    ),
    CourseSpec(
        "building-llm-applications",
        "Building LLM Applications",
        "generative-ai",
        "hybrid",
        34900,
        "published",
        "5 weeks + live Q&A",
        "Ship retrieval-augmented and agentic apps on top of LLMs.",
        [
            (
                "LLM fundamentals",
                [("video", "How LLMs work"), ("text", "Tokens and context windows")],
            ),
            ("Retrieval", [("video", "Embeddings"), ("video", "Building a RAG pipeline")]),
            ("Agents", [("video", "Tool use"), ("video", "Evaluating agents")]),
        ],
        popularity=6,
    ),
    CourseSpec(
        "prompt-engineering-for-teams",
        "Prompt Engineering for Teams",
        "generative-ai",
        "live",
        14900,
        "published",
        "4 live sessions",
        "Practical prompting patterns for everyday work.",
        [("Live sessions", [("text", "Session 1 notes"), ("text", "Session 2 notes")])],
        popularity=3,
    ),
    CourseSpec(
        "data-pipelines-for-ai",
        "Data Pipelines for AI",
        "data-engineering",
        "recorded",
        17900,
        "published",
        "4 weeks",
        "Reliable data ingestion and feature pipelines.",
        [
            ("Ingestion", [("video", "Batch vs streaming"), ("text", "Choosing storage")]),
            ("Transformation", [("video", "dbt basics"), ("video", "Feature stores")]),
        ],
        popularity=2,
    ),
    CourseSpec(
        "computer-vision-in-practice",
        "Computer Vision in Practice",
        "machine-learning",
        "recorded",
        22900,
        "draft",
        "6 weeks",
        "Detection, segmentation and deployment of vision models.",
        [("Image basics", [("video", "Pixels and channels"), ("video", "Augmentation")])],
    ),
    CourseSpec(
        "ai-strategy-for-leaders",
        "AI Strategy for Leaders",
        "ai-for-business",
        "recorded",
        9900,
        "archived",
        "2 weeks",
        "Plan, prioritise and govern AI initiatives.",
        [("Strategy", [("video", "Finding AI opportunities"), ("text", "Governance checklist")])],
        popularity=1,
    ),
]

FIRST_NAMES = [
    "Ayesha",
    "Bilal",
    "Chloe",
    "Daniel",
    "Elif",
    "Farhan",
    "Grace",
    "Hamza",
    "Isabel",
    "Jamal",
    "Kiran",
    "Liam",
    "Maryam",
    "Noah",
    "Omar",
    "Priya",
    "Qasim",
    "Rania",
    "Sofia",
    "Tariq",
    "Usman",
    "Valentina",
    "Waleed",
    "Ximena",
    "Yusuf",
    "Zara",
    "Adeel",
    "Bushra",
    "Carlos",
    "Dua",
    "Ethan",
    "Fatima",
    "Gabriel",
    "Hira",
    "Imran",
    "Julia",
    "Khalid",
    "Leila",
    "Mateo",
    "Nadia",
    "Oliver",
    "Parisa",
    "Rehan",
    "Sana",
    "Theo",
    "Uzma",
    "Victor",
    "Wajiha",
]
LAST_NAMES = [
    "Khan",
    "Ahmed",
    "Martin",
    "Silva",
    "Yilmaz",
    "Malik",
    "Chen",
    "Hussain",
    "Garcia",
    "Iqbal",
    "Patel",
    "Brown",
    "Raza",
    "Wilson",
    "Sheikh",
    "Sharma",
    "Ali",
    "Haddad",
    "Rossi",
    "Mirza",
]

INQUIRIES = [
    ("Sarah Collins", "Acme Retail", "main", "We'd like a demand-forecasting model for 40 stores."),
    ("Ravi Menon", "Northwind Logistics", "solutions", "Looking for route optimisation using ML."),
    ("Hannah Weber", None, "institute", "Do you offer group discounts for the LLM course?"),
    ("Musa Okafor", "BrightPath Health", "solutions", "Need a document triage assistant (HIPAA)."),
    ("Laura Kim", None, "institute", "Is the PyTorch course suitable for beginners?"),
    ("Ahmed Saleem", "Saleem Textiles", "main", "Exploring computer vision for defect detection."),
    ("Nora Lind", "Fjord Energy", "solutions", "Predictive maintenance for wind turbines."),
    ("Diego Ramos", None, "institute", "Can I get an invoice for my company?"),
    (
        "Mei Tanaka",
        "Sakura Studios",
        "main",
        "Interested in a generative AI workshop for 20 staff.",
    ),
    ("Tom Becker", None, "institute", "When does the next live cohort start?"),
    ("Aisha Noor", "Noor Fintech", "solutions", "Fraud detection on card transactions."),
    ("Peter Novak", "Novak Legal", "main", "Contract review assistant proof of concept."),
    ("Lina Haddad", None, "institute", "Do certificates include a verification link?"),
    ("Sam Carter", "Carter & Co", "main", "Win free money now!!! click here"),
    ("Fatima Zahra", "Atlas Telecom", "solutions", "Churn prediction and customer segmentation."),
    ("George Ellis", None, "institute", "Payment failed twice, can you help?"),
    ("Yara Costa", "Costa Foods", "main", "Chatbot for order tracking on WhatsApp."),
    ("Kenji Sato", None, "institute", "Is there a student discount?"),
]


def past(days_min: float, days_max: float) -> datetime:
    return NOW - timedelta(days=rng.uniform(days_min, days_max), minutes=rng.randint(0, 1440))


def growth_weighted_day() -> float:
    """Pick a signup day with more recent months more likely (steady growth)."""
    return DAYS_BACK * (1 - rng.random() ** 0.6)


async def seed(db: AsyncSession) -> None:
    existing = await db.scalar(select(Course.id).where(Course.slug == MARKER_SLUG))
    if existing is not None:
        print("Demo data already present; nothing to do.")
        return

    admin = await db.scalar(
        select(User)
        .where(User.role == UserRole.SUPER_ADMIN.value, User.deleted_at.is_(None))
        .order_by(User.created_at)
        .limit(1)
    )
    if admin is None:
        raise SystemExit("Run scripts.seed_admin first: no super admin found.")

    categories: dict[str, CourseCategory] = {}
    for position, (slug, name, description) in enumerate(CATEGORIES):
        category = CourseCategory(
            slug=slug, name=name, description=description, position=position, is_published=True
        )
        db.add(category)
        categories[slug] = category
    await db.flush()

    courses: list[tuple[CourseSpec, Course, list[Lesson]]] = []
    for spec in COURSES:
        created = past(170, 179)
        published_at = (
            created + timedelta(days=rng.randint(1, 5)) if spec.status != "draft" else None
        )
        live = spec.format in {"live", "hybrid"}
        course = Course(
            slug=spec.slug,
            title=spec.title,
            category_id=categories[spec.category].id,
            summary=spec.summary,
            description=f"<p>{spec.summary} Hands-on projects, quizzes and community support.</p>",
            format=spec.format,
            duration_text=spec.duration_text,
            price_cents=spec.price_cents,
            status=spec.status,
            live_schedule="Thursdays 18:00 UTC" if live else None,
            live_join_url=f"https://meet.neuroai.example/{spec.slug}" if live else None,
            published_at=published_at,
            archived_at=NOW - timedelta(days=20) if spec.status == "archived" else None,
            created_by=admin.id,
            created_at=created,
        )
        db.add(course)
        await db.flush()

        lessons: list[Lesson] = []
        lesson_position = 1
        for module_position, (module_title, lesson_specs) in enumerate(spec.modules, start=1):
            module = CourseModule(
                course_id=course.id,
                title=module_title,
                position=module_position,
                is_published=spec.status != "draft" or module_position == 1,
                created_at=created,
            )
            db.add(module)
            await db.flush()
            for lesson_type, title in lesson_specs:
                is_video = lesson_type == "video"
                processing = spec.status == "draft" and lesson_position > 1
                lesson = Lesson(
                    course_id=course.id,
                    module_id=module.id,
                    title=title,
                    lesson_type=lesson_type,
                    position=lesson_position,
                    body=None if is_video else f"<p>Notes for {title.lower()}.</p>",
                    video_provider_id=f"demo-{spec.slug}-{lesson_position}" if is_video else None,
                    video_status=("processing" if processing else "ready") if is_video else "none",
                    duration_seconds=rng.randint(6, 25) * 60 if is_video else None,
                    is_published=not processing,
                    created_at=created,
                )
                db.add(lesson)
                lessons.append(lesson)
                lesson_position += 1
        await db.flush()
        courses.append((spec, course, lessons))

    sellable = [entry for entry in courses if entry[0].status != "draft"]
    weights = [entry[0].popularity for entry in sellable]

    students: list[User] = []
    used_emails: set[str] = set()
    for index, first in enumerate(FIRST_NAMES):
        last = LAST_NAMES[index % len(LAST_NAMES)]
        email = f"{first}.{last}".lower() + f"@{DEMO_DOMAIN}"
        if email in used_emails:
            email = f"{first}.{last}{index}".lower() + f"@{DEMO_DOMAIN}"
        used_emails.add(email)
        created = NOW - timedelta(days=growth_weighted_day())
        roll = rng.random()
        status = "pending" if roll < 0.08 else "suspended" if roll < 0.12 else "active"
        verified = created + timedelta(minutes=5) if status != "pending" else None
        student = User(
            email=email,
            first_name=first,
            last_name=last,
            role=UserRole.STUDENT.value,
            status=status,
            email_verified_at=verified,
            last_login_at=past(0, max(1, (NOW - created).days)) if verified else None,
            created_at=created,
        )
        db.add(student)
        students.append(student)
    await db.flush()

    intent_counter = 0
    enrollments: list[tuple[Enrollment, list[Lesson]]] = []
    for student in students:
        if student.status == "pending":
            continue
        picks: list[tuple[CourseSpec, Course, list[Lesson]]] = []
        for _ in range(rng.choice([1, 1, 2, 2, 3])):
            choice = rng.choices(sellable, weights=weights)[0]
            if choice not in picks:
                picks.append(choice)

        for spec, course, lessons in picks:
            start = max(student.created_at, course.published_at or course.created_at)
            if spec.status == "archived":
                start = min(start, NOW - timedelta(days=25))
            end = course.archived_at or NOW
            span = max((end - start).total_seconds(), 3600)
            created = start + timedelta(seconds=rng.uniform(0, span))
            roll = rng.random()
            status = (
                "failed"
                if roll < 0.06
                else "expired"
                if roll < 0.11
                else "refunded"
                if roll < 0.15
                else "partially_refunded"
                if roll < 0.18
                else "paid"
            )
            if (NOW - created).days < 2 and rng.random() < 0.5:
                status = "pending"
            paid = status in {"paid", "partially_refunded", "refunded"}
            intent_counter += 1
            refund = 0
            if status == "refunded":
                refund = spec.price_cents
            elif status == "partially_refunded":
                refund = spec.price_cents // 2
            dispute = paid and status == "paid" and rng.random() < 0.05
            review_reason = (
                "dispute"
                if dispute
                else "partial_refund"
                if status == "partially_refunded"
                else None
            )
            paid_at = created + timedelta(minutes=2) if paid else None
            payment = Payment(
                user_id=student.id,
                course_id=course.id,
                status=status,
                amount_cents=spec.price_cents,
                course_title=spec.title,
                amount_refunded_cents=refund,
                stripe_checkout_session_id=f"cs_demo_{intent_counter:05d}",
                stripe_payment_intent_id=f"pi_demo_{intent_counter:05d}" if paid else None,
                checkout_expires_at=created + timedelta(hours=24),
                dispute_status="open" if dispute else None,
                needs_review=review_reason is not None,
                review_reason=review_reason,
                paid_at=paid_at,
                refunded_at=paid_at + timedelta(days=rng.randint(1, 10)) if refund else None,
                created_at=created,
            )
            db.add(payment)
            await db.flush()
            if not paid:
                continue
            revoked = status == "refunded"
            enrollment = Enrollment(
                user_id=student.id,
                course_id=course.id,
                source="purchase",
                payment_id=payment.id,
                status="revoked" if revoked else "active",
                enrolled_at=paid_at,
                revoked_at=payment.refunded_at if revoked else None,
                revoke_reason="refund" if revoked else None,
                created_at=paid_at,
            )
            db.add(enrollment)
            if not revoked:
                enrollments.append((enrollment, lessons))

    # A few scholarship/offline enrollments granted by staff.
    for student in rng.sample([s for s in students if s.status == "active"], 6):
        spec, course, lessons = rng.choice(sellable)
        already = await db.scalar(
            select(Enrollment.id).where(
                Enrollment.user_id == student.id, Enrollment.course_id == course.id
            )
        )
        if already is not None:
            continue
        enrolled_at = past(1, 60)
        enrollment = Enrollment(
            user_id=student.id,
            course_id=course.id,
            source="manual",
            granted_by=admin.id,
            grant_note="Scholarship",
            enrolled_at=enrolled_at,
            created_at=enrolled_at,
        )
        db.add(enrollment)
        enrollments.append((enrollment, lessons))
    await db.flush()

    for enrollment, lessons in enrollments:
        visible = [lesson for lesson in lessons if lesson.is_published]
        if not visible:
            continue
        done = rng.choice([0, 0.25, 0.5, 0.75, 1, 1])
        completed_count = round(len(visible) * done)
        last_completed = enrollment.enrolled_at
        for index, lesson in enumerate(visible):
            if index > completed_count:
                break
            finished = index < completed_count
            at = enrollment.enrolled_at + timedelta(
                seconds=rng.uniform(0, max((NOW - enrollment.enrolled_at).total_seconds(), 60))
            )
            last_completed = max(last_completed, at) if finished else last_completed
            duration = lesson.duration_seconds or 0
            percent = 100 if finished else rng.randint(10, 80)
            db.add(
                LessonProgress(
                    enrollment_id=enrollment.id,
                    lesson_id=lesson.id,
                    course_id=enrollment.course_id,
                    last_position_seconds=duration * percent // 100,
                    watched_seconds=duration * percent // 100,
                    watched_percent=percent if lesson.lesson_type == "video" else 0,
                    completed_at=at if finished else None,
                    completion_source=("auto" if lesson.lesson_type == "video" else "manual")
                    if finished
                    else None,
                    created_at=enrollment.enrolled_at,
                )
            )
        if completed_count == len(visible):
            enrollment.completed_at = last_completed

    for full_name, company, source, message in INQUIRIES:
        created = past(0, 120)
        status = (
            "spam"
            if "free money" in message
            else rng.choice(["new", "new", "in_progress", "closed"])
        )
        handled = status in {"in_progress", "closed"}
        db.add(
            ContactInquiry(
                full_name=full_name,
                email=full_name.lower().replace(" ", ".") + "@example.com",
                company=company,
                source=source,
                message=message,
                status=status,
                staff_notes="Followed up by email." if handled else None,
                handled_by=admin.id if handled else None,
                closed_at=created + timedelta(days=2) if status == "closed" else None,
                created_at=created,
            )
        )

    await db.commit()
    print(
        f"Seeded {len(courses)} courses, {len(students)} students, "
        f"{intent_counter} payments, {len(enrollments)} active enrollments, "
        f"{len(INQUIRIES)} inquiries."
    )


async def main() -> None:
    settings = get_settings()
    engine = build_async_engine(settings, url_override=settings.effective_migration_database_url)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as db:
            await seed(db)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
