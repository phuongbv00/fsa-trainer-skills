"""The session plan: `<TOPIC>_ScheduleDetail.csv`.

One row per activity, grouped into sessions, grouped into chapters. This is the
document every other number in a syllabus is derived from — the time-allocation
shares, the day count, and the assessment counts all reduce to sums over these
rows, which is why they are derived rather than typed.
"""

from __future__ import annotations

from . import forms

#: The fresher form's closed list, in the row order of its Time Allocation
#: table. The senior form adds Self-learning and orders them its own way; both
#: lists live in `forms.py`, and a check reads the one its syllabus's form uses.
DELIVERY_TYPES = forms.FRESHER_DELIVERY_TYPES

#: The fresher form's training format. The senior form takes one of
#: `forms.SENIOR.training_formats` per row instead.
TRAINING_FORMAT = forms.FRESHER.training_formats[0]

#: Fixed and case-sensitive: these become the workbook's column headers.
SCHEDULE_HEADER = (
    "Unit",
    "Training Unit/Chapter",
    "Session",
    "Content",
    "Learning Objectives",
    "Delivery Type",
    "Duration (mins)",
    "Training Format",
    "Training Materials / Logistics & General Notes",
)

MATERIALS_COLUMN = "Training Materials / Logistics & General Notes"
OBJECTIVES_COLUMN = "Learning Objectives"

__all__ = [
    "DELIVERY_TYPES",
    "MATERIALS_COLUMN",
    "OBJECTIVES_COLUMN",
    "SCHEDULE_HEADER",
    "TRAINING_FORMAT",
]
