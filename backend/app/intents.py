"""The 14 intent categories and the official contacts used in referrals.

Contacts are taken from the verified sources in knowledge_base/sources_initial.csv. Check them again
before deployment, because office details change.
"""

INTENTS: dict[str, str] = {
    "admission_requirements": "Admission requirements and cut-off points",
    "application_procedure": "Application procedure",
    "programmes": "Programmes of study",
    "fees_payments": "Fees and payments",
    "scholarships_financial_aid": "Scholarships and financial aid",
    "admission_letters_acceptance": "Admission letters and acceptance",
    "registration_orientation": "Registration and orientation",
    "accommodation_halls": "Accommodation and halls of residence",
    "ict_services": "ICT services (student email, portal and Wi-Fi)",
    "academic_calendar": "Academic calendar",
    "student_support": "Student support services",
    "contacts_locations": "Contacts and locations",
    "greetings": "Greetings and small talk",
    "out_of_scope": "Out of scope",
}

# Intents that describe a knowledge-base topic (used as SOURCE and PASSAGE categories)
TOPICAL_INTENTS = [k for k in INTENTS if k not in ("greetings", "out_of_scope")]

_ADMISSIONS = {
    "office": "KNUST Admissions Office",
    "email": "admissions@knust.edu.gh",
    "phone": "+233 (0)240 130946",
    "url": "https://www.knust.edu.gh/about/contacts",
}
_COUNSELLING = {
    "office": "KNUST Counselling Centre",
    "email": "counsellingcentre@knust.edu.gh",
    "phone": None,
    "url": "https://kcc.knust.edu.gh/",
}
_DIRECTORY = {
    "office": "the relevant KNUST office (see the official contacts page)",
    "email": None,
    "phone": None,
    "url": "https://www.knust.edu.gh/about/contacts",
}

REFERRALS: dict[str, dict] = {
    "admission_requirements": _ADMISSIONS,
    "application_procedure": _ADMISSIONS,
    "programmes": _ADMISSIONS,
    "admission_letters_acceptance": _ADMISSIONS,
    "student_support": _COUNSELLING,
}


def referral_for(intent: str | None) -> dict:
    return REFERRALS.get(intent or "", _DIRECTORY)


def label(intent: str | None) -> str:
    return INTENTS.get(intent or "", "Unknown")
