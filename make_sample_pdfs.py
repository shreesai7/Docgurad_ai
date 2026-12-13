"""Create three small sample PDFs of different types for a first evaluation run.

These are made-up documents so the evaluation works out of the box. For a real
accuracy number, add your own PDFs (resume, research paper, report, invoice...)
to eval/pdfs/ and write questions for them in eval/questions.json.
"""
from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent / "pdfs"

FILLER = {
    "policy": [
        "Managers should keep records of all approvals in the HR portal so that decisions can be reviewed later.",
        "Employees are encouraged to raise questions about this section with their reporting manager or the HR desk.",
        "This section applies to permanent staff at all office locations unless a local addendum says otherwise.",
        "Any exception to the rules described here must be approved in writing by the department head.",
        "The company reviews this section every year and announces updates through the internal newsletter.",
    ],
    "resume": [
        "Worked closely with cross-functional teams to deliver features on schedule and document the results.",
        "Took part in code reviews, wrote unit tests, and helped new team members understand the codebase.",
        "Presented progress updates to stakeholders and collected feedback for the next development cycle.",
        "Used version control, issue tracking, and continuous integration as part of the daily workflow.",
    ],
    "science": [
        "Researchers continue to study this process because small changes can affect entire ecosystems.",
        "Laboratory experiments under controlled light and temperature help scientists measure these effects.",
        "Textbooks often simplify the process, but the real mechanism involves many intermediate steps.",
        "Field observations across different climates show how plants adapt this process to local conditions.",
    ],
}

DOCUMENTS = {
    "company_policy.pdf": ("policy", [
        ("Northwind Traders Employee Policy Handbook", "Version 3.2, issued by the Human Resources Department of Northwind Traders. Approved by Meera Krishnan, Head of HR."),
        ("Working Hours", "Standard working hours are 9:30 AM to 6:00 PM, Monday to Friday, with a one-hour lunch break."),
        ("Annual Leave", "Each permanent employee is entitled to 18 days of paid annual leave per calendar year. Up to 6 unused days may be carried forward to the next year."),
        ("Sick Leave", "Staff may take 10 days of sick leave per year. A medical certificate is required for absences longer than 2 consecutive days."),
        ("Remuneration", "Remuneration is credited to the registered bank account on the last working day of every month."),
        ("Remote Work", "Employees may work from home up to 2 days per week after completing their probation period of 6 months."),
        ("Travel Reimbursement", "Travel expense claims must be submitted within 30 days of the trip, together with original receipts."),
        ("Code of Conduct", "Violations of the code of conduct are investigated by the Ethics Committee, which meets on the first Monday of each month."),
    ]),
    "resume_arjun.pdf": ("resume", [
        ("Arjun Venkatesh - Software Engineer", "Email: arjun.v@example.com. Location: Coimbatore, Tamil Nadu. Summary: backend developer with 4 years of experience."),
        ("Education", "Bachelor of Engineering in Computer Science, PSG College of Technology, graduated in 2020 with a CGPA of 8.4."),
        ("Experience - Zentrix Solutions", "Software Engineer at Zentrix Solutions from July 2020 to March 2022. Built REST APIs in Java Spring Boot for a logistics platform."),
        ("Experience - CloudPeak Labs", "Senior Software Engineer at CloudPeak Labs since April 2022. Led the migration of a monolith to Python FastAPI microservices, reducing response time by 40 percent."),
        ("Skills", "Python, Java, FastAPI, Spring Boot, PostgreSQL, Docker, Kubernetes, and AWS."),
        ("Projects", "Built an open-source library called QuickCache, a lightweight caching layer for Python web apps, with over 300 GitHub stars."),
        ("Certifications", "AWS Certified Solutions Architect - Associate, obtained in 2023."),
        ("Languages and Interests", "Speaks Tamil, English, and Hindi. Enjoys long-distance running and has completed two half marathons."),
    ]),
    "photosynthesis_article.pdf": ("science", [
        ("Understanding Photosynthesis", "A science explainer written by Dr. Lakshmi Narayanan for the Green Earth Education Series."),
        ("Overview", "Photosynthesis is the process by which green plants convert light energy into chemical energy stored in glucose."),
        ("Where It Happens", "Photosynthesis takes place inside chloroplasts, which contain the green pigment chlorophyll."),
        ("Light-Dependent Reactions", "The light-dependent reactions occur in the thylakoid membranes and split water molecules, releasing oxygen as a by-product."),
        ("The Calvin Cycle", "The Calvin cycle takes place in the stroma and uses carbon dioxide to build sugar molecules. The key enzyme is called RuBisCO."),
        ("Factors Affecting the Rate", "Light intensity, carbon dioxide concentration, and temperature all affect the rate. Most plants photosynthesise best between 25 and 35 degrees Celsius."),
        ("C4 Plants", "Maize and sugarcane are C4 plants, which handle hot, dry climates more efficiently than C3 plants."),
        ("Why It Matters", "Photosynthesis produces most of the oxygen in Earth's atmosphere and forms the base of nearly every food chain."),
    ]),
}


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, (kind, pages) in DOCUMENTS.items():
        doc = pymupdf.open()
        pool = FILLER[kind]
        for index, (heading, fact) in enumerate(pages):
            filler = " ".join(pool[(index + i) % len(pool)] for i in range(len(pool)))
            body = f"{heading}\n\n{fact}\n\n{filler}\n\n{filler}"
            page = doc.new_page()
            page.insert_textbox(pymupdf.Rect(60, 60, 540, 780), body, fontsize=11)
        doc.save(OUT / filename)
        doc.close()
        print(f"Created {OUT / filename}")


if __name__ == "__main__":
    build()
