"""A synthetic, text-based two-page protocol for the local viewer."""
from .pdf_extract import pymupdf


def protocol():
    with pymupdf.open() as doc:
        for number, sections in enumerate((
            [
                ("Study title", "Walking and Sleep Quality in Adults", 62),
                ("Study design", "Randomized, open-label, parallel-group study. Participants are assigned in a 1:1 ratio to a walking program or usual activity.", 88),
                ("Study objective", "Evaluate whether a structured walking program improves self-reported sleep quality over 12 weeks.", 80),
                ("Target patient population", "Adults aged 25 to 60 years with self-reported poor sleep quality and low baseline physical activity.", 82),
                ("Inclusion criteria", "1. Age 25 to 60 years at screening.\n2. Able to walk independently for 20 minutes.\n3. Willing to complete a daily sleep diary.", 101),
                ("Exclusion criteria", "1. Current participation in another intervention study.\n2. Regular employment on night shifts.\n3. Planned travel across time zones during follow-up.", 104),
                ("Study duration", "12 weeks per participant, with visits at weeks 0, 6 and 12.", 68),
            ],
            [
                ("Primary endpoint", "Change from baseline in the Pittsburgh Sleep Quality Index global score at week 12.", 79),
                ("Secondary endpoints", "1. Change in mean daily step count at week 12.\n2. Change in diary-reported total sleep time at week 12.", 86),
                ("Sample size", "The study will enroll 120 participants in total, with 60 participants per group.", 79),
                ("Intervention", "Participants in the walking group follow a structured walking schedule for 12 weeks. The comparison group maintains usual activity.", 98),
                ("Study assessments", "Baseline     Eligibility review and sleep questionnaire\nWeek 6      Activity review and sleep questionnaire\nWeek 12    Final sleep and activity assessments", 106),
                ("Statistical analysis", "Compare the mean change in sleep quality between randomized groups, adjusting for the baseline score.", 88),
                ("Protocol status", "Illustrative protocol. No participants have been enrolled.", 66),
            ]
        ), 1):
            page = doc.new_page(width=612, height=792)
            ink = (0.09, 0.17, 0.21)
            def write(x, y, text, size=10, font="helv", color=ink):
                page.insert_text((x, y), text, fontsize=size, fontname=font, color=color)
            write(76, 44, "CLINICAL ARM    /    RESEARCH STUDIES", 10, "hebo")
            write(398, 44, "CARM-012    |    v1.0", 10, "cour")
            page.draw_line((76, 53), (536, 53), color=ink)
            write(76, 76, "CLINICAL STUDY PROTOCOL", 17, "hebo")
            write(425, 75, "SYNTHETIC SAMPLE", 9, "hebo")
            y = 88
            for i, (label, text, height) in enumerate(sections):
                color = ((.16,.38,.78), (.0,.51,.44), (.45,.27,.72))[i % 3]
                rect = pymupdf.Rect(76, y, 536, y + height - 5)
                page.draw_rect(rect, color=color, width=1.35, fill=color, fill_opacity=.10)
                write(86, y + 18, f"{i + 1 + (number - 1) * 7:02}    {label.upper()}", 10, "hebo")
                area = pymupdf.Rect(86, y + 25, 526, y + height - 6)
                if page.insert_textbox(area, text, fontsize=12, color=ink, lineheight=1.3) < 0:
                    raise ValueError(label)
                y += height
            write(76, 753, "DEMONSTRATION ONLY     /     FICTIONAL STUDY", 9)
            write(470, 753, f"Page {number} of 2", 10)
        return doc.tobytes(deflate=True)
